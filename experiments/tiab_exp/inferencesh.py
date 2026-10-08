"""Adapt asynchronous inference.sh tasks to one response per attempt."""

import json
import time

import requests


class Response:
    def __init__(self, status, payload):
        self.status_code, self.payload = status, payload
        self.headers = {}
        self.text = json.dumps(payload)

    def json(self):
        return self.payload


def task_data(response):
    try:
        payload = response.json()
    except ValueError:
        return None
    return payload.get("data") if isinstance(payload, dict) else None


class Session:
    def __init__(self, session, sleep=time.sleep, monotonic=time.monotonic):
        self.session, self.sleep, self.monotonic = session, sleep, monotonic

    def close(self):
        self.session.close()

    def post(self, url, **kwargs):
        deadline = self.monotonic() + 300
        response = self.session.post(url, **kwargs)
        if response.status_code != 200:
            return response
        data = task_data(response)
        if not isinstance(data, dict) or not isinstance(data.get("id"), str):
            return Response(502, {"error": "MalformedTaskResponse"})
        task_id = data["id"]
        terminal = False
        try:
            while True:
                remaining = deadline - self.monotonic()
                if remaining <= 0:
                    # Retrying pure inference is allowed despite unknown completion and possible extra cost.
                    raise requests.exceptions.Timeout()
                self.sleep(min(.5, remaining))
                if self.monotonic() >= deadline:
                    raise requests.exceptions.Timeout()
                response = self.session.get("https://api.inference.sh/tasks/" + task_id,
                                            headers=kwargs["headers"], timeout=(15, 120), allow_redirects=False)
                if response.status_code != 200:
                    return response
                data = task_data(response)
                if not isinstance(data, dict):
                    return Response(502, {"error": "MalformedTaskResponse"})
                status = data.get("status")
                terminal = status in (10, 11, 12)
                if status == 10:
                    output = data.get("output")
                    output = output if isinstance(output, dict) else {}
                    return Response(200, {"id": task_id, "provider": "inference.sh",
                                          "model": output.get("model"), "output": output,
                                          "usage": {"input_tokens": output.get("input_tokens")}})
                if status == 11 and isinstance(data.get("error"), str) and "max_length_exceeded" in data["error"]:
                    return Response(200, {"id": task_id, "provider": "inference.sh", "rejected": "max_length_exceeded"})
                if status in (11, 12):
                    return Response(502, {"error": "TaskFailed: " + str(data.get("error") or status)})
        finally:
            if not terminal:
                try:
                    self.session.post("https://api.inference.sh/tasks/" + task_id + "/cancel",
                                      headers=kwargs["headers"], timeout=(15, 30), allow_redirects=False)
                except (requests.exceptions.RequestException, TimeoutError, ConnectionError):
                    pass
