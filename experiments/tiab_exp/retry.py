"""Outcome classification with independent error and unreadable retry budgets."""

from dataclasses import dataclass, field

import requests

from .backends import ENDPOINTS, Rejected, UnexpectedModel, Unreadable, numeric


@dataclass(frozen=True)
class Policy:
    max_error_retries: int = 3
    max_unreadable_retries: int = 1

    def __post_init__(self):
        if self.max_error_retries < 0 or self.max_unreadable_retries != 1:
            raise ValueError("invalid retry policy")


@dataclass
class ResponsePayload:
    payload: dict
    billable: bool


@dataclass
class Outcome:
    status: str
    output: object = None
    attempts: int = 0
    error_retries: int = 0
    unreadable_retries: int = 0
    error: str | None = None
    fatal: bool = False
    responses: list = field(default_factory=list)


def sanitize(text, key):
    return text.replace(key, "[REDACTED]") if key else text


def execute(send, parser, policy, *, method, url, sleep, rng, key="", has_title=True,
            stopped=lambda: False):
    if method != "POST" or url not in ENDPOINTS.values():
        raise ValueError("request is outside the retry allowlist")
    if stopped():
        return None
    result = Outcome("not_sent")
    if not has_title:
        result.error = "NoTitle"
        return result
    while True:
        result.attempts += 1
        delay = None
        kind = "error"
        try:
            response = send()
        except (requests.exceptions.RequestException, TimeoutError, ConnectionError) as exc:
            # Every transport failure, including a body cut off mid-transfer, is a communication error.
            result.error = type(exc).__name__
        else:
            status = response.status_code
            try:
                payload = response.json()
            except ValueError:
                payload = None
            body_error = payload.get("error") if isinstance(payload, dict) else None
            result.responses.append(ResponsePayload(
                payload if isinstance(payload, dict) else {},
                status == 200 and isinstance(payload, dict) and not body_error))
            error_text = str(body_error) if body_error else getattr(response, "text", "")
            result.error = f"HTTP {status}"
            if body_error:
                result.error += ": " + sanitize(str(body_error), key)[:200]
            fatal = status in (401, 402, 403) or (status == 400 and any(
                phrase.lower() in error_text.lower() for phrase in (
                    "Unknown model", "cannot be disabled", "Reasoning is mandatory")))
            if fatal:
                result.status, result.fatal = "failed", True
                return result
            if status == 200:
                if isinstance(payload, dict) and not body_error:
                    try:
                        output = parser(payload)
                        if not numeric(output.p) or not 0 <= output.p <= 1:
                            raise Unreadable()
                    except Rejected as exc:
                        result.status, result.error = "no_output", sanitize(str(exc), key)
                        return result
                    except UnexpectedModel as exc:
                        result.status, result.fatal, result.error = "failed", True, sanitize(str(exc), key)
                        return result
                    except Unreadable:
                        kind, result.error = "unreadable", "Unreadable"
                    else:
                        result.status, result.output, result.error = "ok", output, None
                        return result
            elif status not in (400, 408, 409, 425, 429) and not 500 <= status <= 599:
                result.status = "failed"
                return result
            else:
                try:
                    value = float(response.headers.get("Retry-After", ""))
                    if numeric(value) and value >= 0:
                        delay = min(120, value)
                except (TypeError, ValueError):
                    pass
        if kind == "unreadable":
            result.status = "no_output"
            if result.unreadable_retries >= policy.max_unreadable_retries:
                return result
            result.unreadable_retries += 1
        else:
            result.status = "failed"
            if result.error_retries >= policy.max_error_retries:
                return result
            if delay is None:
                delay = min(60, 2 * 2 ** min(result.error_retries, 30) * (1 + rng.random()))
            result.error_retries += 1
            sleep(delay)
