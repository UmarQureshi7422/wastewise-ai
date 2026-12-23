
from pathlib import Path
from collections import Counter
import ast
import csv
import re

DATASET_DIR = Path(
    r"C:\WWData\ElectroCom61 A Multiclass Dataset for Detection of Electronic Components\ElectroCom-61_v2"
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ["train", "valid", "test"]


def load_class_names():
    yaml_path = DATASET_DIR / "data.yaml"

    if not yaml_path.exists():
        raise FileNotFoundError(f"Missing configuration: {yaml_path}")

    content = yaml_path.read_text(encoding="utf-8")

    match = re.search(
        r"names:\s*(\[[\s\S]*?\])",
        content
    )

    if not match:
        raise ValueError("Could not read class names from data.yaml")

    return ast.literal_eval(match.group(1))


def inspect_split(split, class_names):
    image_dir = DATASET_DIR / split / "images"
    label_dir = DATASET_DIR / split / "labels"

    if not image_dir.exists() or not label_dir.exists():
        print(f"\nWARNING: Missing folders for {split}")
        return None

    images = [
        path for path in image_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTENSIONS
    ]

    labels = list(label_dir.glob("*.txt"))

    label_stems = {path.stem for path in labels}
    image_stems = {path.stem for path in images}

    missing_labels = image_stems - label_stems
    missing_images = label_stems - image_stems

    class_counts = Counter()
    invalid_rows = 0
    valid_rows = 0

    for label_file in labels:
        for line_number, line in enumerate(
            label_file.read_text(
                encoding="utf-8",
                errors="replace"
            ).splitlines(),
            start=1
        ):
            if not line.strip():
                continue

            parts = line.split()

            try:
                if len(parts) != 5:
                    raise ValueError("Expected 5 values")

                class_id = int(parts[0])
                coordinates = [float(value) for value in parts[1:]]

                if not 0 <= class_id < len(class_names):
                    raise ValueError("Invalid class ID")

                if not all(0 <= value <= 1 for value in coordinates):
                    raise ValueError("Coordinates outside 0-1 range")

                if coordinates[2] <= 0 or coordinates[3] <= 0:
                    raise ValueError("Invalid bounding-box dimensions")

                class_counts[class_id] += 1
                valid_rows += 1

            except (ValueError, OverflowError):
                invalid_rows += 1
                print(
                    f"Invalid annotation: {label_file.name}, "
                    f"line {line_number}"
                )

    print(f"\n{'=' * 55}")
    print(f"SPLIT: {split.upper()}")
    print(f"{'=' * 55}")
    print(f"Images: {len(images)}")
    print(f"Label files: {len(labels)}")
    print(f"Images without labels: {len(missing_labels)}")
    print(f"Labels without images: {len(missing_images)}")
    print(f"Valid annotated objects: {valid_rows}")
    print(f"Invalid annotation rows: {invalid_rows}")

    print("\nClass distribution:")

    for class_id, class_name in enumerate(class_names):
        print(
            f"{class_id:02d} | {class_name:35s} | "
            f"{class_counts[class_id]}"
        )

    return {
        "split": split,
        "images": len(images),
        "labels": len(labels),
        "missing_labels": len(missing_labels),
        "missing_images": len(missing_images),
        "valid_objects": valid_rows,
        "invalid_rows": invalid_rows,
        "class_counts": class_counts
    }


def main():
    print("\nWASTEWISE AI - YOLO DATASET INSPECTION")
    print("=" * 55)

    class_names = load_class_names()

    print(f"Dataset: {DATASET_DIR}")
    print(f"Number of classes: {len(class_names)}")

    results = []

    for split in SPLITS:
        result = inspect_split(split, class_names)

        if result is not None:
            results.append(result)

    report_path = DATASET_DIR / "wastewise_dataset_report.csv"

    with report_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "class_id",
            "class_name",
            "train_objects",
            "valid_objects",
            "test_objects"
        ])

        for class_id, class_name in enumerate(class_names):
            counts = []

            for split in SPLITS:
                result = next(
                    (item for item in results
                     if item["split"] == split),
                    None
                )

                counts.append(
                    result["class_counts"][class_id]
                    if result else 0
                )

            writer.writerow([
                class_id,
                class_name,
                *counts
            ])

    print("\n" + "=" * 55)
    print("INSPECTION COMPLETE")
    print(f"Class report saved to: {report_path}")
    print("Original dataset files were not modified.")


if __name__ == "__main__":
    main()
