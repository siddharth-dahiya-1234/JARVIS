import asyncio

import httpx

from .rate_limit import RateLimitExceeded, SlidingWindowRateLimiter
from .security import CredentialVault


class ModelUnavailable(RuntimeError):
    pass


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
        self._local_model_slots = asyncio.Semaphore(1)\n        self._request_limiter = SlidingWindowRateLimiter(requests_per_minute)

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
