
from pathlib import Path
import argparse
import json

from ultralytics import YOLO

from cv.image_quality import analyze_image_quality


MODEL_PATH = Path(
    r"C:\WWData\WasteWise-YOLO-runs\electrocom61_full_training\weights\best.pt"
)

IMAGE_SIZE = 416
CONFIDENCE_THRESHOLD = 0.25


class WasteWiseDetector:
    """Combines image-quality screening with YOLO component detection."""

    def __init__(self, model_path=MODEL_PATH):
        self.model_path = Path(model_path)

        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"YOLO model not found: {self.model_path}"
            )

        print("Loading WasteWise AI YOLO11n model...")
        self.model = YOLO(str(self.model_path))
        print("Model loaded successfully.")

    def analyze_image(self, image_path):
        image_path = Path(image_path)

        if not image_path.is_file():
            raise FileNotFoundError(
                f"Image not found: {image_path}"
            )

        # Step 1: Check image quality.
        quality = analyze_image_quality(image_path)

        # Do not run detection on unreadable images.
        if quality["quality_status"] == "Unreadable":
            return {
                "image": image_path.name,
                "quality": quality,
                "detection_status": "Skipped",
                "detections": [],
                "technician_review_required": True
            }

        # Step 2: Run YOLO detection.
        results = self.model.predict(
            source=str(image_path),
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE_THRESHOLD,
            device="cpu",
            verbose=False
        )

        detections = []

        for result in results:
            if result.boxes is None:
                continue

            for box in result.boxes:
                class_id = int(box.cls.item())
                confidence = float(box.conf.item())
                coordinates = box.xyxy[0].tolist()

                class_name = result.names[class_id]

                detections.append({
                    "component": class_name,
                    "confidence": round(confidence, 4),
                    "bounding_box_xyxy": [
                        round(float(value), 2)
                        for value in coordinates
                    ]
                })

        # Step 3: Return visual evidence.
        return {
            "image": image_path.name,
            "quality": quality,
            "detection_status": (
                "Detections found"
                if detections
                else "No detections found"
            ),
            "detections": detections,
            "technician_review_required": True,
            "limitations": [
                "Detections are visual predictions, not confirmed components.",
                "Component condition and functionality are not established.",
                "Electrical safety is not established by image analysis.",
                "Technician inspection is required."
            ]
        }


def main():
    parser = argparse.ArgumentParser(
        description="WasteWise AI image analysis"
    )

    parser.add_argument(
        "--image",
        required=True,
        help="Path to the image to analyze"
    )

    args = parser.parse_args()

    detector = WasteWiseDetector()
    result = detector.analyze_image(args.image)

    print("\nWASTEWISE AI VISUAL ASSESSMENT")
    print("-----------------------------")
    print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()
