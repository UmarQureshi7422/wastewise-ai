
from pathlib import Path
import argparse
import csv

import cv2


SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# Preliminary screening thresholds. These require dataset-specific validation.
MIN_WIDTH = 256
MIN_HEIGHT = 256
BLUR_THRESHOLD = 50.0
DARK_THRESHOLD = 40.0
BRIGHT_THRESHOLD = 220.0


def analyze_image_quality(image_path):
    image_path = Path(image_path)

    image = cv2.imread(str(image_path))

    if image is None:
        return {
            "image": image_path.name,
            "width": None,
            "height": None,
            "blur_score": None,
            "brightness": None,
            "quality_status": "Unreadable",
            "issues": "Image could not be opened"
        }

    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    blur_score = float(cv2.Laplacian(
        gray, cv2.CV_64F
    ).var())

    brightness = float(gray.mean())

    issues = []

    if width < MIN_WIDTH or height < MIN_HEIGHT:
        issues.append("Low resolution")

    if blur_score < BLUR_THRESHOLD:
        issues.append("Possible blur")

    if brightness < DARK_THRESHOLD:
        issues.append("Too dark")

    if brightness > BRIGHT_THRESHOLD:
        issues.append("Too bright")

    return {
        "image": image_path.name,
        "width": width,
        "height": height,
        "blur_score": round(blur_score, 2),
        "brightness": round(brightness, 2),
        "quality_status": "Review required" if issues else "Screening passed",
        "issues": "; ".join(issues) if issues else "None detected"
    }


def scan_folder(source_dir, output_csv):
    source_dir = Path(source_dir)

    if not source_dir.exists():
        raise FileNotFoundError(
            f"Image directory not found: {source_dir}"
        )

    image_paths = sorted(
        path for path in source_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    if not image_paths:
        raise ValueError("No supported images found.")

    results = [
        analyze_image_quality(path)
        for path in image_paths
    ]

    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    with output_csv.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    passed = sum(
        item["quality_status"] == "Screening passed"
        for item in results
    )

    review = sum(
        item["quality_status"] == "Review required"
        for item in results
    )

    unreadable = sum(
        item["quality_status"] == "Unreadable"
        for item in results
    )

    print("\nIMAGE QUALITY SCREENING")
    print("-----------------------")
    print(f"Images scanned: {len(results)}")
    print(f"Screening passed: {passed}")
    print(f"Review required: {review}")
    print(f"Unreadable: {unreadable}")
    print(f"\nReport saved: {output_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="WasteWise AI image quality screening"
    )

    parser.add_argument(
        "--source",
        required=True,
        help="Folder containing images"
    )

    parser.add_argument(
        "--output",
        default="artifacts/image_quality_report.csv",
        help="Output CSV report"
    )

    args = parser.parse_args()

    scan_folder(args.source, args.output)
