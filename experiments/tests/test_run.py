import json
import threading
import time
import zlib
from pathlib import Path

import pytest
import numpy as np

from tiab_exp import backends, dataset, export, probe, run
from test_backends import Response, oss, ts
from test_dataset import make_data


KEY = "RECOGNIZABLE_FAKE_SECRET_897"


def run_experiment(args, session, sleep):
    return run.run(args, session, sleep, seed_sequence=np.random.SeedSequence(20260719))


class Sessions:
    def __init__(self, response=None, callback=None):
        self.calls = []
        self.response = response or Response(payload=ts())
        self.callback = callback
        self.lock = threading.Lock()

    def __call__(self):
        return self

    def close(self):
        pass

    def post(self, url, **kwargs):
        assert kwargs["timeout"] == (15, 120)
        assert kwargs["allow_redirects"] is False
        with self.lock:
            self.calls.append(kwargs["json"])
            if self.callback:
                return self.callback(kwargs["json"], len(self.calls))
            return self.response


def setup(tmp_path, n=3, backend="typesafe", secondary=False, criteria="short", reviews=("A", "B")):
    data = make_data(tmp_path / "data", n, reviews)
    registry = backends.load_registry()
    config = registry["jev-1.13.0" if backend == "typesafe" else "qwen3.8-27b"]
    if backend == "openrouter":
        # The tests pin their own providers so a change of the registered ones does not move them.
        config["providers"] = {"primary": {"name": "CoreWeave", "quantization": "fp8"}, "secondary": None}
    if secondary:
        config["providers"]["secondary"] = {"name": "Second", "quantization": "fp8"}
    dataset.json_write(tmp_path / "registry.json", {"model": config})
    # A plain text fixture exercises key loading without reading any real env file.
    secret_path = tmp_path / "credentials.txt"
    secret_path.write_text(f"{config['key_env']}= '\u200b{KEY}\u00a0'\n", encoding="utf-8")
    args = run.parser().parse_args(["--dataset", str(data.path), "--model", "model", "--criteria", criteria,
        "--subset", "all", "--out", str(tmp_path / "runs"), "--env-file", str(secret_path),
        "--max-cost", "100", "--concurrency", "1", "--registry", str(tmp_path / "registry.json")])
    return data, args, tmp_path / "runs/tiny/model"


def test_resume_and_order(tmp_path, capsys):
    data, args, root = setup(tmp_path, criteria="short,long")
    session = Sessions()
    assert run_experiment(args, session, lambda _: None) == 0
    prompts = [body["questions"]["include"]["instructions"]["screening_prompt"] for body in session.calls]
    assert [next(x for x in ("short A", "long A", "short B", "long B") if x in p) for p in prompts] == [
        "short A"] * 3 + ["long A"] * 3 + ["short B"] * 3 + ["long B"] * 3
    ledger = root / "direct/short/ledger.jsonl"
    rows = run.read_ledger(ledger)
    row = dict(rows["A:0"], status="failed", p=None)
    run.append(ledger, row)
    row = dict(rows["A:1"], status="no_output", p=None)
    run.append(ledger, row)
    before = ledger.read_bytes()
    with open(ledger, "ab") as handle:
        handle.write(b'{"key":')
    session.calls.clear()
    assert run_experiment(args, session, lambda _: None) == 0
    assert len(session.calls) == 1
    assert ledger.read_bytes().startswith(before)
    assert run.read_ledger(ledger)["A:0"]["status"] == "ok"
    assert run.read_ledger(ledger)["A:1"]["status"] == "no_output"
    session.calls.clear()
    assert run_experiment(args, session, lambda _: None) == 0
    assert not session.calls
    assert "Nothing to send" in capsys.readouterr().out
    for path in root.rglob("*"):
        if path.is_file():
            assert KEY not in path.read_text(encoding="utf-8")


def test_flush_before_next_record(tmp_path):
    _, args, root = setup(tmp_path, reviews=("A",))
    ledger = root / "direct/short/ledger.jsonl"
    def response(body, n):
        if n > 1:
            assert len(run.read_ledger(ledger)) == n - 1
        return Response(payload=ts())
    assert run_experiment(args, Sessions(callback=response), lambda _: None) == 0


@pytest.mark.parametrize("mismatch", ["identity", "instruction"])
def test_resume_refuses(tmp_path, mismatch):
    _, args, root = setup(tmp_path)
    session = Sessions()
    assert run_experiment(args, session, lambda _: None) == 0
    if mismatch == "identity":
        args.prompt_version = "v1.12"
    else:
        path = root / "direct/short/ledger.jsonl"
        row = next(iter(run.read_ledger(path).values()))
        row["instruction_sha256"] = "wrong"
        run.append(path, row)
    session.calls.clear()
    with pytest.raises(ValueError, match="mismatch"):
        run_experiment(args, session, lambda _: None)
    assert not session.calls


def test_failures_and_switch(tmp_path):
    _, args, root = setup(tmp_path, n=12, backend="openrouter", secondary=True)
    args.max_error_retries = 0
    session = Sessions(Response(500, {"usage": {"cost": 0}}))
    assert run_experiment(args, session, lambda _: None) == 3
    assert [b["provider"]["order"][0] for b in session.calls] == ["CoreWeave"] * 10 + ["Second"] * 10
    assert list(run.read_ledger(root / "primary/short/ledger.jsonl")) == [f"A:{i}" for i in range(10)]
    assert list(run.read_ledger(root / "secondary/short/ledger.jsonl")) == [f"A:{i}" for i in range(10)]
    session.calls.clear()
    session.response = Response(payload=oss())
    assert run_experiment(args, session, lambda _: None) == 0
    assert all(b["provider"]["order"] == ["Second"] for b in session.calls)
    assert len(session.calls) == 24


def test_typesafe_consecutive(tmp_path):
    _, args, root = setup(tmp_path, n=12)
    args.max_error_retries = 0
    session = Sessions(Response(500, {"usage": {"cost": 0}}))
    assert run_experiment(args, session, lambda _: None) == 3
    assert len(session.calls) == 10
    assert len(run.read_ledger(root / "direct/short/ledger.jsonl")) == 10


@pytest.mark.parametrize("status", [401, 402, 403, 400])
def test_fatal_and_secrets(tmp_path, capsys, status):
    _, args, root = setup(tmp_path, backend="openrouter", secondary=True)
    error = "Unknown model " + KEY
    session = Sessions(Response(status, {"error": error}))
    assert run_experiment(args, session, lambda _: None) == 4
    assert len(session.calls) == 1
    assert not any(e["event"] == "switch" for e in run.read_rows(root / "events.jsonl"))
    for path in root.rglob("*"):
        if path.is_file():
            assert KEY not in path.read_text(encoding="utf-8")
    captured = capsys.readouterr()
    assert KEY not in captured.out + captured.err


def test_cost_and_unknown(tmp_path):
    _, args, root = setup(tmp_path, n=25)
    args.max_cost = .5
    session = Sessions(Response(payload=ts(cost=.3)))
    assert run_experiment(args, session, lambda _: None) == 5
    assert len(session.calls) == 2
    session.calls.clear()
    assert run_experiment(args, session, lambda _: None) == 5
    assert not session.calls
    other = tmp_path / "other"
    other.mkdir()
    _, args, _ = setup(other, n=25, backend="openrouter")
    payload = oss()
    payload.pop("usage")
    session = Sessions(Response(payload=payload))
    assert run_experiment(args, session, lambda _: None) == 5
    assert len(session.calls) == 20


def test_worker_exception(tmp_path, capsys):
    _, args, root = setup(tmp_path)
    def response(body, n):
        if n == 2:
            raise RuntimeError(KEY)
        return Response(payload=ts())
    assert run_experiment(args, Sessions(callback=response), lambda _: None) == 1
    assert len(run.read_ledger(root / "direct/short/ledger.jsonl")) == 1
    assert "RuntimeError" in (root / "events.jsonl").read_text()
    assert KEY not in capsys.readouterr().out


def test_not_sent(tmp_path):
    data, args, root = setup(tmp_path)
    path = data.path / "records.jsonl.gz"
    rows = list(dataset.json_lines(path))
    rows[0].update(title="", has_title=False)
    path.write_bytes(dataset.gzip_lines(rows))
    data.manifest["files"][path.name] = dataset.sha256(path)
    data.manifest["counts"]["no_title"] = 1
    dataset.json_write(data.path / "dataset.json", data.manifest)
    session = Sessions()
    assert run_experiment(args, session, lambda _: None) == 0
    assert len(session.calls) == 5
    assert run.read_ledger(root / "direct/short/ledger.jsonl")["A:0"]["status"] == "not_sent"


def test_invalid_middle_line(tmp_path):
    path = tmp_path / "ledger.jsonl"
    path.write_text('{broken}\n{}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        run.read_ledger(path)


def test_export(tmp_path):
    data, args, root = setup(tmp_path)
    assert run_experiment(args, Sessions(), lambda _: None) == 0
    folder, out = root / "direct/short", tmp_path / "scores.jsonl.gz"
    rows = run.read_ledger(folder / "ledger.jsonl")
    run.append(folder / "ledger.jsonl", dict(rows["A:0"], status="failed", p=None))
    meta = export.export(folder, data.path, out)
    before = out.read_bytes()
    export.export(folder, data.path, out)
    assert out.read_bytes() == before
    scores = list(dataset.json_lines(out))
    assert len(scores) == 6 and scores[0]["p"] is None and scores[0]["label_ta"] == 1
    assert meta["counts"]["failed"] == 1
    lines = (folder / "ledger.jsonl").read_text().splitlines()
    (folder / "ledger.jsonl").write_text("\n".join(l for l in lines if json.loads(l)["key"] != "B:2") + "\n")
    with pytest.raises(ValueError, match="B"):
        export.export(folder, data.path, out)
    assert export.export(folder, data.path, out, True)["reviews"] == ["A"]
    assert len(list(dataset.json_lines(out))) == 3


def test_probe(tmp_path):
    data, args, root = setup(tmp_path, backend="openrouter")
    probe_args = probe.parser().parse_args(["--dataset", str(data.path), "--model", "model", "--criteria", "short",
        "--subset", "all", "--n", "4", "--out", str(tmp_path / "trial"), "--env-file", args.env_file,
        "--max-cost", "10", "--provider", "Candidate", "--quantization", "bf16", "--registry", args.registry])
    session = Sessions(Response(payload=oss()))
    assert probe.probe(probe_args, session, lambda _: None,
                       sample_rng=np.random.default_rng(np.random.SeedSequence(20260719, spawn_key=(zlib.crc32(b"probe"),))),
                       retry_rng=np.random.default_rng(np.random.SeedSequence(20260719, spawn_key=(zlib.crc32(b"probe_retry"),)))) == 0
    assert not root.exists()
    assert len(session.calls) == 4
    assert session.calls[0]["provider"]["order"] == ["Candidate"]
    assert session.calls[0]["provider"]["quantizations"] == ["bf16"]
    folder = tmp_path / "trial/model__Candidate"
    rows = run.read_rows(folder / "probe.jsonl")
    comparison = tmp_path / "reference.jsonl.gz"
    comparison.write_bytes(dataset.gzip_lines([{"id": r["key"], "p": r["p"]} for r in rows]))
    summary = probe.summarize(rows, comparison)
    assert summary["comparison"]["joined"] == 4
    assert summary["comparison"]["max_absolute_difference"] == 0


def test_missing_record_resume(tmp_path):
    _, args, root = setup(tmp_path, n=5, reviews=("A",))
    args.max_cost = .5
    session = Sessions(Response(payload=ts(cost=.3)))
    assert run_experiment(args, session, lambda _: None) == 5
    args.max_cost = 10
    session.calls.clear()
    assert run_experiment(args, session, lambda _: None) == 0
    assert len(session.calls) == 3
    assert len(run.read_ledger(root / "direct/short/ledger.jsonl")) == 5


def test_failures_across_variants_and_reset(tmp_path):
    _, args, _ = setup(tmp_path, n=2, criteria="short,long", reviews=("A",))
    args.max_error_retries, args.consecutive_failures = 0, 3
    session = Sessions(Response(500, {"usage": {"cost": 0}}))
    assert run_experiment(args, session, lambda _: None) == 3
    assert len(session.calls) == 3
    other = tmp_path / "other"
    other.mkdir()
    _, args, _ = setup(other, n=4, reviews=("A",))
    args.max_error_retries, args.consecutive_failures = 0, 3
    session = Sessions(callback=lambda body, n: Response(payload=ts()) if n == 2 else Response(500, {"usage": {"cost": 0}}))
    assert run_experiment(args, session, lambda _: None) == 2
    assert len(session.calls) == 4


@pytest.mark.parametrize("stop_kind", ["fatal", "worker", "interrupt"])
def test_inflight_finish_and_unsent_skip(tmp_path, monkeypatch, stop_kind):
    _, args, root = setup(tmp_path, n=10, reviews=("A",))
    args.concurrency = 2
    barrier = threading.Barrier(2)
    class ConcurrentSessions(Sessions):
        def post(self, url, **kwargs):
            with self.lock:
                self.calls.append(kwargs["json"])
                n = len(self.calls)
            barrier.wait(timeout=5)
            if n == 1 and stop_kind == "fatal":
                return Response(401)
            if n == 1 and stop_kind == "worker":
                raise RuntimeError(KEY)
            time.sleep(.05)
            return Response(payload=ts())
    if stop_kind == "interrupt":
        original = run.queue.Queue.get
        raised = False
        def interrupted_get(self, *a, **kw):
            nonlocal raised
            if not raised:
                raised = True
                raise KeyboardInterrupt()
            return original(self, *a, **kw)
        monkeypatch.setattr(run.queue.Queue, "get", interrupted_get)
    session = ConcurrentSessions()
    code = run_experiment(args, session, lambda _: None)
    assert code == {"fatal": 4, "worker": 1, "interrupt": 2}[stop_kind]
    rows = run.read_ledger(root / "direct/short/ledger.jsonl")
    assert len(session.calls) == 2
    assert len(rows) == (1 if stop_kind == "worker" else 2)
    assert all(row["key"] in ("A:0", "A:1") for row in rows.values())


def test_cost_includes_retries(tmp_path):
    _, args, root = setup(tmp_path, n=1, reviews=("A",))
    args.max_cost = .5
    def response(body, n):
        return Response(500, {"usage": {"cost": .3}}) if n == 1 else Response(payload=ts(cost=.3))
    session = Sessions(callback=response)
    assert run_experiment(args, session, lambda _: None) == 5
    row = run.read_ledger(root / "direct/short/ledger.jsonl")["A:0"]
    assert row["p"] == .4 and row["cost"] == pytest.approx(.6)
    assert row["attempts"] == 2 and row["cost_source"] == "reported"


def test_estimated_cost(tmp_path):
    _, args, root = setup(tmp_path, n=1, reviews=("A",))
    payload = ts()
    del payload["usage"]["cost"]
    assert run_experiment(args, Sessions(Response(payload=payload)), lambda _: None) == 0
    row = run.read_ledger(root / "direct/short/ledger.jsonl")["A:0"]
    assert row["cost"] == pytest.approx(100 * .038 / 1e6)
    assert row["cost_source"] == "estimated"


def test_no_output_terminal(tmp_path):
    _, args, root = setup(tmp_path, n=1, reviews=("A",))
    session = Sessions(Response(payload={"usage": {"cost": 0}}))
    assert run_experiment(args, session, lambda _: None) == 0
    row = run.read_ledger(root / "direct/short/ledger.jsonl")["A:0"]
    assert row["status"] == "no_output" and row["p"] is None and row["attempts"] == 2
    session.calls.clear()
    assert run_experiment(args, session, lambda _: None) == 0
    assert not session.calls


def test_probe_sample_is_model_independent(tmp_path):
    data = make_data(tmp_path / "data", n=10)
    def rng():
        return np.random.default_rng(np.random.SeedSequence(20260719, spawn_key=(zlib.crc32(b"probe"),)))
    first = probe.sample(data, ["A", "B"], 8, rng())
    second = probe.sample(data, ["B", "A"], 8, rng())
    assert [r["id"] for r in first] == [r["id"] for r in second]
    assert len({r["id"] for r in first}) == 8



def test_many_transient_errors(tmp_path):
    _, args, root = setup(tmp_path, n=20, backend="openrouter", reviews=("A",))
    args.consecutive_failures = 30
    session = Sessions(callback=lambda body, n: Response(429) if n <= 25 else Response(payload=oss()))
    assert run_experiment(args, session, lambda _: None) == 2
    rows = list(run.read_ledger(root / "primary/short/ledger.jsonl").values())
    assert any(row["status"] == "ok" for row in rows)
    assert sum(row["unknown_cost_responses"] for row in rows) == 0
    assert all(row["cost_source"] == "reported" for row in rows if row["status"] == "ok")


@pytest.mark.parametrize("response", [Response(429), Response(500), Response(payload={"error": "oops"}),
                                     Response(payload=[]), Response(payload=ValueError())])
def test_errors_do_not_estimate_cost(tmp_path, response):
    _, args, root = setup(tmp_path, n=1, reviews=("A",))
    session = Sessions(callback=lambda body, n: response if n == 1 else Response(payload=ts(cost=.2)))
    assert run_experiment(args, session, lambda _: None) == 0
    row = run.read_ledger(root / "direct/short/ledger.jsonl")["A:0"]
    assert row["cost"] == .2 and row["cost_source"] == "reported"
    assert row["unknown_cost_responses"] == 0


@pytest.mark.parametrize("payload", [oss(), {}])
def test_billable_unknown_cost(tmp_path, payload):
    _, args, root = setup(tmp_path, n=1, backend="openrouter", reviews=("A",))
    payload = dict(payload)
    payload.pop("usage", None)
    assert run_experiment(args, Sessions(Response(payload=payload)), lambda _: None) == 0
    row = run.read_ledger(root / "primary/short/ledger.jsonl")["A:0"]
    assert row["cost_source"] == "unknown"
    assert row["unknown_cost_responses"] == (1 if "choices" in payload else 2)


class TrackedSessions:
    def __init__(self, callback=None):
        self.created = []
        self.callback = callback

    def __call__(self):
        session = Sessions(callback=self.callback)
        session.closed = False
        owner = threading.get_ident()
        original_post = session.post
        def post(*args, **kwargs):
            assert threading.get_ident() == owner
            assert not session.closed
            return original_post(*args, **kwargs)
        def close():
            assert not session.closed
            session.closed = True
        session.post, session.close = post, close
        self.created.append(session)
        return session


@pytest.mark.parametrize("failure", [False, True])
def test_worker_session_reuse(tmp_path, failure):
    _, args, _ = setup(tmp_path, n=10, reviews=("A", "B"))
    args.concurrency = 2
    barrier = threading.Barrier(2)
    def response(body, n):
        if n == 1:
            barrier.wait(timeout=5)
        if failure:
            raise RuntimeError("worker failure")
        return Response(payload=ts())
    factory = TrackedSessions(response)
    assert run_experiment(args, factory, lambda _: None) == (1 if failure else 0)
    assert len(factory.created) == 2
    assert all(session.closed for session in factory.created)
    if not failure:
        assert sum(len(session.calls) for session in factory.created) == 20


def test_probe_session_reuse(tmp_path):
    data, args, _ = setup(tmp_path)
    args.n, args.provider, args.quantization, args.compare_scores = 4, None, None, None
    factory = TrackedSessions()
    assert probe.probe(args, factory, lambda _: None,
                       sample_rng=np.random.default_rng(1), retry_rng=np.random.default_rng(2)) == 0
    assert len(factory.created) == 1
    assert factory.created[0].closed
    assert len(factory.created[0].calls) == 4


def test_identity_refusal_message(tmp_path, monkeypatch, capsys):
    _, args, _ = setup(tmp_path)
    assert run_experiment(args, Sessions(), lambda _: None) == 0
    args.prompt_version = "v1.12"
    monkeypatch.setattr(run.argparse.ArgumentParser, "parse_args", lambda self: args)
    with pytest.raises(SystemExit) as exc:
        run.main()
    assert exc.value.code == 1
    assert "Run refused: ValueError: manifest identity mismatch" in capsys.readouterr().out


@pytest.mark.parametrize("module", [run, probe])
def test_refusal_redacts_key(tmp_path, monkeypatch, capsys, module):
    _, args, _ = setup(tmp_path)
    monkeypatch.setattr(module.argparse.ArgumentParser, "parse_args", lambda self: args)
    def fail(*a, **kw):
        raise ValueError("invalid " + KEY)
    monkeypatch.setattr(module, "_run" if module is run else "_probe", fail)
    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert f"{module.__name__.split('.')[-1].title()} refused: ValueError: invalid [REDACTED]" in captured.out
    assert KEY not in captured.out + captured.err
    assert "Traceback" not in captured.out + captured.err
