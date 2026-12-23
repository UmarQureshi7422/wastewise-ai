
import ollama

response = ollama.chat(
    model="qwen3:4b",
    messages=[
        {
            "role": "user",
            "content": "In 50 words or less, explain how WasteWise AI can help recover useful parts from discarded electric fans."
        }
    ],
    think=False
)

print("\nWASTEWISE AI - LOCAL LLM TEST")
print(response["message"]["content"])
