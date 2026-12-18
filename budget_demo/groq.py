"""Small HTTPS transport. No provider dependency, redirects or raw error logging."""
import http.client
import json
import math
import os
from pathlib import Path
import re
import time

DEFAULT_MODEL = "openai/gpt-oss-20b"


class Hold(Exception):
    """Only constant, public error codes may cross the agent boundary."""


def config():
    settings = {}
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip().startswith("GROQ_"):
                settings[name.strip()] = value.strip().strip("'").strip('"')

    def get(name):
        return os.environ.get(name, settings.get(name, "")).strip()

    key, model = get("GROQ_API_KEY"), get("GROQ_MODEL") or DEFAULT_MODEL
    if not key:
        raise Hold("credentials_missing")
    if not re.fullmatch(r"[A-Za-z0-9./_-]{1,100}", model) or key in model or "gsk_" in model:
        raise Hold("invalid_configuration")
    prices = [get("GROQ_INPUT_PRICE"), get("GROQ_OUTPUT_PRICE")]
    rates = (0.17, 0.36) if model == DEFAULT_MODEL else None
    if any(prices):
        try:
            rates = (float(prices[0]), float(prices[1]))
            if any(not math.isfinite(v) or v < 0 for v in rates):
                raise ValueError
        except ValueError:
            raise Hold("invalid_configuration") from None
    return key, model, rates


def transport(key, payload):
    conn = http.client.HTTPSConnection("api.groq.com", timeout=12)
    try:
        conn.request("POST", "/openai/v1/chat/completions", json.dumps(payload),
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, response.read(262144), response.getheader("Retry-After")
    finally:
        conn.close()


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Hold("duplicate_key")
    return obj


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


class Groq:
    """One instance per brief. Maximum four HTTP attempts, including retries."""
    def __init__(self, *, max_attempts=4, required_model=None):
        self._key, model, self._rates = config()
        if required_model is not None and model != required_model:
            raise Hold("model_mismatch")
        self._limit = min(4, max_attempts)
        self.usage = dict(model=model, successful_calls=0, calls=0, http_statuses=[],
                          input_tokens=0, output_tokens=0,
                          metered_calls=0, estimated_usd=None)

    def chat(self, messages, **options):
        u = self.usage
        body = dict(messages=messages, model=u["model"], temperature=0,
                    max_completion_tokens=1024, **options)
        if self._key in json.dumps(body):
            raise Hold("sensitive_input")
        for attempt in range(2):
            if u["calls"] >= self._limit:
                raise Hold("request_limit")
            u["calls"] += 1
            u["estimated_usd"] = None
            try:
                status, raw, wait = transport(self._key, body)
                u["http_statuses"].append(status)
            except (OSError, http.client.HTTPException):
                u["http_statuses"].append(None)
                status, wait = 503, None
            if status == 200:
                u["successful_calls"] += 1
                data = decode(raw)
                stats = data.get("usage") or {}
                counts = [stats.get(k) for k in ("prompt_tokens", "completion_tokens")]
                if all(type(x) is int and x >= 0 for x in counts):
                    u["input_tokens"] += counts[0]
                    u["output_tokens"] += counts[1]
                    u["metered_calls"] += 1
                    if self._rates and u["metered_calls"] == u["calls"]:
                        u["estimated_usd"] = (u["input_tokens"] * self._rates[0] +
                                              u["output_tokens"] * self._rates[1]) / 1e6
                if data.get("model", u["model"]) != u["model"]:
                    raise Hold("model_mismatch")
                choice = data["choices"][0]
                if choice.get("finish_reason") in ("length", "content_filter"):
                    raise ValueError("incomplete")
                return choice["message"]
            if status == 400:
                try:
                    code = json.loads(raw)["error"]["code"]
                except (ValueError, TypeError, KeyError, RecursionError):
                    code = None
                if code == "tool_use_failed":
                    raise Hold("tool_use_failed")
            if status != 429 and not 500 <= status <= 599:
                raise Hold("provider_rejected")
            if attempt == 0:
                try:
                    delay = float(wait or 1)
                except (TypeError, ValueError):
                    raise Hold("retry_deferred") from None
                if not 0 <= delay <= 3:
                    raise Hold("retry_deferred")
                time.sleep(delay)
        raise Hold("provider_unavailable")
