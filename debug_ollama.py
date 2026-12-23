
import ollama

response = ollama.chat(
    model="qwen3:4b",
    messages=[
        {
            "role": "user",
            "content": "List exactly 3 reusable parts of an electric fan. Be concise. /no_think"
        }
    ],
    think=False,
    options={
        "num_predict": 512,
        "temperature": 0.2
    }
)

message = response.message

print("\n--- MESSAGE FIELDS ---")
print(message.model_dump().keys())

print("\n--- CONTENT ---")
print(repr(message.content))

print("\n--- THINKING ---")
print(repr(message.thinking))
