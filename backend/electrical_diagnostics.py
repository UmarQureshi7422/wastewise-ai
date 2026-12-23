
import math


def evaluate_measurement(measurement):
    value = measurement.get("measured_value")
    minimum = measurement.get("expected_min")
    maximum = measurement.get("expected_max")

    result = {
        "component_type": measurement.get("component_type"),
        "measurement_name": measurement.get("measurement_name"),
        "measured_value": value,
        "unit": measurement.get("unit"),
        "test_result": "Insufficient evidence",
        "explanation": "",
        "technician_review_required": True
    }

    if value is None:
        result["explanation"] = "No measured value supplied."
        return result

    try:
        value = float(value)
        if not math.isfinite(value):
            raise ValueError
        if minimum is not None:
            minimum = float(minimum)
        if maximum is not None:
            maximum = float(maximum)
    except (TypeError, ValueError):
        result["explanation"] = "Invalid measurement or reference range."
        return result

    if minimum is None and maximum is None:
        result["explanation"] = "No reference specification supplied."
        return result

    if minimum is not None and maximum is not None:
        if minimum > maximum:
            result["explanation"] = "Invalid reference range."
            return result

    if minimum is not None and value < minimum:
        result["test_result"] = "Out of specification"
    elif maximum is not None and value > maximum:
        result["test_result"] = "Out of specification"
    else:
        result["test_result"] = "Within specification"

    result["explanation"] = (
        "Measurement is outside the supplied reference range."
        if result["test_result"] == "Out of specification"
        else "Measurement is within the supplied reference range. "
             "This does not prove full component functionality."
    )

    return result


def evaluate_case_measurements(measurements):
    results = [evaluate_measurement(item) for item in measurements]

    abnormal = sum(
        item["test_result"] == "Out of specification"
        for item in results
    )

    normal = sum(
        item["test_result"] == "Within specification"
        for item in results
    )

    insufficient = sum(
        item["test_result"] == "Insufficient evidence"
        for item in results
    )

    if abnormal:
        status = "Potential electrical abnormalities detected"
    elif insufficient:
        status = "Insufficient evidence"
    elif normal:
        status = "Measurements within supplied specifications"
    else:
        status = "No measurements available"

    return {
        "overall_status": status,
        "total_measurements": len(results),
        "within_specification": normal,
        "out_of_specification": abnormal,
        "insufficient_evidence": insufficient,
        "measurements": results,
        "technician_review_required": True,
        "limitations": [
            "Only supplied measurements and reference ranges are evaluated.",
            "Within-range measurements do not prove full functionality.",
            "Out-of-range measurements are not definitive fault diagnoses.",
            "Technician verification is required before reuse.",
            "This is not an electrical safety certification."
        ]
    }
