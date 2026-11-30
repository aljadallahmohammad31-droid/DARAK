"""مزوّدو الذكاء الاصطناعي.

المفاتيح تُقرأ من .env على الخادم فقط ولا تصل إلى المتصفح.
يدعم Claude Messages API ومزوّد OpenAI-compatible والاختبارات.
"""
from __future__ import annotations
import httpx


class ClaudeProvider:
    """Anthropic Claude Messages API."""
    name = "claude"

    def __init__(self, api_key: str, model: str, timeout: float = 30):
        if not api_key:
            raise ValueError("CLAUDE_API_KEY is required")
        self.url = "https://api.anthropic.com/v1/messages"
        self.key, self.model, self.timeout = api_key, model, timeout

    def complete(self, messages: list) -> str:
        system_parts = [m.get("content", "") for m in messages if m.get("role") == "system"]
        conversation = [m for m in messages if m.get("role") != "system"]
        payload = {
            "model": self.model,
            "max_tokens": 1200,
            "temperature": 0.1,
            "system": "\n\n".join(str(x) for x in system_parts),
            "messages": conversation,
        }
        r = httpx.post(
            self.url,
            timeout=self.timeout,
            headers={
                "x-api-key": self.key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=payload,
        )
        r.raise_for_status()
        data = r.json()
        return "".join(
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        )


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 20):
        if not base_url.startswith("https://"):
            raise ValueError("AI_BASE_URL must use HTTPS")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.key, self.model, self.timeout = api_key, model, timeout

    def complete(self, messages: list) -> str:
        r = httpx.post(
            self.url, timeout=self.timeout,
            headers={"Authorization": f"Bearer {self.key}"},
            json={"model": self.model, "messages": messages, "temperature": 0.1,
                  "response_format": {"type": "json_object"}, "max_tokens": 900},
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


class MockProvider:
    name = "mock"

    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def complete(self, messages: list):
        self.calls.append(messages)
        return self.reply(messages) if callable(self.reply) else self.reply

class GeminiProvider:
    """Google Gemini API Provider."""

    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 40):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required")

        self.url = (
            f"https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:generateContent"
        )
        self.key = api_key
        self.model = model
        self.timeout = timeout

    def complete(self, messages: list) -> str:
        import httpx

        system_parts = [
            m.get("content", "")
            for m in messages
            if m.get("role") == "system"
        ]

        contents = []

        for m in messages:
            role = m.get("role")

            if role == "system":
                continue

            if role not in ("user", "assistant", "model"):
                continue

            contents.append({
                "role": "model" if role == "assistant" else "user",
                "parts": [{"text": str(m.get("content", ""))}]
            })

        payload = {
            "systemInstruction": {
                "parts": [{"text": "\n\n".join(system_parts)}]
            },
            "contents": contents,
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 1200,
                "responseMimeType": "application/json"
            }
        }

        response = httpx.post(
            self.url,
            headers={
                "x-goog-api-key": self.key,
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=self.timeout
        )

        response.raise_for_status()

        data = response.json()

        candidates = data.get("candidates", [])

        if not candidates:
            raise RuntimeError(
                f"Gemini returned no candidates: {data}"
            )

        parts = candidates[0].get("content", {}).get("parts", [])

        answer = "".join(
            p.get("text", "")
            for p in parts
        )

        if not answer:
            raise RuntimeError("Gemini returned an empty response")

        return answer



def make_provider(s):
    if s.ai_provider == "gemini":
        if s.gemini_api_key and s.gemini_model:
            return GeminiProvider(
                s.gemini_api_key,
                s.gemini_model,
                s.ai_timeout
            )

    if s.ai_provider == "claude":
        if s.claude_api_key and s.claude_model:
            return ClaudeProvider(
                s.claude_api_key,
                s.claude_model,
                s.ai_timeout
            )

    if s.ai_provider == "openai_compatible":
        if s.ai_base_url and s.ai_api_key and s.ai_model:
            return OpenAICompatibleProvider(
                s.ai_base_url,
                s.ai_api_key,
                s.ai_model,
                s.ai_timeout
            )

    return None


# def make_provider(s):
#     if s.ai_provider == "claude" and s.claude_api_key and s.claude_model:
#         return ClaudeProvider(s.claude_api_key, s.claude_model, s.ai_timeout)
#     if s.ai_provider == "openai_compatible" and s.ai_base_url and s.ai_api_key and s.ai_model:
#         return OpenAICompatibleProvider(s.ai_base_url, s.ai_api_key, s.ai_model, s.ai_timeout)
#     return None
