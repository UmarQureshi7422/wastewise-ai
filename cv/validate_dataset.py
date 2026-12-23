
import csv
import hashlib
from pathlib import Path
from collections import defaultdict

from PIL import Image, UnidentifiedImageError


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "data" / "cv_dataset"
RAW_DIR = DATASET_DIR / "raw"
MANIFEST_PATH = DATASET_DIR / "image_manifest.csv"

CLASSES = [
    "fans",
    "motors",
    "circuit_boards",
    "power_supply_modules",
    "electronic_components",
]

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}

TARGET_PER_CLASS = 150


def calculate_hash(file_path):
    """Calculate SHA-256 hash for duplicate detection."""

    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def validate_image(file_path):
    """Check whether an image can be opened and decoded."""

    try:
        with Image.open(file_path) as image:
            image.verify()

        with Image.open(file_path) as image:
            width, height = image.size
            image_format = image.format

        if width <= 0 or height <= 0:
            raise ValueError("Invalid image dimensions")

        return {
            "status": "Valid",
            "width": width,
            "height": height,
            "format": image_format,
            "error": ""
        }

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError
    ) as error:

        return {
            "status": "Corrupt",
            "width": "",
            "height": "",
            "format": "",
            "error": str(error)
        }


def main():

    print("\nWASTEWISE AI - CV DATASET VALIDATION")
    print("=" * 50)

    if not RAW_DIR.exists():
        print("ERROR: Raw dataset directory does not exist.")
        return

    manifest = []
    hashes = defaultdict(list)

    for class_name in CLASSES:

        class_dir = RAW_DIR / class_name
        class_dir.mkdir(parents=True, exist_ok=True)

        image_files = sorted(
            file for file in class_dir.rglob("*")
            if file.is_file()
            and file.suffix.lower() in SUPPORTED_FORMATS
        )

        valid_count = 0
        corrupt_count = 0

        for file_path in image_files:

            result = validate_image(file_path)

            file_hash = calculate_hash(file_path)

            relative_path = file_path.relative_to(BASE_DIR)

            if result["status"] == "Valid":
                valid_count += 1
                hashes[file_hash].append(str(relative_path))
            else:
                corrupt_count += 1

            manifest.append({
                "filename": file_path.name,
                "class": class_name,
                "path": str(relative_path),
                "width": result["width"],
                "height": result["height"],
                "format": result["format"],
                "file_size_bytes": file_path.stat().st_size,
                "sha256": file_hash,
                "status": result["status"],
                "duplicate": "No",
                "error": result["error"]
            })

        print(f"\nClass: {class_name}")
        print(f"Valid images: {valid_count}")
        print(f"Corrupt images: {corrupt_count}")
        print(f"Collection target: {TARGET_PER_CLASS}")
        print(f"Remaining to target: {max(0, TARGET_PER_CLASS - valid_count)}")

    # Mark duplicate image files.
    duplicate_count = 0

    for file_hash, paths in hashes.items():

        if len(paths) > 1:

            duplicate_count += len(paths) - 1

            for row in manifest:
                if row["sha256"] == file_hash:
                    row["duplicate"] = "Yes"

    # Save image manifest.
    fieldnames = [
        "filename",
        "class",
        "path",
        "width",
        "height",
        "format",
        "file_size_bytes",
        "sha256",
        "status",
        "duplicate",
        "error"
    ]

    with MANIFEST_PATH.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(manifest)

    total_valid = sum(
        1 for row in manifest
        if row["status"] == "Valid"
    )

    total_corrupt = sum(
        1 for row in manifest
        if row["status"] == "Corrupt"
    )

    print("\n" + "=" * 50)
    print("DATASET SUMMARY")
    print("=" * 50)

    print(f"Total image files: {len(manifest)}")
    print(f"Valid images: {total_valid}")
    print(f"Corrupt images: {total_corrupt}")
    print(f"Duplicate copies detected: {duplicate_count}")

    print(f"\nManifest saved to:\n{MANIFEST_PATH}")

    print(
        "\nNOTE: Duplicate images are flagged, not deleted. "
        "Review them before dataset splitting."
    )


if __name__ == "__main__":
    main()
