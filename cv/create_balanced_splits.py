from pathlib import Path
from collections import Counter
from shutil import copy2
import ast
import re

import numpy as np
from iterstrat.ml_stratifiers import MultilabelStratifiedShuffleSplit


SOURCE = Path(
    r"C:\WWData\ElectroCom61 A Multiclass Dataset for Detection of Electronic Components\ElectroCom-61_v2"
)

OUTPUT = Path(r"C:\WWData\WasteWise-ElectroCom61-balanced")

SPLITS = ["train", "valid", "test"]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
RANDOM_STATE = 42


def load_classes():
    content = (SOURCE / "data.yaml").read_text(encoding="utf-8")
    match = re.search(r"names:\s*(\[[\s\S]*?\])", content)

    if not match:
        raise ValueError("Could not read class names.")

    return ast.literal_eval(match.group(1))


def collect_images(class_count):
    records = []

    for split in SPLITS:
        image_dir = SOURCE / split / "images"
        label_dir = SOURCE / split / "labels"

        for image in sorted(image_dir.iterdir()):
            if image.suffix.lower() not in IMAGE_EXTENSIONS:
                continue

            label = label_dir / f"{image.stem}.txt"

            if not label.exists():
                raise FileNotFoundError(
                    f"Missing label for image: {image}"
                )

            present_classes = set()

            for line in label.read_text(
                encoding="utf-8"
            ).splitlines():
                if not line.strip():
                    continue

                parts = line.split()

                if len(parts) != 5:
                    raise ValueError(
                        f"Invalid annotation in {label}"
                    )

                class_id = int(parts[0])

                if not 0 <= class_id < class_count:
                    raise ValueError(
                        f"Invalid class ID in {label}"
                    )

                present_classes.add(class_id)

            records.append({
                "image": image,
                "label": label,
                "classes": present_classes
            })

    if not records:
        raise ValueError("No images found.")

    return records


def make_multilabel_matrix(records, class_count):
    matrix = np.zeros(
        (len(records), class_count),
        dtype=np.int8
    )

    for index, record in enumerate(records):
        for class_id in record["classes"]:
            matrix[index, class_id] = 1

    return matrix


def main():
    print("\nWASTEWISE AI - BALANCED YOLO DATASET")
    print("=" * 50)

    if OUTPUT.exists():
        if any(OUTPUT.iterdir()):
            raise FileExistsError(
                f"Output folder is not empty: {OUTPUT}\n"
                "Choose a new empty output folder before proceeding."
            )
    else:
        OUTPUT.mkdir(parents=True)

    class_names = load_classes()
    records = collect_images(len(class_names))
    matrix = make_multilabel_matrix(records, len(class_names))

    indices = np.arange(len(records))

    # First reserve 10% for testing.
    first_split = MultilabelStratifiedShuffleSplit(
        n_splits=1,
        test_size=0.10,
        random_state=RANDOM_STATE
    )

    train_valid_idx, test_idx = next(
        first_split.split(indices, matrix)
    )

    # Reserve 20% of the complete dataset for validation.
    # 20 / 90 = 22.22% of the remaining images.
    second_split = MultilabelStratifiedShuffleSplit(
        n_splits=1,
        test_size=2 / 9,
        random_state=RANDOM_STATE
    )

    train_relative, valid_relative = next(
        second_split.split(
            train_valid_idx,
            matrix[train_valid_idx]
        )
    )

    train_idx = train_valid_idx[train_relative]
    valid_idx = train_valid_idx[valid_relative]

    assignments = {
        "train": train_idx,
        "valid": valid_idx,
        "test": test_idx
    }

    # Create output structure.
    for split in SPLITS:
        (OUTPUT / split / "images").mkdir(
            parents=True,
            exist_ok=True
        )
        (OUTPUT / split / "labels").mkdir(
            parents=True,
            exist_ok=True
        )

    # Copy images and matching annotations.
    for split, selected_indices in assignments.items():
        for index in selected_indices:
            record = records[int(index)]

            copy2(
                record["image"],
                OUTPUT / split / "images" / record["image"].name
            )

            copy2(
                record["label"],
                OUTPUT / split / "labels" / record["label"].name
            )

    # Create YOLO configuration.
    names = ", ".join(
        repr(name) for name in class_names
    )

    yaml_content = (
        "path: .\n"
        "train: train/images\n"
        "val: valid/images\n"
        "test: test/images\n"
        f"nc: {len(class_names)}\n"
        f"names: [{names}]\n"
    )

    (OUTPUT / "data.yaml").write_text(
        yaml_content,
        encoding="utf-8"
    )

    print("\nSPLIT SUMMARY")

    for split, selected_indices in assignments.items():
        print(f"{split}: {len(selected_indices)} images")

    print("\nCLASS IMAGE COVERAGE")

    for class_id, class_name in enumerate(class_names):
        counts = []

        for split in SPLITS:
            count = sum(
                1 for index in assignments[split]
                if class_id in records[int(index)]["classes"]
            )
            counts.append(count)

        print(
            f"{class_name:35s} "
            f"train={counts[0]:3d} "
            f"valid={counts[1]:3d} "
            f"test={counts[2]:3d}"
        )

    print("\nNew dataset created at:")
    print(OUTPUT)
    print("\nOriginal dataset was not modified.")


if __name__ == "__main__":
    main()
