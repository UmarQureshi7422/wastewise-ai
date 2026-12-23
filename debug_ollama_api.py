
import json
import urllib.request

url = "http://localhost:11434/api/chat"

payload = {
    "model": "qwen3:4b",
    "messages": [
        {
            "role": "user",
            "content": "Reply with exactly one word: READY"
        }
    ],
    "think": False,
    "stream": False,
    "options": {
        "num_predict": 40,
        "temperature": 0
    }
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

with urllib.request.urlopen(request, timeout=180) as response:
    result = json.loads(response.read().decode("utf-8"))

message = result["message"]

print("CONTENT:", repr(message.get("content")))
print("THINKING:", repr(message.get("thinking")))
print("DONE:", result.get("done"))
