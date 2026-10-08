"""Run resumable, provider-isolated screening experiments."""

import argparse
import json
import platform
import queue
import signal
import subprocess
import threading
import time
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

import numpy as np
import requests

from . import backends, dataset, inferencesh, prompt, retry, subset

LEDGER_VERSION = 1
TERMINAL = {"ok", "no_output", "not_sent"}
STATUSES = TERMINAL | {"failed"}


def read_key(path, name):
    invisible = "\u200b\u200c\u200d\u2060\ufeff\u00a0"
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.translate(str.maketrans("", "", invisible)).strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                field, value = line.split("=", 1)
                if field.strip() == name:
                    value = value.strip()
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                        value = value[1:-1]
                    value = "".join(value.split())
                    if value:
                        return value
    except OSError:
        raise ValueError("unable to read API key file") from None
    raise ValueError("required API key missing")


def read_rows(path, repair=False):
    path = Path(path)
    if not path.exists():
        return []
    raw = path.read_bytes()
    lines, rows, offset = raw.splitlines(keepends=True), [], 0
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError()
        except (ValueError, UnicodeDecodeError):
            if number == len(lines) and not line.endswith(b"\n"):
                print(f"{path.name}: dropped truncated final line {number}")
                if repair:
                    with open(path, "r+b") as handle:
                        handle.truncate(offset)
                break
            raise ValueError(f"{path.name} line {number}: invalid JSON object") from None
        rows.append(row)
        offset += len(line)
    if repair and rows and offset == len(raw) and raw and not raw.endswith(b"\n"):
        with open(path, "ab") as handle:
            handle.write(b"\n")
    return rows


def read_ledger(path, repair=False):
    result = {}
    for number, row in enumerate(read_rows(path, repair), 1):
        if (not isinstance(row.get("key"), str) or row.get("status") not in STATUSES or
                (row["status"] == "ok" and (not backends.numeric(row.get("p")) or not 0 <= row["p"] <= 1)) or
                (row["status"] != "ok" and row.get("p") is not None)):
            raise ValueError(f"ledger.jsonl line {number}: invalid outcome")
        result[row["key"]] = row
    return result


def append(path, value):
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(dataset.encode(value) + "\n")
        handle.flush()


def redact(value, key):
    if isinstance(value, str):
        return retry.sanitize(value, key)
    if isinstance(value, dict):
        return {k: redact(v, key) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, key) for v in value]
    return value


def charges(outcome, config):
    amounts, unknown = [], 0
    for response in outcome.responses:
        meta = backends.metadata(response.payload, config["backend"])
        if meta["cost"] is not None:
            amounts.append((meta["cost"], "reported"))
        elif not response.billable:
            continue
        elif "pricing" in config and all(meta[k] is not None or config["pricing"].get(rate, 0) == 0
                for k, rate in (("input_tokens", "input_per_million"), ("output_tokens", "output_per_million"))):
            price = config["pricing"]
            cost = sum((meta[k] or 0) * price.get(rate, 0) / 1e6 for k, rate in (
                ("input_tokens", "input_per_million"), ("output_tokens", "output_per_million")))
            amounts.append((cost, "estimated"))
        else:
            unknown += 1
    return amounts, unknown


class WorkerSessions:
    def __init__(self, factory):
        self.factory = factory
        self.local = threading.local()
        self.cleanup = ExitStack()
        self.lock = threading.Lock()

    def __call__(self):
        if not hasattr(self.local, "session"):
            session = self.factory()
            with self.lock:
                self.cleanup.callback(session.close)
            self.local.session = session
        return self.local.session

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return self.cleanup.__exit__(*exc)


def perform(record, config, provider, criteria, version, instruction, key, policy,
            session_factory, sleep, rng, stopped):
    started = time.monotonic()
    url, headers, body = backends.build_request(config, record, instruction, key, provider)
    session = None

    def send():
        nonlocal session
        if session is None:
            session = session_factory()
        return session.post(url, headers=headers, json=body, timeout=(15, 120), allow_redirects=False)

    outcome = retry.execute(send,
                            lambda p: backends.parse_response(p, config["backend"],
                                                              expected_model=config.get("expected_model")), policy,
                            method="POST", url=url, sleep=sleep, rng=rng, key=key,
                            has_title=record["has_title"], stopped=stopped)
    if outcome is None:
        return None
    output = outcome.output
    meta = backends.metadata(outcome.responses[-1].payload, config["backend"]) if outcome.responses else {}
    amounts, unknown = charges(outcome, config)
    sources = {source for _, source in amounts}
    source = "unknown" if unknown or not amounts else ("estimated" if "estimated" in sources else "reported")
    row = dict(key=record["id"], review=record["review"], status=outcome.status,
               p=output.p if output else None, has_abstract=record["has_abstract"],
               model_requested=config["model_id"], model_returned=output.model_returned if output else meta.get("model_returned"),
               provider=(output.provider if output else meta.get("provider")) or (provider["name"] if provider else None),
               criteria=criteria, prompt_version=version, instruction_sha256=dataset.text_hash(instruction),
               attempts=outcome.attempts, error_retries=outcome.error_retries,
               unreadable_retries=outcome.unreadable_retries,
               input_tokens=output.input_tokens if output else meta.get("input_tokens"),
               output_tokens=output.output_tokens if output else meta.get("output_tokens"),
               cost=sum(value for value, _ in amounts) if amounts else None, cost_source=source,
               cost_breakdown={s: sum(c for c, t in amounts if t == s) for s in sources},
               unknown_cost_responses=unknown, latency_ms=(time.monotonic() - started) * 1000,
               completed_at=dataset.utc_now(), error=outcome.error, ledger_version=LEDGER_VERSION)
    if outcome.fatal:
        row["fatal"] = True
    if output:
        row.update(output.extras)
    elif outcome.responses and isinstance(outcome.responses[-1].payload.get("id"), str):
        row["response_id"] = outcome.responses[-1].payload["id"]
    return redact(row, key)


def identity(data, config, provider, variant, version):
    return dict(dataset_name=data.manifest["name"], dataset_files=data.manifest["files"],
                model_id=config["model_id"], backend=config["backend"], provider=provider,
                criteria=variant, prompt_version=version, ledger_version=LEDGER_VERSION)


def git_revision():
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "model", "criteria", "subset", "out", "env-file"):
        result.add_argument("--" + name, required=True)
    result.add_argument("--max-cost", required=True, type=float)
    result.add_argument("--prompt-version", default="v1.13", choices=prompt.TEMPLATES)
    result.add_argument("--max-error-retries", type=int, default=3)
    result.add_argument("--consecutive-failures", type=int, default=10)
    result.add_argument("--concurrency", type=int)
    result.add_argument("--limit-reviews", type=int)
    result.add_argument("--registry", default=str(backends.DEFAULT_REGISTRY))
    return result


def run(args, session_factory=requests.Session, sleep=time.sleep, *, seed_sequence):
    data = dataset.load(args.dataset)
    config = backends.load_registry(args.registry)[args.model]
    key = read_key(args.env_file, config["key_env"])
    if config["backend"] == "inferencesh":
        factory = session_factory
        session_factory = lambda: inferencesh.Session(factory(), sleep=sleep)
    try:
        concurrency = args.concurrency if args.concurrency is not None else config["concurrency"]
        with WorkerSessions(session_factory) as sessions:
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                return _run(args, data, config, key, sessions, sleep, seed_sequence, pool)
    except Exception as exc:
        exc._refusal_message = retry.sanitize(str(exc), key)
        raise


def _run(args, data, config, key, session_factory, sleep, seed_sequence, pool):
    policy = retry.Policy(args.max_error_retries)
    concurrency = args.concurrency if args.concurrency is not None else config["concurrency"]
    if concurrency < 1 or args.consecutive_failures < 1 or not backends.numeric(args.max_cost) or args.max_cost < 0:
        raise ValueError("invalid concurrency, failure threshold or cost limit")
    if args.limit_reviews is not None and args.limit_reviews < 1:
        raise ValueError("limit-reviews must be positive")
    variants = args.criteria.split(",")
    if len(variants) != len(set(variants)) or not set(variants) <= set(data.manifest["criteria_variants"]):
        raise ValueError("unknown or duplicate criteria variant")
    reviews = subset.resolve(data, args.subset)
    if args.limit_reviews:
        reviews = reviews[:args.limit_reviews]
    prompt.require_criteria(data, reviews, variants)
    root = Path(args.out) / subset.safe_name(data.manifest["name"]) / subset.safe_name(args.model)
    providers = config.get("providers") if config["backend"] == "openrouter" else None
    slots = {s: p for s, p in providers.items() if p} if providers else {"direct": None}
    instructions = {(rid, v): prompt.instruction(args.prompt_version, data.reviews[rid]["criteria"][v])
                    for rid in data.reviews for v in variants}
    record_reviews = {r["id"]: rid for rid, records in data.records.items() for r in records}
    contexts = {}
    for slot, provider in slots.items():
        for variant in variants:
            folder = root / slot / subset.safe_name(variant)
            manifest_path = folder / "manifest.json"
            expected = identity(data, config, provider, variant, args.prompt_version)
            if manifest_path.exists():
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest.get("identity") != expected:
                    raise ValueError("manifest identity mismatch")
            else:
                if folder.exists() and any(folder.iterdir()):
                    raise ValueError("run files exist without a manifest")
                manifest = dict(identity=expected, invocations=[])
            rows = read_ledger(folder / "ledger.jsonl")
            for row in rows.values():
                rid = row.get("review")
                if record_reviews.get(row["key"]) != rid:
                    raise ValueError("ledger has unknown record")
                if row.get("instruction_sha256") != dataset.text_hash(instructions[rid, variant]):
                    raise ValueError("ledger instruction hash mismatch")
            contexts[slot, variant] = (folder, manifest, rows)
    events_path = root / "events.jsonl"
    events = read_rows(events_path)
    slot = "secondary" if any(e.get("event") == "switch" for e in events) else ("primary" if providers else "direct")
    if slot not in slots:
        raise ValueError("previous provider switch requires configured secondary")
    total_cost = sum(row.get("cost") or 0 for path in root.glob("*/*/ledger.jsonl") for row in read_rows(path))
    root.mkdir(parents=True, exist_ok=True)
    read_rows(events_path, repair=True)
    prompts_path = root / "prompts.jsonl"
    known_prompts = {(r["review"], r["variant"], r["prompt_version"], r["instruction_sha256"])
                     for r in read_rows(prompts_path, repair=True)}
    for rid in reviews:
        for variant in variants:
            text = instructions[rid, variant]
            prompt_key = (rid, variant, args.prompt_version, dataset.text_hash(text))
            if prompt_key not in known_prompts:
                append(prompts_path, redact(dict(zip(("review", "variant", "prompt_version", "instruction_sha256"),
                                                     prompt_key), instruction=text), key))
    started, unknown, written = time.monotonic(), 0, 0
    settings = {k: v for k, v in vars(args).items() if k != "env_file"}
    settings["master_seed"] = seed_sequence.entropy
    settings = redact(settings, key)
    invocation = dict(started_at=dataset.utc_now(), git_revision=git_revision(), python=platform.python_version(),
                      requests=requests.__version__, settings=settings)
    active = []
    stop = threading.Event()
    reason, exit_code = None, 0

    def event(kind, **fields):
        append(events_path, redact(dict(event=kind, at=dataset.utc_now(), slot=slot, **fields), key))

    def halt(why, code):
        nonlocal reason, exit_code
        priority = {0: 0, 2: 1, 3: 2, 5: 3, 1: 4, 4: 5}
        if reason is None or priority[code] > priority[exit_code]:
            reason, exit_code = why, code
            event("stop", reason=why, exit_code=code)
        stop.set()

    while True:
        failures = 0
        for variant in variants:
            folder, manifest, rows = contexts[slot, variant]
            folder.mkdir(parents=True, exist_ok=True)
            read_ledger(folder / "ledger.jsonl", repair=True)
            entry = dict(invocation)
            manifest["invocations"].append(entry)
            dataset.json_write(folder / "manifest.json", manifest)
            active.append((folder, manifest, entry, rows))
        if total_cost > args.max_cost:
            halt("cost_limit", 5)
        for i, rid in enumerate(reviews, 1):
            for variant in variants:
                if stop.is_set():
                    break
                folder, manifest, rows = contexts[slot, variant]
                pending_records = iter(r for r in data.records[rid] if rows.get(r["id"], {}).get("status") not in TERMINAL)
                futures = {}
                completed = queue.Queue()
                previous_sigint = None
                if threading.current_thread() is threading.main_thread():
                    previous_sigint = signal.signal(signal.SIGINT, lambda *_: halt("KeyboardInterrupt", 2))

                def submit_one():
                    if stop.is_set():
                        return
                    record = next(pending_records, None)
                    if record is None:
                        return
                    seed = np.random.SeedSequence(seed_sequence.entropy, spawn_key=seed_sequence.spawn_key + (zlib.crc32(b"retry"),
                        zlib.crc32(record["id"].encode()), zlib.crc32(variant.encode()), zlib.crc32(slot.encode())))
                    future = pool.submit(perform, record, config, slots[slot], variant, args.prompt_version,
                                         instructions[rid, variant], key, policy, session_factory, sleep,
                                         np.random.default_rng(seed), stop.is_set)
                    futures[future] = record
                    future.add_done_callback(completed.put)

                try:
                    for _ in range(concurrency):
                        submit_one()
                    while futures:
                        try:
                            future = completed.get(timeout=.1)
                        except queue.Empty:
                            continue
                        except KeyboardInterrupt:
                            halt("KeyboardInterrupt", 2)
                            continue
                        futures.pop(future)
                        try:
                            row = future.result()
                        except Exception as exc:
                            halt(type(exc).__name__, 1)
                            row = None
                        if row is not None:
                            append(folder / "ledger.jsonl", row)
                            rows[row["key"]] = row
                            written += 1
                            total_cost += row["cost"] or 0
                            unknown += row["unknown_cost_responses"]
                            if row.get("fatal"):
                                halt("fatal", 4)
                            elif total_cost > args.max_cost:
                                halt("cost_limit", 5)
                            elif unknown >= 20:
                                print("Cost limit cannot be enforced: 20 responses have unknown cost")
                                halt("unknown_cost", 5)
                            if not row.get("fatal"):
                                failures = failures + 1 if row["status"] == "failed" else 0
                                if failures >= args.consecutive_failures:
                                    halt("consecutive_failures", 3)
                        # Handle already completed requests before issuing more work.
                        if completed.empty():
                            while len(futures) < concurrency and not stop.is_set():
                                before = len(futures)
                                submit_one()
                                if len(futures) == before:
                                    break
                except KeyboardInterrupt:
                    halt("KeyboardInterrupt", 2)
                    # Drain in-flight requests before leaving this work unit.
                    for future in futures:
                        try:
                            row = future.result()
                            if row is not None:
                                append(folder / "ledger.jsonl", row)
                                rows[row["key"]] = row
                                written += 1
                                total_cost += row["cost"] or 0
                                if row.get("fatal"):
                                    halt("fatal", 4)
                        except Exception as exc:
                            event("worker_error", error=type(exc).__name__)
                finally:
                    if previous_sigint is not None:
                        signal.signal(signal.SIGINT, previous_sigint)
                counts = Counter(rows[r["id"]]["status"] for r in data.records[rid] if r["id"] in rows)
                print(f"review {i}/{len(reviews)} {rid} {variant}: records " +
                      "/".join(str(counts[s]) for s in ("ok", "no_output", "failed", "not_sent")) +
                      f", cumulative cost {total_cost:.6f}, elapsed {time.monotonic() - started:.1f}s")
            if stop.is_set():
                break
        if reason == "consecutive_failures" and slot == "primary" and "secondary" in slots:
            for folder, manifest, entry, rows in active:
                if "ended_at" not in entry:
                    entry.update(ended_at=dataset.utc_now(), counts=dict(Counter(r["status"] for r in rows.values())),
                                 stop_reason=reason)
                    dataset.json_write(folder / "manifest.json", manifest)
            event("switch", target="secondary")
            slot, reason, exit_code = "secondary", None, 0
            stop.clear()
            continue
        break
    pending = 0
    for variant in variants:
        rows = contexts[slot, variant][2]
        for rid in reviews:
            selected = [rows[r["id"]] for r in data.records[rid] if r["id"] in rows]
            counts = Counter(row["status"] for row in selected)
            pending += data.reviews[rid]["n_records"] - sum(counts[s] for s in TERMINAL)
            last_retry = sum(r["status"] == "ok" and r["error_retries"] == args.max_error_retries for r in selected)
            print(f"reconcile {rid} {variant}: {len(selected)}/{data.reviews[rid]['n_records']} {dict(counts)}, last error retry ok={last_retry}")
    for folder, manifest, entry, rows in active:
        if "ended_at" not in entry:
            entry.update(ended_at=dataset.utc_now(), counts=dict(Counter(r["status"] for r in rows.values())),
                         stop_reason=reason)
        dataset.json_write(folder / "manifest.json", manifest)
    if not written:
        print("Nothing to send" if not stop.is_set() else "No records sent before stop")
    return exit_code or (2 if pending else 0)


def main():
    args = parser().parse_args()
    try:
        code = run(args, seed_sequence=np.random.SeedSequence(20260719))
    except Exception as exc:
        print(f"Run refused: {type(exc).__name__}: {getattr(exc, '_refusal_message', str(exc))}")
        code = 1
    raise SystemExit(code)


if __name__ == "__main__":
    main()
