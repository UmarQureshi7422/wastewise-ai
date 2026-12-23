
from pathlib import Path
from collections import defaultdict
import hashlib
import csv

DATASET_DIR = Path(
    r"C:\WWData\ElectroCom61 A Multiclass Dataset for Detection of Electronic Components\ElectroCom-61_v2"
)

SPLITS = ["train", "valid", "test"]
EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def calculate_hash(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def main():
    hashes = defaultdict(list)

    for split in SPLITS:
        image_dir = DATASET_DIR / split / "images"

        for image_path in image_dir.iterdir():
            if image_path.suffix.lower() not in EXTENSIONS:
                continue

            digest = calculate_hash(image_path)

            hashes[digest].append({
                "split": split,
                "path": str(image_path)
            })

    duplicates = []

    for digest, entries in hashes.items():
        if len(entries) > 1:
            splits = {entry["split"] for entry in entries}

            duplicates.append({
                "sha256": digest,
                "split_count": len(splits),
                "splits": ", ".join(sorted(splits)),
                "files": " | ".join(
                    entry["path"] for entry in entries
                )
            })

    report_path = DATASET_DIR / "duplicate_image_report.csv"

    with report_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "sha256",
                "split_count",
                "splits",
                "files"
            ]
        )
        writer.writeheader()
        writer.writerows(duplicates)

    cross_split = sum(
        1 for item in duplicates
        if item["split_count"] > 1
    )

    print("\nWASTEWISE AI - IMAGE DUPLICATE AUDIT")
    print("=" * 45)
    print(f"Unique duplicate groups: {len(duplicates)}")
    print(f"Groups spanning multiple splits: {cross_split}")
    print(f"Report saved: {report_path}")
    print("No original images were modified or deleted.")


if __name__ == "__main__":
    main()
