
import os
import httpx
from dotenv import load_dotenv

# تحميل إعدادات المشروع
load_dotenv()

API_KEY = os.getenv("CLAUDE_API_KEY")
MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5")

if not API_KEY:
    print("❌ CLAUDE_API_KEY غير موجود في ملف .env")
    raise SystemExit(1)

print("Connecting to Anthropic Claude API...")
print(f"Model: {MODEL}")

url = "https://api.anthropic.com/v1/messages"

headers = {
    "x-api-key": API_KEY,
    "anthropic-version": "2023-06-01",
    "content-type": "application/json"
}

payload = {
    "model": MODEL,
    "max_tokens": 300,
    "messages": [
        {
            "role": "user",
            "content": (
                "Reply in Arabic. Introduce yourself as Claude, "
                "confirm that this response came through the Anthropic API, "
                "and explain briefly what you can do for a government "
                "performance analytics platform."
            )
        }
    ]
}

try:
    response = httpx.post(
        url,
        headers=headers,
        json=payload,
        timeout=45
    )

    response.raise_for_status()
    result = response.json()

    print("\n" + "=" * 50)
    print("✅ CLAUDE API CONNECTION SUCCESSFUL")
    print("=" * 50)

    print("Model returned:", result.get("model"))
    print("Response ID:", result.get("id"))
    print("Usage:", result.get("usage"))

    print("\nClaude response:")
    for block in result.get("content", []):
        if block.get("type") == "text":
            print(block.get("text"))

    print("\n✅ CONFIRMED: Real response received from Anthropic API")

except httpx.HTTPStatusError as e:
    print("\n❌ API ERROR")
    print("Status:", e.response.status_code)
    print("Details:", e.response.text[:1500])

except httpx.RequestError as e:
    print("\n❌ CONNECTION ERROR")
    print(str(e))
