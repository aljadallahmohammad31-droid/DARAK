import httpx
from app.ai.providers import ClaudeProvider


def test_claude_provider_sends_anthropic_messages_request(monkeypatch):
    seen = {}
    def handler(request):
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        seen["json"] = __import__("json").loads(request.content)
        return httpx.Response(200, json={"content": [{"type": "text", "text": "{\\"answer\\":\\"ok\\"}"}]})
    monkeypatch.setattr(httpx, "post", lambda url, **kwargs: httpx.Client(transport=httpx.MockTransport(handler)).post(url, **kwargs))
    p = ClaudeProvider("test-key", "claude-sonnet-4-5")
    out = p.complete([{"role": "system", "content": "rules"}, {"role": "user", "content": "question"}])
    assert '"answer"' in out
    assert seen["url"].endswith("/v1/messages")
    assert seen["headers"]["x-api-key"] == "test-key"
    assert seen["json"]["system"] == "rules"
    assert seen["json"]["messages"][0]["role"] == "user"
