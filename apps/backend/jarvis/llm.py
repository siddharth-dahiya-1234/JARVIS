import asyncio
import json
from dataclasses import dataclass
from time import monotonic

import httpx

from .rate_limit import RateLimitExceeded, SlidingWindowRateLimiter
from .security import CredentialVault


class ModelUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class ModelCapabilities:
    provider_id: str
    default_model: str
    supports_streaming: bool
    supports_tools: bool
    supports_vision: bool
    context_tokens: int
    local: bool = False


MODEL_CAPABILITIES = {
    "openai": ModelCapabilities("openai", "gpt-4.1", True, False, False, 1000000),
    "anthropic": ModelCapabilities("anthropic", "claude-3-7-sonnet-latest", True, False, False, 200000),
    "google": ModelCapabilities("google", "gemini-2.5-flash", True, False, False, 1000000),
    "ollama": ModelCapabilities("ollama", "qwen2.5:7b", True, False, False, 32768, local=True),
}


class ModelRouter:
    """Provider-neutral text generation adapter for cloud and local models."""

    def __init__(
        self,
        vault: CredentialVault,
        max_concurrency: int = 4,
        requests_per_minute: int = 60,
    ):
        if max_concurrency < 1:
            raise ValueError("Provider concurrency must be positive.")
        self.vault = vault
        self._provider_slots = asyncio.Semaphore(max_concurrency)
        self._local_model_slots = asyncio.Semaphore(1)
        self._request_limiter = SlidingWindowRateLimiter(requests_per_minute)
        self._provider_failures: dict[str, int] = {}
        self._provider_cooldown_until: dict[str, float] = {}

    @property
    def context_limits(self) -> dict[str, int]:
        """Context windows shared with the central conversation assembler."""
        return {name: capability.context_tokens for name, capability in MODEL_CAPABILITIES.items()}

    def capability_registry(self) -> list[dict]:
        return [
            {**capability.__dict__, "health": self.provider_health(provider)}
            for provider, capability in MODEL_CAPABILITIES.items()
        ]

    def provider_health(self, provider: str) -> str:
        if provider not in MODEL_CAPABILITIES:
            return "UNSUPPORTED"
        if self._provider_cooldown_until.get(provider, 0) > monotonic():
            return "DEGRADED"
        if provider == "ollama":
            return "UNKNOWN"
        getter = getattr(self.vault, "get_secret", None)
        if not callable(getter) or not getter(provider):
            return "NOT_CONFIGURED"
        return "READY"

    async def complete_resilient(
        self,
        provider: str,
        messages: list[dict[str, str]],
        model: str | None = None,
        fallback_providers: list[str] | None = None,
        max_retries: int = 1,
    ) -> dict:
        """Retry safe generation with bounded backoff, then use healthy configured fallbacks."""
        candidates = list(dict.fromkeys([provider.lower(), *(fallback_providers or ["ollama", "google", "anthropic", "openai"])]))
        failures: list[str] = []
        for candidate in candidates:
            if candidate not in MODEL_CAPABILITIES:
                continue
            health = self.provider_health(candidate)
            if candidate == "ollama" and health == "UNKNOWN":
                try:
                    async with httpx.AsyncClient(timeout=1.0) as client:
                        response = await client.get("http://127.0.0.1:11434/api/tags")
                        response.raise_for_status()
                    health = "READY"
                except httpx.HTTPError:
                    health = "UNAVAILABLE"
            if health in {"NOT_CONFIGURED", "DEGRADED", "UNSUPPORTED", "UNAVAILABLE"}:
                failures.append(f"{candidate}:{health}")
                continue
            for attempt in range(max_retries + 1):
                try:
                    result = await self.complete(candidate, messages, model if candidate == provider else None)
                    self._provider_failures[candidate] = 0
                    self._provider_cooldown_until.pop(candidate, None)
                    return {**result, "fallback_used": candidate != provider, "requested_provider": provider}
                except ModelUnavailable:
                    # Missing credentials, unsupported models and rate limits are not blindly retried.
                    failures.append(f"{candidate}:unavailable")
                    self._mark_provider_failure(candidate, transient=False)
                    break
                except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                    failures.append(f"{candidate}:{type(exc).__name__}")
                    if attempt < max_retries:
                        await asyncio.sleep(min(0.25 * (2 ** attempt), 1.0))
                    else:
                        self._mark_provider_failure(candidate, transient=True)
                except Exception as exc:
                    failures.append(f"{candidate}:{type(exc).__name__}")
                    self._mark_provider_failure(candidate, transient=True)
                    break
        raise ModelUnavailable("No healthy configured model provider completed the request. " + ", ".join(failures[-4:]))

    def _mark_provider_failure(self, provider: str, transient: bool) -> None:
        failures = self._provider_failures.get(provider, 0) + 1
        self._provider_failures[provider] = failures
        if transient and failures >= 2:
            self._provider_cooldown_until[provider] = monotonic() + min(30 * failures, 300)

    async def stream_resilient(
        self,
        provider: str,
        messages: list[dict[str, str]],
        model: str | None = None,
        fallback_providers: list[str] | None = None,
    ):
        """Stream provider deltas; fallback is allowed only before any text is emitted."""
        candidates = list(dict.fromkeys([provider.lower(), *(fallback_providers or ["ollama", "google", "anthropic", "openai"])]))
        failures: list[str] = []
        for candidate in candidates:
            if candidate not in MODEL_CAPABILITIES:
                continue
            health = self.provider_health(candidate)
            if candidate == "ollama" and health == "UNKNOWN":
                try:
                    async with httpx.AsyncClient(timeout=1.0) as client:
                        response = await client.get("http://127.0.0.1:11434/api/tags")
                        response.raise_for_status()
                    health = "READY"
                except httpx.HTTPError:
                    health = "UNAVAILABLE"
            if health in {"NOT_CONFIGURED", "DEGRADED", "UNSUPPORTED", "UNAVAILABLE"}:
                failures.append(f"{candidate}:{health}")
                continue
            for attempt in range(2):
                emitted = False
                try:
                    await self._request_limiter.acquire(candidate)
                    async with self._provider_slots:
                        if candidate == "ollama":
                            async with self._local_model_slots:
                                async for delta in self._stream_provider(candidate, messages, model if candidate == provider else None):
                                    if not isinstance(delta, str) or not delta:
                                        continue
                                    emitted = True
                                    yield {"provider": candidate, "model": (model if candidate == provider and model else MODEL_CAPABILITIES[candidate].default_model), "delta": delta, "fallback_used": candidate != provider}
                        else:
                            async for delta in self._stream_provider(candidate, messages, model if candidate == provider else None):
                                if not isinstance(delta, str) or not delta:
                                    continue
                                emitted = True
                                yield {"provider": candidate, "model": (model if candidate == provider and model else MODEL_CAPABILITIES[candidate].default_model), "delta": delta, "fallback_used": candidate != provider}
                    return
                except RateLimitExceeded:
                    failures.append(f"{candidate}:RateLimitExceeded")
                    break
                except (httpx.HTTPError, ModelUnavailable, ValueError) as exc:
                    failures.append(f"{candidate}:{type(exc).__name__}")
                    if emitted:
                        raise ModelUnavailable("Provider stream was interrupted after partial output; the response is incomplete.") from exc
                    if attempt == 0:
                        await asyncio.sleep(0.25)
                    else:
                        self._mark_provider_failure(candidate, transient=True)
        raise ModelUnavailable("No healthy configured provider could start a response stream. " + ", ".join(failures[-4:]))

    async def _stream_provider(self, provider: str, messages: list[dict[str, str]], model: str | None):
        selected_model = model or MODEL_CAPABILITIES[provider].default_model
        if provider == "openai":
            key = self.vault.get_secret("openai")
            if not key:
                raise ModelUnavailable("OpenAI is not configured.")
            async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, read=90.0)) as client:
                async with client.stream(
                    "POST", "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"model": selected_model, "messages": messages, "stream": True},
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            break
                        data = json.loads(payload)
                        choices = data.get("choices", [])
                        if choices:
                            text = choices[0].get("delta", {}).get("content")
                            if isinstance(text, str) and text:
                                yield text
            return

        if provider == "anthropic":
            key = self.vault.get_secret("anthropic")
            if not key:
                raise ModelUnavailable("Anthropic is not configured.")
            system = "\\n".join(item["content"] for item in messages if item["role"] == "system")
            conversation = [item for item in messages if item["role"] != "system"]
            async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, read=90.0)) as client:
                async with client.stream(
                    "POST", "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                    json={"model": selected_model, "max_tokens": 4096, "system": system, "messages": conversation, "stream": True},
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = __import__("json").loads(line[5:].strip())
                        if data.get("type") == "content_block_delta":
                            delta = data.get("delta", {}).get("text")
                            if isinstance(delta, str) and delta:
                                yield delta
            return

        if provider == "google":
            key = self.vault.get_secret("google")
            if not key:
                raise ModelUnavailable("Google Gemini is not configured.")
            system = "\\n".join(item["content"] for item in messages if item["role"] == "system")
            contents = [
                {"role": "model" if item["role"] == "assistant" else "user", "parts": [{"text": item["content"]}]}
                for item in messages if item["role"] != "system"
            ]
            body = {"contents": contents}
            if system:
                body["systemInstruction"] = {"parts": [{"text": system}]}
            async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, read=90.0)) as client:
                async with client.stream(
                    "POST",
                    f"https://generativelanguage.googleapis.com/v1beta/models/{selected_model}:streamGenerateContent?alt=sse",
                    headers={"x-goog-api-key": key},
                    json=body,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = __import__("json").loads(line[5:].strip())
                        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                        for part in parts:
                            delta = part.get("text")
                            if isinstance(delta, str) and delta:
                                yield delta
            return

        if provider == "ollama":
            async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, read=120.0)) as client:
                async with client.stream(
                    "POST", "http://127.0.0.1:11434/api/chat",
                    json={"model": selected_model, "messages": messages, "stream": True},
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        data = __import__("json").loads(line)
                        delta = data.get("message", {}).get("content")
                        if isinstance(delta, str) and delta:
                            yield delta
            return
        raise ModelUnavailable("Streaming is not supported by the selected provider.")

    async def complete(
        self,
        provider: str,
        messages: list[dict[str, str]],
        model: str | None = None,
    ) -> dict:
        """Apply global provider and local-inference concurrency budgets."""
        provider = provider.lower()
        try:
            await self._request_limiter.acquire(provider)
        except RateLimitExceeded as exc:
            raise ModelUnavailable(str(exc)) from exc
        async with self._provider_slots:
            if provider == "ollama":
                async with self._local_model_slots:
                    return await self._complete_unbounded(provider, messages, model)
            return await self._complete_unbounded(provider, messages, model)

    async def _complete_unbounded(
        self,
        provider: str,
        messages: list[dict[str, str]],
        model: str | None = None,
    ) -> dict:
        if provider == "openai":
            return await self._openai(messages, model or "gpt-4.1")
        if provider == "anthropic":
            return await self._anthropic(messages, model or "claude-3-7-sonnet-latest")
        if provider == "google":
            return await self._google(messages, model or "gemini-2.5-flash")
        if provider == "ollama":
            return await self._ollama(messages, model or "qwen2.5:7b")
        raise ModelUnavailable("Requested model provider is not supported.")

    async def _openai(self, messages: list[dict[str, str]], model: str) -> dict:
        key = self.vault.get_secret("openai")
        if not key:
            raise ModelUnavailable("OpenAI is not configured. Add its key in the OS credential vault.")
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": model, "messages": messages},
            )
            response.raise_for_status()
            data = response.json()
        return {
            "provider": "openai",
            "model": data.get("model", model),
            "text": data["choices"][0]["message"]["content"],
            "usage": data.get("usage", {}),
        }

    async def _anthropic(self, messages: list[dict[str, str]], model: str) -> dict:
        key = self.vault.get_secret("anthropic")
        if not key:
            raise ModelUnavailable("Anthropic is not configured.")
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        conversation = [m for m in messages if m["role"] != "system"]
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 2048,
                    "system": system,
                    "messages": conversation,
                },
            )
            response.raise_for_status()
            data = response.json()
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        return {"provider": "anthropic", "model": data.get("model", model), "text": text, "usage": data.get("usage", {})}

    async def _google(self, messages: list[dict[str, str]], model: str) -> dict:
        key = self.vault.get_secret("google")
        if not key:
            raise ModelUnavailable("Google Gemini is not configured.")
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages if m["role"] != "system"
        ]
        body: dict = {"contents": contents}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key},
                json=body,
            )
            response.raise_for_status()
            data = response.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts)
        return {"provider": "google", "model": model, "text": text, "usage": data.get("usageMetadata", {})}

    async def _ollama(self, messages: list[dict[str, str]], model: str) -> dict:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "http://127.0.0.1:11434/api/chat",
                json={"model": model, "messages": messages, "stream": False},
            )
            response.raise_for_status()
            data = response.json()
        return {
            "provider": "ollama",
            "model": data.get("model", model),
            "text": data.get("message", {}).get("content", ""),
            "usage": {
                "prompt_eval_count": data.get("prompt_eval_count"),
                "eval_count": data.get("eval_count"),
            },
        }
