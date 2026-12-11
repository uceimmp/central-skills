from __future__ import annotations

import json
from urllib import error, request


class APIError(RuntimeError):
    pass


def chat_completion(base_url: str, api_key: str, model: str, messages: list[dict]) -> str:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps({"model": model, "messages": messages}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = request.Request(endpoint, data=payload, headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise APIError(f"API request failed ({exc.code}): {details}") from exc
    except error.URLError as exc:
        raise APIError(f"Could not reach API: {exc.reason}") from exc

    try:
        return body["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise APIError("API returned an unexpected response") from exc
