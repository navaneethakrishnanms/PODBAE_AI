"""Google Gemini provider (Google AI Studio key), same contract as OllamaProvider.chat(): the caller (client.run) has
already passed the prompt through the outbound privacy filter; this class only accepts an OutboundPayload.

- POST v1beta/models/{model}:generateContent with the key in the `x-goog-api-key` header (never in the URL / logs).
- Structured output: responseMimeType=application/json + responseJsonSchema (the pydantic JSON schema). When the client
  falls back to format="json", only responseMimeType is sent (strict pydantic validation still applies).
- temperature 0; thinking kept low (Gemini 2.x: thinkingBudget; newer models: thinkingLevel). Thought parts are dropped:
  never stored, logged or displayed.
- 429 / 5xx / timeouts: exponential backoff, then RateLimited / ProviderUnavailable (jobs pause, nothing fails).
  A DAILY quota error raises QuotaExhausted immediately (waiting minutes would not help; resume after the reset).
"""
from __future__ import annotations

import time

import httpx

from ..intel.config import get_settings
from .ollama import LIMITER, ChatResult, ProviderError, ProviderUnavailable, RateLimited
from .outbound import OutboundPayload

API = "https://generativelanguage.googleapis.com/v1beta"


class QuotaExhausted(RateLimited):
    """The provider's per-day quota is used up: stop and resume after it resets (cached work is kept)."""


class GeminiProvider:
    name = "gemini"
    price_in_per_1k = 0.0
    price_out_per_1k = 0.0
    ledger_name = "gemini-cloud"

    def __init__(self, api_key: str | None = None, model: str | None = None, transport: httpx.BaseTransport | None = None,
                 sleep=time.sleep):
        cfg = get_settings()
        self._key = api_key or cfg.gemini_api_key
        if not self._key:
            raise ProviderError("GEMINI_API_KEY is not set")
        self.model_version = model or cfg.gemini_model
        self._client = httpx.Client(transport=transport, timeout=httpx.Timeout(cfg.llm_timeout, connect=10))
        self._sleep = sleep
        self.rate_limit_pauses = 0

    def _thinking(self) -> dict:
        t = (get_settings().llm_think or "").lower()
        if not t:
            return {}
        if self.model_version.startswith("gemini-2"):
            return {"thinkingConfig": {"thinkingBudget": 0 if t in ("off", "none", "low") else 2048}}
        return {"thinkingConfig": {"thinkingLevel": "low" if t in ("off", "none", "low") else t}}

    def _post(self, body: dict) -> httpx.Response:
        return self._client.post(f"{API}/models/{self.model_version}:generateContent", json=body,
                                 headers={"x-goog-api-key": self._key, "Content-Type": "application/json"})

    def check(self) -> dict:
        out = {"provider": "gemini", "model": self.model_version, "answers": False, "error": None}
        try:
            r = self._post({"contents": [{"role": "user", "parts": [{"text": 'Reply with {"ok": true}'}]}],
                            "generationConfig": {"temperature": 0, "responseMimeType": "application/json", **self._thinking()}})
            out["answers"] = r.status_code == 200 and bool(_text(r.json()))
            if not out["answers"]:
                out["error"] = _err(r)
        except Exception as exc:  # noqa: BLE001 - a status check never raises
            out["error"] = f"{type(exc).__name__}"
        return out

    def chat(self, system: str, payload_text: str, payload: OutboundPayload, schema: dict | str) -> ChatResult:
        if not isinstance(payload, OutboundPayload):
            raise ProviderError("refused: prompt material did not pass the outbound privacy filter")
        cfg = get_settings()
        gen = {"temperature": 0, "responseMimeType": "application/json", **self._thinking()}
        if isinstance(schema, dict):
            gen["responseJsonSchema"] = schema
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": payload_text}]}], "generationConfig": gen}
        retries = 0
        while True:
            LIMITER.wait(cfg.llm_rate_per_min, self._sleep)
            t0 = time.perf_counter()
            try:
                r = self._post(body)
                status = r.status_code
            except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
                r, status, err = None, -1, type(exc).__name__
            if status == 200:
                d = r.json()
                txt = _text(d)
                if not txt:            # blocked / empty candidate: treat as an invalid answer, not an outage
                    reason = ((d.get("candidates") or [{}])[0].get("finishReason") or (d.get("promptFeedback") or {}).get("blockReason"))
                    raise ProviderError(f"empty answer (finishReason={reason})")
                u = d.get("usageMetadata") or {}
                return ChatResult(text=txt, tokens_in=int(u.get("promptTokenCount") or 0),
                                  tokens_out=int(u.get("candidatesTokenCount") or 0) + int(u.get("thoughtsTokenCount") or 0),
                                  latency_ms=int((time.perf_counter() - t0) * 1000), retries=retries)
            if status == 429 and _per_day(r):
                self.rate_limit_pauses += 1
                raise QuotaExhausted("daily quota exhausted for " + self.model_version)
            if status == 429 or status >= 500 or status == -1:
                if retries >= cfg.llm_http_retries:
                    if status == 429:
                        self.rate_limit_pauses += 1
                        raise RateLimited("rate limited (429) after retries")
                    raise ProviderUnavailable(f"provider unavailable ({err if status == -1 else f'HTTP {status}'}) after retries")
                self._sleep(min(cfg.llm_backoff_max, max(_retry_after(r), cfg.llm_backoff_base * (2 ** retries))))
                retries += 1
                continue
            raise ProviderError(f"HTTP {status}: {_err(r)}")


def _text(d: dict) -> str:
    parts = ((d.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))    # thought parts are discarded


def _err(r: httpx.Response | None) -> str:
    if r is None:
        return "no response"
    try:
        return str(((r.json() or {}).get("error") or {}).get("message") or r.text)[:200]
    except ValueError:
        return r.text[:200]


def _per_day(r: httpx.Response | None) -> bool:
    return r is not None and any(x in r.text for x in ("PerDay", "per day", "perDay"))


def _retry_after(r: httpx.Response | None) -> float:
    if r is None:
        return 0.0
    h = r.headers.get("retry-after", "")
    if h.replace(".", "", 1).isdigit():
        return float(h)
    try:      # google.rpc.RetryInfo: {"retryDelay": "17s"}
        for det in (r.json().get("error") or {}).get("details") or []:
            rd = det.get("retryDelay")
            if rd and rd.endswith("s"):
                return float(rd[:-1])
    except Exception:  # noqa: BLE001
        pass
    return 0.0
