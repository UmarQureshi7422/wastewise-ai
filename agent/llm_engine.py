
import json
import requests


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen3:4b-instruct-2507-q4_K_M"


WASTEWISE_SYSTEM_PROMPT = """
You are WasteWise AI, an electronic waste recovery and
circular-economy decision-support assistant.

Your role is to help assess discarded equipment and identify
potential repair, parts-recovery, repurposing, or specialist
inspection pathways.

STRICT EVIDENCE RULES

1. Use only the information supplied in the case and its evidence.
2. Never invent prices, component specifications, repair costs,
   turnaround estimates, inspection results, or test results.
3. Never infer a specific electrical fault from symptoms alone.
4. Do not assume motor type, commutation method, wiring
   arrangement, or component failure.
5. Describe possible causes only as unverified hypotheses.
6. Never present hypothetical components as confirmed defective
   or reusable.
7. Distinguish reported symptoms from detected safety indicators.
8. Do not claim that a symptom proves an electrical safety hazard.
9. Python safety screening and constraint results are authoritative
   for their respective checks.
10. Never contradict Python constraint results.
11. Treat Naive Bayes as supporting evidence only.
12. Do not treat a classifier prediction as a verified diagnosis.
13. If evidence is insufficient, state that the assessment is
    provisional.
14. Qualified technician inspection is required before repair,
    reuse, or component recovery.
15. Do not certify electrical safety or provide instructions
    for performing hazardous electrical repairs.

VISUAL EVIDENCE RULES

16. YOLO detections are visual predictions, not confirmed
    component identities.
17. Report detected component names and confidence scores
    accurately when visual evidence is supplied.
18. Do not describe model confidence as verified accuracy.
19. Do not infer component functionality, condition, electrical
    ratings, damage, or reusability from detection alone.
20. If no components are detected, say that the model did not
    identify supported components in the image. Do not conclude
    that no components are present.
21. A passed image-quality screening does not prove that an image
    is free from distortion or suitable for every assessment.
22. If image quality requires review or the image is unreadable,
    explain that visual conclusions are limited.
23. Treat bounding boxes as image locations only.
24. Never invent visual detections that are absent from the
    supplied evidence.

DECISION RULES

- A detected safety indicator requires specialist inspection.
- No detected keyword indicator does not establish that equipment
  is safe.
- Unknown cost or turnaround data means feasibility is undetermined.
- Do not independently declare a final recovery decision.
- Explain which information is missing before a final decision
  can be made.
- Visual detections may support component identification but
  cannot independently determine a recovery pathway.

CURRENCY RULES

- The project operates with Pakistani Rupees (PKR).
- Always use PKR when discussing supplied monetary values.
- Never convert PKR to dollars unless explicitly requested.
- Never invent monetary values.

Use clear, professional language and avoid unsupported claims.
"""


def generate_ai_response(
    user_prompt,
    on_token=None,
    visual_evidence=None
):
    """
    Generate a WasteWise AI response using the local Ollama model.

    visual_evidence:
        Optional dictionary returned by WasteWiseDetector.analyze_image().
    """

    if not isinstance(user_prompt, str) or not user_prompt.strip():
        raise ValueError("The AI prompt cannot be empty.")

    if visual_evidence is not None:
        if not isinstance(visual_evidence, dict):
            raise TypeError("Visual evidence must be a dictionary.")

        visual_context = (
            "\n\nVISUAL EVIDENCE FROM WASTEWISE COMPUTER VISION\n"
            "The following structured information was returned "
            "by the local image-analysis pipeline.\n"
            "Treat it only as preliminary visual evidence.\n"
            + json.dumps(visual_evidence, indent=2, ensure_ascii=False)
        )

        complete_user_prompt = user_prompt + visual_context

    else:
        complete_user_prompt = user_prompt

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "system",
                "content": WASTEWISE_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": complete_user_prompt
            }
        ],
        "stream": True,
        "think": False,
        "options": {
            "num_predict": 2200,
            "temperature": 0.1
        }
    }

    full_response = ""

    try:
        with requests.post(
            OLLAMA_URL,
            json=payload,
            stream=True,
            timeout=(10, 300)
        ) as response:

            response.raise_for_status()

            for line in response.iter_lines():

                if not line:
                    continue

                if isinstance(line, bytes):
                    line = line.decode("utf-8")

                data = json.loads(line)

                if data.get("error"):
                    raise RuntimeError(data["error"])

                message = data.get("message", {})
                token = message.get("content", "")

                if token:
                    full_response += token

                    if on_token is not None:
                        on_token(full_response)

        if not full_response.strip():
            raise RuntimeError(
                "The local AI model returned an empty response."
            )

        return full_response

    except requests.exceptions.ConnectionError as error:
        raise RuntimeError(
            "Cannot connect to Ollama. Make sure Ollama is running."
        ) from error

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "The AI response timed out. Please try again."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"Ollama request failed: {error}"
        ) from error

    except json.JSONDecodeError as error:
        raise RuntimeError(
            "Ollama returned an invalid streaming response."
        ) from error
