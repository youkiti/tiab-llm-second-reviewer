import math
import re
from pathlib import Path

import numpy as np
import pytest
import requests

from tiab_exp import backends, dataset, prompt, retry


class Response:
    def __init__(self, status=200, payload=None, headers=None, text=""):
        self.status_code, self.payload = status, payload
        self.headers, self.text = headers or {}, text

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def ts(p=.4, cost=0):
    return {"answers": {"include": {"noul": p}}, "model": "returned", "id": "id",
            "usage": {"input_tokens": 100, "output_tokens": 1, "cost": cost}}


def oss(token="include", inc=.6, exc=.3, leading=False):
    content = [{"token": token, "top_logprobs": [{"token": "include", "logprob": math.log(inc)},
                                                  {"token": "exclude", "logprob": math.log(exc)}]}]
    if leading:
        content.insert(0, {"token": " \n", "top_logprobs": []})
    return {"choices": [{"message": {"content": token}, "logprobs": {"content": content}}],
            "provider": "CoreWeave", "model": "returned", "usage": {"cost": 0}}


def test_prompt():
    spec = (Path(__file__).resolve().parents[2] / "docs/probability_output_spec.md").read_text(encoding="utf-8")
    block = re.search(r"```text\n(.*?)```", spec, re.S)[1].removesuffix("\n")
    assert prompt.TEMPLATES["v1.13"] == block
    assert prompt.TEMPLATES["v1.12"] == "".join(l for l in block.splitlines(keepends=True) if not l.startswith("Do not exclude a record only because"))
    assert "{{CRITERIA}}" not in prompt.instruction("v1.13", "C")


def test_requests():
    registry = backends.load_registry()
    record = dataset.record("A", 1, "T", "  ", 0, 0)
    url, headers, body = backends.build_request(registry["jev-1.13.0"], record, "I", "KEY")
    assert url == backends.ENDPOINTS["typesafe"] and headers == {"Authorization": "Bearer KEY"}
    assert body == {"model": "jev-1.13.0", "state": {"title": "T", "abstract": "(no abstract)"},
                    "questions": {"include": {"type": "noul", "instructions": {"screening_prompt": "I", "question": prompt.QUESTION}}}}
    config = dict(registry["qwen3.8-27b"], providers={"primary": {"name": "CoreWeave", "quantization": "fp8"}})
    _, _, body = backends.build_request(config, record, "I", "KEY")
    assert body == {"model": "qwen/qwen3.8-27b", "messages": [{"role": "system", "content": "I"},
                    {"role": "user", "content": prompt.USER.format(title="T", abstract="(no abstract)")}],
                    "temperature": 0, "max_tokens": 16, "logprobs": True, "top_logprobs": 10,
                    "reasoning": {"enabled": False}, "usage": {"include": True},
                    "provider": {"order": ["CoreWeave"], "allow_fallbacks": False,
                                 "require_parameters": True, "quantizations": ["fp8"]}}


@pytest.mark.parametrize("p", [1.2, -.1, float("nan"), True, "0.4", None])
def test_typesafe_invalid(p):
    with pytest.raises(backends.Unreadable):
        backends.parse_response(ts(p))


def test_typesafe_endpoints():
    assert backends.parse_response(ts(0)).p == 0
    assert backends.parse_response(ts(1)).p == 1
    with pytest.raises(backends.Unreadable):
        backends.parse_response({})


@pytest.mark.parametrize("token,leading", [("include", False), ("exclude", False), ("Include", True), ("ex", False), ("incl", False)])
def test_openrouter(token, leading):
    payload = oss(token, leading=leading)
    if token == "ex":
        payload["choices"][0]["logprobs"]["content"].append({"token": "clude"})
    assert backends.parse_response(payload, "openrouter").p == pytest.approx(2 / 3)


@pytest.mark.parametrize("payload", [oss("maybe"), oss("in"), oss(inc=.2, exc=.2), {"choices": [{}]}])
def test_openrouter_invalid(payload):
    with pytest.raises(backends.Unreadable):
        backends.parse_response(payload, "openrouter")


def execute(responses, **kwargs):
    calls, sleeps = [], []
    def send():
        calls.append(1)
        response = responses[min(len(calls) - 1, len(responses) - 1)]
        if isinstance(response, Exception):
            raise response
        return response
    result = retry.execute(send, backends.parse_response, kwargs.pop("policy", retry.Policy()),
                           method=kwargs.pop("method", "POST"), url=kwargs.pop("url", backends.ENDPOINTS["typesafe"]),
                           sleep=sleeps.append, rng=np.random.default_rng(np.random.SeedSequence(1)), **kwargs)
    return result, calls, sleeps


@pytest.mark.parametrize("response,status,fatal,attempts", [
    (Response(payload=ts()), "ok", False, 1),
    (Response(payload={"error": "oops"}), "failed", False, 4),
    (Response(payload=ValueError()), "failed", False, 4),
    (Response(payload=[]), "failed", False, 4),
    (Response(payload={}), "no_output", False, 2),
    *[(Response(s), "failed", False, 4) for s in (400, 408, 409, 425, 429, 500, 599)],
    *[(Response(s), "failed", True, 1) for s in (401, 402, 403)],
    *[(Response(400, {"error": t}), "failed", True, 1) for t in ("Unknown model", "cannot be disabled", "Reasoning is mandatory")],
    (Response(404), "failed", False, 1),
    (Response(302), "failed", False, 1),
    (requests.Timeout("KEY"), "failed", False, 4),
    (requests.ConnectionError("KEY"), "failed", False, 4),
    (requests.exceptions.ChunkedEncodingError("KEY"), "failed", False, 4),
    (requests.exceptions.ContentDecodingError("KEY"), "failed", False, 4),
])
def test_classification(response, status, fatal, attempts):
    result, calls, _ = execute([response], key="KEY")
    assert (result.status, result.fatal, result.attempts) == (status, fatal, attempts)
    assert len(calls) == attempts
    assert "KEY" not in (result.error or "")


def test_retry_counters_and_guards():
    result, _, sleeps = execute([Response(429, headers={"Retry-After": "200"}), Response(payload={}),
                                Response(500), Response(payload=ts())])
    assert (result.attempts, result.error_retries, result.unreadable_retries) == (4, 2, 1)
    assert sleeps[0] == 120 and 4 <= sleeps[1] <= 8
    assert execute([], has_title=False)[0].status == "not_sent"
    assert execute([], stopped=lambda: True)[0] is None
    assert execute([Response(payload={"error": "SECRET"})], key="SECRET")[0].error.endswith("[REDACTED]")
    for kwargs in ({"url": "https://example.com"}, {"method": "GET"}, {"url": backends.ENDPOINTS["typesafe"] + "?key=x"}):
        with pytest.raises(ValueError, match="allowlist"):
            execute([], **kwargs)


def test_independent_retry_exhaustion():
    result, _, _ = execute([Response(payload={}), Response(500), Response(payload={})], policy=retry.Policy(1))
    assert result.status == "no_output" and result.error_retries == 1 and result.unreadable_retries == 1
    result, _, _ = execute([Response(500), Response(payload={}), Response(500)], policy=retry.Policy(1))
    assert result.status == "failed" and result.error_retries == 1 and result.unreadable_retries == 1


def test_candidate_prefixes():
    payload = oss("Include")
    candidates = payload["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    candidates[:] = [{"token": " inc", "logprob": math.log(.2)},
                     {"token": "INCLusion", "logprob": math.log(.2)},
                     {"token": "ex", "logprob": math.log(.1)},
                     {"token": "EXCLuded", "logprob": math.log(.1)},
                     {"token": "in", "logprob": math.log(.3)}]
    assert backends.parse_response(payload, "openrouter").p == pytest.approx(2 / 3)


@pytest.mark.parametrize("change", [{"backend": "other"}, {"model_id": "jev-latest"}, {"model_id": "~jev"},
                                     {"model_id": "jev-preview"}, {"backend": "openrouter"}])
def test_registry(tmp_path, change):
    config = backends.load_registry()["jev-1.13.0"]
    config.update(change)
    path = tmp_path / "registry.json"
    dataset.json_write(path, {"model": config})
    with pytest.raises(ValueError):
        backends.load_registry(path)



def test_prompt_v112_literal():
    assert prompt.instruction("v1.12", "X") == (
        "You are a screener for a systematic review.\n"
        "Sensitivity is paramount in systematic reviews to avoid missing relevant studies.\n"
        "If you are unsure or if the full text is required to make a definitive decision, "
        "you MUST include the study.\n\n"
        "## Inclusion Criteria\nX\n\n"
        "Include studies that meet the inclusion criteria.\n"
        "Exclude studies that do not meet the criteria or are clearly irrelevant.")


def test_positive_logprob():
    payload = oss(inc=2, exc=1)
    assert backends.parse_response(payload, "openrouter").p == pytest.approx(2 / 3)


@pytest.mark.parametrize("logprob", [None, "0", True, float("nan"), float("inf"), -float("inf")])
def test_invalid_logprob(logprob):
    payload = oss()
    payload["choices"][0]["logprobs"]["content"][0]["top_logprobs"][0]["logprob"] = logprob
    with pytest.raises(backends.Unreadable):
        backends.parse_response(payload, "openrouter")


@pytest.mark.parametrize("message", [None, {}, {"content": None}, {"content": 3}, "include"])
def test_optional_answer(message):
    payload = oss()
    choice = payload["choices"][0]
    choice["message"] = message
    output = backends.parse_response(payload, "openrouter")
    assert output.p == pytest.approx(2 / 3)
    assert output.extras["answer"] == ""
    del choice["message"]
    assert backends.parse_response(payload, "openrouter").extras["answer"] == ""
