
from agent.llm_engine import generate_ai_response

prompt = """
A discarded electric fan has a motor, capacitor,
speed controller and plastic blades.

Suggest a suitable recovery pathway.
Keep the answer under 100 words.
Mention what requires technician inspection.
"""

result = generate_ai_response(prompt)

print("\n--- WASTEWISE AI ASSESSMENT ---\n")
print(result)
