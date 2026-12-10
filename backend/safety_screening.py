
import re


def screen_safety(description: str) -> dict:
    """Preliminary keyword screening, not an electrical safety diagnosis."""

    if not isinstance(description, str):
        raise TypeError("Description must be text.")

    safety_indicators = {
        "burning": [
            "burning smell", "burnt smell", "burn marks",
            "charred", "burning odor"
        ],
        "damaged_wiring": [
            "exposed wire", "exposed wiring", "damaged wire",
            "frayed wire", "damaged wiring", "loose electrical wire"
        ],
        "overheating": [
            "overheating", "overheated", "excessive heat",
            "motor gets hot", "motor becomes hot"
        ],
        "smoke": ["smoke", "smoking"],
        "electrical_fault": [
            "short circuit", "electrical short", "electric shock",
            "sparking", "sparks"
        ]
    }

    detected_indicators = []

    # Split text into clauses so negation does not affect later hazards.
    clauses = re.split(
        r"\b(?:but|however|although|yet)\b|[,;.!?]",
        description.lower()
    )

    negation_pattern = re.compile(
        r"\b(?:no|not|never|without|doesn't have|does not have|has no|hasn't)\b"
    )

    for category, keywords in safety_indicators.items():
        category_detected = False

        for clause in clauses:
            for keyword in keywords:
                match = re.search(re.escape(keyword), clause)

                if match:
                    preceding_text = clause[:match.start()].strip()
                    words_before = preceding_text.split()[-4:]
                    context = " ".join(words_before)

                    if not negation_pattern.search(context):
                        category_detected = True
                        break

            if category_detected:
                break

        if category_detected:
            detected_indicators.append(category)

    safety_flag = bool(detected_indicators)

    return {
        "detected_indicators": detected_indicators,
        "safety_flag": safety_flag,
        "safety_status": (
            "Specialist inspection required"
            if safety_flag
            else "No listed warning indicators detected"
        ),
        "technician_inspection_required": True
    }
