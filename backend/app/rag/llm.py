"""LLM chat client supporting local Ollama (default) and OpenAI-compatible APIs (e.g. Groq)."""

import asyncio
import httpx

from app.config import settings


class LLMError(RuntimeError):
    """Raised when LLM chat generation fails."""


async def _call_openai_compatible(
    system_prompt: str,
    user_prompt: str,
    temperature: float,
) -> str:
    if not settings.llm_api_key.strip():
        raise LLMError("LLM_API_KEY is required when LLM_PROVIDER=openai_compatible.")

    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key.strip()}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.llm_model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    last_exc: Exception | None = None
    async with httpx.AsyncClient(timeout=120.0) as client:
        for attempt in range(4):
            try:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code == 429 and attempt < 3:
                    await asyncio.sleep(2.0 * (attempt + 1))
                    continue
                resp.raise_for_status()
                data = resp.json()
                choices = data.get("choices") or []
                content = ((choices[0].get("message") or {}).get("content", "") if choices else "").strip()
                if not content:
                    raise LLMError("Cloud LLM provider returned an empty response.")
                return content
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < 3:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
    raise LLMError(f"Cloud LLM request failed at {url}: {last_exc}") from last_exc


async def generate_chat_completion(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    num_ctx: int = 4096,
) -> str:
    """Call configured LLM provider (local Ollama by default or OpenAI-compatible cloud API)."""
    if settings.llm_provider.strip().lower() == "openai_compatible":
        return await _call_openai_compatible(system_prompt, user_prompt, temperature)

    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": settings.ollama_chat_model,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_ctx": num_ctx,
        },
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            content = (data.get("message") or {}).get("content", "").strip()
            if not content:
                raise LLMError("Ollama returned an empty response.")
            return content
    except httpx.HTTPError as exc:
        raise LLMError(
            f"Could not reach Ollama at {settings.ollama_base_url} for chat ({exc}). "
            f"Ensure Ollama is running and '{settings.ollama_chat_model}' is pulled."
        ) from exc
