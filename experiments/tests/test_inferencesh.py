from pathlib import Path

import numpy as np
import pytest
import requests

from tiab_exp import backends, dataset, inferencesh, probe, prompt, retry, run
from test_backends import Response
from test_run import KEY, run_experiment, setup


MODEL = "Decision-2.0-Lux-9B"
URL = backends.ENDPOINTS["inferencesh"]
HEADERS = {"Authorization": "Bearer " + KEY,
           "User-Agent": "tiab-exp (+https://github.com/youkiti/tiab-screening-simulation)"}


def completed(p=.4, model=MODEL):
    return {"data": {"status": 10, "output": {
        "model": model, "input_tokens": 244, "nouls": {"include": {"noul": p}}}}}


class Clock:
    def __init__(self):
        self.now, self.sleeps = 0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class Session:
    def __init__(self, polls=(), post=None, cancel=None):
        self.polls = iter(polls)
        self.response = post if post is not None else Response(payload={"data": {"id": "task-1", "status": 1}})
        self.cancel_response = cancel if cancel is not None else Response()
        self.posts, self.gets, self.cancels, self.closed = [], [], [], 0

    def __call__(self):
        return self

    def close(self):
        self.closed += 1

    def post(self, url, **kwargs):
        if url.endswith("/cancel"):
            self.cancels.append((url, kwargs))
            if isinstance(self.cancel_response, Exception):
                raise self.cancel_response
            return self.cancel_response
        self.posts.append((url, kwargs))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def get(self, url, **kwargs):
        self.gets.append((url, kwargs))
        response = next(self.polls)
        if isinstance(response, Exception):
            raise response
        return response


def send(session, clock=None):
    clock = clock or Clock()
    return inferencesh.Session(session, clock.sleep, clock).post(
        URL, headers=HEADERS, json={"app": "infsh/model@version"}, timeout=(15, 120), allow_redirects=False)


def assert_cancelled(session):
    assert session.cancels == [("https://api.inference.sh/tasks/task-1/cancel",
                               dict(headers=HEADERS, timeout=(15, 30), allow_redirects=False))]


def test_request():
    config = backends.load_registry()["decision-2.0-lux-9b"]
    record = dataset.record("A", 1, "T", "", 0, 0)
    url, headers, body = backends.build_request(config, record, "I", KEY)
    assert url == URL and headers == HEADERS
    assert body == {"app": config["model_id"], "input": {
        "state": {"title": "T", "abstract": "(no abstract)"},
        "nouls": [{"id": "include", "instructions": {"screening_prompt": "I", "question": prompt.QUESTION}}]}}


@pytest.mark.parametrize("phase", ["post", "get"])
@pytest.mark.parametrize("error", [requests.exceptions.ConnectionError, requests.exceptions.Timeout,
                                   requests.exceptions.ChunkedEncodingError, TimeoutError, ConnectionError])
def test_transport_propagates(phase, error):
    exc = error("transport")
    session = Session(post=exc) if phase == "post" else Session([exc])
    with pytest.raises(error) as caught:
        send(session)
    assert caught.value is exc
    if phase == "get":
        assert_cancelled(session)
    else:
        assert not session.cancels


@pytest.mark.parametrize("phase", ["post", "get"])
@pytest.mark.parametrize("status", [201, 400, 401, 402, 403, 404, 408, 409, 425, 429, 500, 503])
def test_http_response_unchanged(phase, status):
    response = Response(status, {"error": "service"}, {"Retry-After": "3"})
    session = Session(post=response) if phase == "post" else Session([response])
    assert send(session) is response
    if phase == "post":
        assert not session.gets and not session.cancels
    else:
        assert_cancelled(session)


@pytest.mark.parametrize("phase", ["post", "get"])
@pytest.mark.parametrize("payload", [ValueError("json"), None, [], {}, {"data": []}, {"data": None}])
def test_malformed(phase, payload):
    response = Response(payload=payload)
    session = Session(post=response) if phase == "post" else Session([response])
    result = send(session)
    assert result.status_code == 502
    assert result.json() == {"error": "MalformedTaskResponse"}
    assert result.text and result.headers == {}
    if phase == "get":
        assert_cancelled(session)
    else:
        assert not session.cancels


@pytest.mark.parametrize("data", [{}, {"id": None}, {"id": 1}])
def test_post_requires_string_id(data):
    session = Session(post=Response(payload={"data": data}))
    assert send(session).status_code == 502
    assert not session.cancels


def test_nonterminal_states_and_complete():
    session = Session([Response(payload={"data": {"status": s}}) for s in range(1, 10)] +
                      [Response(payload=completed())])
    clock = Clock()
    response = send(session, clock)
    assert response.status_code == 200
    assert response.json() == {"id": "task-1", "provider": "inference.sh", "model": MODEL,
                               "output": completed()["data"]["output"], "usage": {"input_tokens": 244}}
    assert len(session.posts) == 1 and len(session.gets) == 10
    assert not session.cancels
    assert clock.sleeps == [.5] * 10
    for url, kwargs in session.gets:
        assert url == "https://api.inference.sh/tasks/task-1"
        assert kwargs == dict(headers=HEADERS, timeout=(15, 120), allow_redirects=False)
    inferencesh.Session(session).close()
    assert session.closed == 1


@pytest.mark.parametrize("output", [None, [], "invalid"])
def test_missing_output(output):
    response = send(Session([Response(payload={"data": {"status": 10, "output": output}})]))
    assert response.json()["output"] == {}
    with pytest.raises(backends.Unreadable):
        backends.parse_response(response.json(), "inferencesh")


def test_over_limit():
    session = Session([Response(payload={"data": {
        "status": 11, "output": None, "error": "question max_length_exceeded details"}})])
    response = send(session)
    assert not session.cancels
    assert response.status_code == 200
    assert response.json() == {"id": "task-1", "provider": "inference.sh", "rejected": "max_length_exceeded"}


@pytest.mark.parametrize("status,error", [(11, "x" * 220), (11, None), (12, "cancelled"), (12, None)])
def test_task_failed(status, error):
    session = Session([Response(payload={"data": {"status": status, "error": error}})])
    response = send(session)
    assert not session.cancels
    assert response.status_code == 502
    assert response.json() == {"error": "TaskFailed: " + str(error or status)}


def test_task_error_key_redacted_before_truncation():
    error = "x" * (200 - len("TaskFailed: ") - 5) + KEY
    session = Session([Response(payload={"data": {"status": 11, "error": error}})])
    clock = Clock()
    outcome = retry.execute(lambda: send(session, clock), lambda p: None, retry.Policy(0),
        method="POST", url=URL, sleep=clock.sleep, rng=np.random.default_rng(1), key=KEY)
    assert outcome.status == "failed" and KEY[:5] not in outcome.error and "[REDACTED]"[:5] in outcome.error


@pytest.mark.parametrize("post_seconds", [299, 300])
def test_deadline_includes_post(post_seconds):
    clock = Clock()
    class SlowSession(Session):
        def post(self, url, **kwargs):
            if not url.endswith("/cancel"):
                clock.now += post_seconds
            return super().post(url, **kwargs)
    session = SlowSession([Response(payload={"data": {"status": 9}})])
    with pytest.raises(requests.exceptions.Timeout):
        send(session, clock)
    assert clock.now == 300 and len(session.gets) == (1 if post_seconds == 299 else 0)
    assert_cancelled(session)


@pytest.mark.parametrize("error", [requests.exceptions.RequestException, TimeoutError, ConnectionError])
@pytest.mark.parametrize("outcome", ["transport", "http", "malformed", "deadline"])
def test_cancel_exception_ignored(error, outcome):
    check_cancel_failure(error("cancel"), outcome)


@pytest.mark.parametrize("outcome", ["transport", "http", "malformed", "deadline"])
def test_cancel_http_error_ignored(outcome):
    check_cancel_failure(Response(500), outcome)


def check_cancel_failure(cancel, outcome):
    original = requests.exceptions.Timeout("poll") if outcome == "transport" else Response(503)
    if outcome == "malformed":
        original = Response(payload=[])
    session = Session([original], cancel=cancel)
    if outcome == "deadline":
        ticks = iter([0, 300])
        with pytest.raises(requests.exceptions.Timeout):
            inferencesh.Session(session, monotonic=lambda: next(ticks)).post(URL, headers=HEADERS)
    elif outcome == "transport":
        with pytest.raises(requests.exceptions.Timeout) as caught:
            send(session)
        assert caught.value is original
    else:
        result = send(session)
        if outcome == "http":
            assert result is original
        else:
            assert result.status_code == 502 and result.json() == {"error": "MalformedTaskResponse"}
    assert_cancelled(session)


@pytest.mark.parametrize("p", [0, 1, .4])
def test_parse_ok(p):
    payload = send(Session([Response(payload=completed(p))])).json()
    result = backends.parse_response(payload, "inferencesh", expected_model=MODEL)
    assert result.p == p and result.extras == {"response_id": "task-1"}
    assert result.input_tokens == 244 and result.output_tokens is None and result.cost is None
    payload["usage"].update(output_tokens=99, cost=99)
    assert backends.metadata(payload, "inferencesh")["cost"] is None
    assert backends.metadata(payload, "inferencesh")["output_tokens"] is None


@pytest.mark.parametrize("p", [None, True, "0.4", -.1, 1.1, float("nan"), float("inf")])
def test_unreadable_one_retry(p):
    session = Session([Response(payload=completed(p)) for _ in range(2)])
    clock = Clock()
    outcome = retry.execute(lambda: send(session, clock),
        lambda p: backends.parse_response(p, "inferencesh", expected_model=MODEL), retry.Policy(),
        method="POST", url=URL, sleep=clock.sleep, rng=np.random.default_rng(1))
    assert (outcome.status, outcome.attempts, outcome.unreadable_retries, outcome.error_retries) == ("no_output", 2, 1, 0)


@pytest.mark.parametrize("first", [requests.exceptions.Timeout(),
    Response(503, {"error": "unavailable"}, {"Retry-After": "3"}),
    Response(payload=[]), Response(payload={"data": {"status": 11, "error": "failed"}})])
def test_poll_error_retries(first):
    session = Session([first, Response(payload=completed())])
    clock = Clock()
    delays = []
    outcome = retry.execute(lambda: send(session, clock),
        lambda p: backends.parse_response(p, "inferencesh", expected_model=MODEL), retry.Policy(),
        method="POST", url=URL, sleep=delays.append, rng=np.random.default_rng(1))
    assert (outcome.status, outcome.attempts, outcome.error_retries, outcome.unreadable_retries) == ("ok", 2, 1, 0)
    assert len(session.posts) == 2 and len(delays) == 1
    if isinstance(first, Response) and first.status_code == 503:
        assert delays == [3]


@pytest.mark.parametrize("field,value", [("model_id", "infsh/model"), ("model_id", "infsh/model@"),
    ("model_id", "infsh/model@latest"), ("model_id", "infsh/model@preview"),
    ("model_id", "~infsh/model@1"), ("expected_model", None), ("expected_model", ""), ("expected_model", " ")])
def test_registry_validation(tmp_path, field, value):
    config = backends.load_registry()["decision-2.0-lux-9b"]
    config[field] = value
    if value is None:
        del config[field]
    path = tmp_path / "registry.json"
    dataset.json_write(path, {"model": config})
    with pytest.raises(ValueError):
        backends.load_registry(path)


def setup_inferencesh(tmp_path, n=1):
    _, args, root = setup(tmp_path, n=n, reviews=("A",))
    config = backends.load_registry()["decision-2.0-lux-9b"]
    dataset.json_write(args.registry, {"model": config})
    Path(args.env_file).write_text("INFERENCE_API_KEY=" + KEY, encoding="utf-8")
    return args, root


def test_run_resume(tmp_path):
    args, root = setup_inferencesh(tmp_path)
    session = Session([Response(payload={"data": {"status": 9}}), Response(payload=completed())])
    assert run_experiment(args, session, lambda _: None) == 0
    row, = run.read_rows(root / "direct/short/ledger.jsonl")
    assert {k: row[k] for k in ("status", "p", "model_returned", "provider", "input_tokens", "response_id")} == {
        "status": "ok", "p": .4, "model_returned": MODEL, "provider": "inference.sh",
        "input_tokens": 244, "response_id": "task-1"}
    assert row["cost"] == 0 and row["unknown_cost_responses"] == 0
    assert len(session.posts) == 1 and len(session.gets) == 2 and session.closed == 1
    assert run_experiment(args, session, lambda _: None) == 0
    assert len(session.posts) == 1 and len(session.gets) == 2
    for path in root.rglob("*.jsonl"):
        assert KEY not in path.read_text(encoding="utf-8")


def test_rejected_ledger(tmp_path):
    args, root = setup_inferencesh(tmp_path)
    session = Session([Response(payload={"data": {"status": 11, "error": "max_length_exceeded"}})])
    assert run_experiment(args, session, lambda _: None) == 0
    row, = run.read_rows(root / "direct/short/ledger.jsonl")
    assert (row["status"], row["error"], row["p"], row["attempts"], row["error_retries"], row["unreadable_retries"]) == (
        "no_output", "max_length_exceeded", None, 1, 0, 0)
    assert row["response_id"] == "task-1"
    assert run_experiment(args, session, lambda _: None) == 0
    assert len(session.posts) == 1


@pytest.mark.parametrize("model", ["wrong", None, KEY])
def test_wrong_model_fatal(tmp_path, model):
    args, root = setup_inferencesh(tmp_path, n=3)
    payload = completed(model=model)
    if model is None:
        del payload["data"]["output"]["model"]
    session = Session([Response(payload=payload)])
    assert run_experiment(args, session, lambda _: None) == 4
    row, = run.read_rows(root / "direct/short/ledger.jsonl")
    assert row["status"] == "failed" and row["fatal"] is True and row["p"] is None
    assert row["error"] == "UnexpectedModel: " + ("[REDACTED]" if model == KEY else str(model))
    assert row["attempts"] == 1 and len(session.posts) == 1
    assert run.read_rows(root / "events.jsonl")[-1]["exit_code"] == 4
    for path in root.rglob("*.jsonl"):
        assert KEY not in path.read_text(encoding="utf-8")


def test_probe_wraps_session(tmp_path):
    args, _ = setup_inferencesh(tmp_path)
    args.n, args.provider, args.quantization, args.compare_scores = 1, None, None, None
    session = Session([Response(payload=completed())])
    assert probe.probe(args, session, lambda _: None, sample_rng=np.random.default_rng(1),
                       retry_rng=np.random.default_rng(2)) == 0
    assert len(session.posts) == 1 and len(session.gets) == 1 and session.closed == 1
