"""Pure request builders and response parsers for pinned model backends."""

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .prompt import QUESTION, USER, abstract_text

ENDPOINTS = {"typesafe": "https://api.typesafe.ai/v1/systemone",
             "openrouter": "https://openrouter.ai/api/v1/chat/completions",
             "inferencesh": "https://api.inference.sh/apps/run"}
DEFAULT_REGISTRY = Path(__file__).resolve().parents[1] / "models.json"


class Unreadable(ValueError):
    """The response cannot supply a valid screening probability."""


class Rejected(ValueError):
    """The input cannot be scored, even after retrying."""


class UnexpectedModel(ValueError):
    """The response is from a model other than the pinned model."""


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass
class Output:
    p: float
    model_returned: str | None = None
    provider: str | None = None
    input_tokens: float | None = None
    output_tokens: float | None = None
    cost: float | None = None
    extras: dict = field(default_factory=dict)


def load_registry(path=DEFAULT_REGISTRY):
    registry = json.loads(Path(path).read_text(encoding="utf-8"))
    for name, entry in registry.items():
        model = entry.get("model_id", "")
        if entry.get("backend") not in ENDPOINTS:
            raise ValueError(f"{name}: unknown backend")
        if not isinstance(model, str) or not model or model.startswith("~") or any(
                word in model.lower() for word in ("latest", "preview")):
            raise ValueError(f"{name}: model id must be pinned")
        if entry["backend"] == "inferencesh":
            if not re.fullmatch(r"[^/@\s]+/[^/@\s]+@[^/@\s]+", model):
                raise ValueError(f"{name}: version-pinned app id required")
            if not isinstance(entry.get("expected_model"), str) or not entry["expected_model"].strip():
                raise ValueError(f"{name}: expected_model required")
        if entry["backend"] == "openrouter":
            providers = entry.get("providers") or {}
            if (not isinstance(providers, dict) or not isinstance(providers.get("primary"), dict)
                    or not providers["primary"].get("name")):
                raise ValueError(f"{name}: primary provider required")
            if set(providers) - {"primary", "secondary"}:
                raise ValueError(f"{name}: unknown provider slot")
            for provider in providers.values():
                if provider is not None and (not isinstance(provider, dict) or not isinstance(provider.get("name"), str)
                        or not provider["name"] or (provider.get("quantization") is not None
                        and not isinstance(provider["quantization"], str))):
                    raise ValueError(f"{name}: invalid provider")
        if not isinstance(entry.get("key_env"), str) or not entry["key_env"]:
            raise ValueError(f"{name}: key_env required")
        if type(entry.get("concurrency")) is not int or entry["concurrency"] < 1:
            raise ValueError(f"{name}: positive concurrency required")
    return registry


def build_request(config, record, instruction, key, provider=None):
    backend = config["backend"]
    body = {"model": config["model_id"]}
    headers = {"Authorization": "Bearer " + key}
    if backend == "typesafe":
        body.update(state={"title": record["title"], "abstract": abstract_text(record)},
                    questions={"include": {"type": "noul", "instructions": {
                        "screening_prompt": instruction, "question": QUESTION}}})
    elif backend == "inferencesh":
        headers["User-Agent"] = "tiab-exp (+https://github.com/youkiti/tiab-screening-simulation)"
        body = {"app": config["model_id"], "input": {
            "state": {"title": record["title"], "abstract": abstract_text(record)},
            "nouls": [{"id": "include", "instructions": {
                "screening_prompt": instruction, "question": QUESTION}}]}}
    elif backend == "openrouter":
        provider = provider or config["providers"]["primary"]
        pin = dict(order=[provider["name"]], allow_fallbacks=False, require_parameters=True)
        if provider.get("quantization"):
            pin["quantizations"] = [provider["quantization"]]
        body.update(messages=[{"role": "system", "content": instruction}, {"role": "user", "content":
                    USER.format(title=record["title"], abstract=abstract_text(record))}],
                    temperature=0, max_tokens=16, logprobs=True, top_logprobs=10,
                    reasoning={"enabled": False}, usage={"include": True}, provider=pin)
    else:
        raise ValueError("unknown backend")
    return ENDPOINTS[backend], headers, body


def side(token):
    letters = re.sub("[^a-zA-Z]", "", token).lower()
    if (len(letters) >= 3 and "include".startswith(letters)) or letters.startswith("incl"):
        return "include"
    if (len(letters) >= 2 and "exclude".startswith(letters)) or letters.startswith("excl"):
        return "exclude"
    return None


def metadata(payload, backend):
    usage = payload.get("usage") or {}
    if not isinstance(usage, dict):
        usage = {}
    fields = ("input_tokens", "output_tokens") if backend in ("typesafe", "inferencesh") else ("prompt_tokens", "completion_tokens")
    return dict(model_returned=payload.get("model") if isinstance(payload.get("model"), str) else None,
                provider=payload.get("provider") if isinstance(payload.get("provider"), str) else None,
                input_tokens=usage.get(fields[0]) if numeric(usage.get(fields[0])) else None,
                output_tokens=usage.get(fields[1]) if backend != "inferencesh" and numeric(usage.get(fields[1])) else None,
                cost=usage.get("cost") if backend != "inferencesh" and numeric(usage.get("cost")) else None)


def parse_response(payload, backend="typesafe", *, expected_model=None):
    try:
        extras = {}
        if backend == "typesafe":
            p = payload["answers"]["include"]["noul"]
        elif backend == "inferencesh":
            if "rejected" in payload:
                raise Rejected(payload["rejected"])
            output = payload.get("output")
            reported = output.get("model") if isinstance(output, dict) else None
            if expected_model is not None and reported != expected_model:
                raise UnexpectedModel(f"UnexpectedModel: {reported}")
            p = payload["output"]["nouls"]["include"]["noul"]
        elif backend == "openrouter":
            choice = payload["choices"][0]
            first = next(t for t in choice["logprobs"]["content"] if re.search("[a-zA-Z]", t["token"]))
            if side(first["token"]) is None:
                raise Unreadable()
            candidates = first["top_logprobs"][:10]
            mass = {"include": 0.0, "exclude": 0.0}
            for candidate in candidates:
                logp = candidate["logprob"]
                if not numeric(logp):
                    raise Unreadable()
                which = side(candidate["token"])
                if which:
                    mass[which] += math.exp(logp)
            total = sum(mass.values())
            if total < 0.5:
                raise Unreadable()
            p = mass["include"] / total
            message = choice.get("message")
            answer = message.get("content") if isinstance(message, dict) else None
            extras = dict(top_logprobs=[{"token": c["token"], "logprob": c["logprob"]}
                                       for c in candidates[:5]], answer=answer[:40] if isinstance(answer, str) else "")
        else:
            raise ValueError("unknown backend")
        if not numeric(p) or not 0 <= p <= 1:
            raise Unreadable()
        if isinstance(payload.get("id"), str):
            extras["response_id"] = payload["id"]
        return Output(float(p), **metadata(payload, backend), extras=extras)
    except (KeyError, TypeError, IndexError, StopIteration, OverflowError) as exc:
        raise Unreadable() from exc
