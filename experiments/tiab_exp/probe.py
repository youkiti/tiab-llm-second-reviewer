"""Sequential, reproducibly sampled model/provider trials."""

import argparse
import signal
import threading
import time
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import requests

from . import backends, dataset, inferencesh, prompt, retry, subset
from .run import WorkerSessions, append, perform, read_key


def sample(data, reviews, n, rng):
    records = [r for rid, rows in data.records.items() if rid in reviews for r in rows if r["has_title"]]
    if not 0 < n <= len(records):
        raise ValueError("n outside available titled records")
    return [records[int(i)] for i in rng.choice(len(records), size=n, replace=False)]


def summarize(rows, compare_scores=None):
    values = [r["p"] for r in rows if r["status"] == "ok"]
    latencies = [r["latency_ms"] for r in rows]
    tokens = [r["input_tokens"] for r in rows if r["input_tokens"] is not None]
    costs = {source: sum(r["cost_breakdown"].get(source, 0) for r in rows)
             for source in ("reported", "estimated")}
    result = dict(counts=dict(Counter(r["status"] for r in rows)),
                  attempts_distribution=dict(Counter(str(r["attempts"]) for r in rows)),
                  latency_ms=dict(median=float(np.median(latencies)), max=max(latencies)) if latencies else None,
                  total_cost=sum(costs.values()), cost_by_source=costs,
                  cost_per_1000={k: v * 1000 / len(rows) if rows else None for k, v in costs.items()},
                  unknown_cost_responses=sum(r["unknown_cost_responses"] for r in rows),
                  providers=dict(Counter(r["provider"] or "unknown" for r in rows)),
                  models=dict(Counter(r["model_returned"] or "unknown" for r in rows)),
                  p=dict(min=min(values), median=float(np.median(values)), max=max(values),
                         share_ge_03=sum(p >= .3 for p in values) / len(values)) if values else None,
                  mean_input_tokens=float(np.mean(tokens)) if tokens else None)
    result["cost_by_source"]["unknown"] = None if result["unknown_cost_responses"] else 0
    result["cost_per_1000"]["unknown"] = None if result["unknown_cost_responses"] else 0
    if compare_scores:
        reference = {r["id"]: r["p"] for r in dataset.json_lines(compare_scores)}
        pairs = [(r["p"], reference[r["key"]]) for r in rows if r["status"] == "ok" and
                 r["key"] in reference and backends.numeric(reference[r["key"]])]
        differences = [abs(a - b) for a, b in pairs]
        matrix = [[0, 0], [0, 0]]
        for a, b in pairs:
            matrix[int(a >= .3)][int(b >= .3)] += 1
        result["comparison"] = dict(joined=len(pairs), max_absolute_difference=max(differences) if pairs else None,
                                    mean_absolute_difference=float(np.mean(differences)) if pairs else None,
                                    agreement_03=matrix)
    return result


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "model", "criteria", "subset", "out", "env-file"):
        result.add_argument("--" + name, required=True)
    result.add_argument("--n", type=int, default=40)
    result.add_argument("--max-cost", type=float, required=True)
    result.add_argument("--prompt-version", choices=prompt.TEMPLATES, default="v1.13")
    result.add_argument("--provider")
    result.add_argument("--quantization")
    result.add_argument("--max-error-retries", type=int, default=3)
    result.add_argument("--compare-scores")
    result.add_argument("--registry", default=str(backends.DEFAULT_REGISTRY))
    return result


def probe(args, session_factory=requests.Session, sleep=time.sleep, *, sample_rng, retry_rng):
    data = dataset.load(args.dataset)
    config = backends.load_registry(args.registry)[args.model]
    key = read_key(args.env_file, config["key_env"])
    if config["backend"] == "inferencesh":
        factory = session_factory
        session_factory = lambda: inferencesh.Session(factory(), sleep=sleep)
    try:
        with WorkerSessions(session_factory) as sessions:
            return _probe(args, data, config, key, sessions, sleep, sample_rng, retry_rng)
    except Exception as exc:
        exc._refusal_message = retry.sanitize(str(exc), key)
        raise


def _probe(args, data, config, key, session_factory, sleep, sample_rng, retry_rng):
    if not backends.numeric(args.max_cost) or args.max_cost < 0:
        raise ValueError("invalid cost limit")
    if args.criteria not in data.manifest["criteria_variants"]:
        raise ValueError("unknown criteria")
    provider = None
    if config["backend"] == "openrouter":
        provider = dict(config["providers"]["primary"])
        if args.provider:
            provider["name"] = args.provider
        if args.quantization:
            provider["quantization"] = args.quantization
    elif args.provider or args.quantization:
        raise ValueError("provider override requires openrouter")
    reviews = subset.resolve(data, args.subset)
    prompt.require_criteria(data, reviews, [args.criteria])
    records = sample(data, reviews, args.n, sample_rng)
    folder = Path(args.out) / (subset.safe_name(args.model) + "__" + subset.safe_name(provider["name"] if provider else "direct"))
    if folder.exists() and any(folder.iterdir()):
        raise ValueError("probe output must be empty; use a new output directory")
    folder.mkdir(parents=True, exist_ok=True)
    rows, cost, unknown, code, reason = [], 0, 0, 0, None
    stopped = threading.Event()
    previous_sigint = None
    if threading.current_thread() is threading.main_thread():
        previous_sigint = signal.signal(signal.SIGINT, lambda *_: stopped.set())
    try:
        for record in records:
            if stopped.is_set():
                code, reason = 2, "KeyboardInterrupt"
                break
            text = prompt.instruction(args.prompt_version, data.reviews[record["review"]]["criteria"][args.criteria])
            row = perform(record, config, provider, args.criteria, args.prompt_version, text, key,
                          retry.Policy(args.max_error_retries), session_factory, sleep, retry_rng, stopped.is_set)
            if row is None:
                code, reason = 2, "KeyboardInterrupt"
                break
            append(folder / "probe.jsonl", row)
            rows.append(row)
            cost += row["cost"] or 0
            unknown += row["unknown_cost_responses"]
            if row.get("fatal"):
                code, reason = 4, "fatal"
                break
            if cost > args.max_cost or unknown >= 20:
                code, reason = 5, "cost_limit" if cost > args.max_cost else "unknown_cost"
                if unknown >= 20:
                    print("Cost limit cannot be enforced: 20 responses have unknown cost")
                break
        if stopped.is_set() and code == 0:
            code, reason = 2, "KeyboardInterrupt"
    except KeyboardInterrupt:
        code, reason = 2, "KeyboardInterrupt"
    except Exception as exc:
        code, reason = 1, type(exc).__name__
    finally:
        if previous_sigint is not None:
            signal.signal(signal.SIGINT, previous_sigint)
    result = summarize(rows, args.compare_scores)
    result.update(stop_reason=reason, dataset_files=data.manifest["files"],
                  model_requested=config["model_id"], provider_requested=provider,
                  criteria=args.criteria, prompt_version=args.prompt_version,
                  sample=[r["id"] for r in records])
    dataset.json_write(folder / "summary.json", result)
    print(dataset.encode(result))
    return code or (2 if any(r["status"] == "failed" for r in rows) else 0)


def main():
    try:
        sample_rng = np.random.default_rng(np.random.SeedSequence(20260719, spawn_key=(zlib.crc32(b"probe"),)))
        retry_rng = np.random.default_rng(np.random.SeedSequence(20260719, spawn_key=(zlib.crc32(b"probe_retry"),)))
        code = probe(parser().parse_args(), sample_rng=sample_rng, retry_rng=retry_rng)
    except Exception as exc:
        print(f"Probe refused: {type(exc).__name__}: {getattr(exc, '_refusal_message', str(exc))}")
        code = 1
    raise SystemExit(code)


if __name__ == "__main__":
    main()
