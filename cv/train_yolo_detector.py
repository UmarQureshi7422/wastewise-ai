
from pathlib import Path
from ultralytics import YOLO


DATA_YAML = Path(
    r"C:\WWData\WasteWise-ElectroCom61-balanced\data.yaml"
)

OUTPUT_DIR = r"C:\WWData\WasteWise-YOLO-runs"
MODEL_NAME = "yolo11n.pt"


def main():
    if not DATA_YAML.exists():
        raise FileNotFoundError(
            f"Dataset configuration not found: {DATA_YAML}"
        )

    print("Loading pretrained YOLO11n model...")
    model = YOLO(MODEL_NAME)

    print("Starting WasteWise AI detector training...")
    print("Device: CPU")
    print("Epochs: 30")

    results = model.train(
        data=str(DATA_YAML),
        epochs=30,
        imgsz=416,
        batch=4,
        device="cpu",
        workers=0,
        cache=False,
        pretrained=True,
        patience=8,
        save_period=5,
        project=OUTPUT_DIR,
        name="electrocom61_full_training",
        exist_ok=True,
        plots=True,
        verbose=True,
        seed=42,
        deterministic=True
    )

    print("\nTraining completed.")
    print(f"Results directory: {results.save_dir}")

    best_model = (
        Path(results.save_dir) / "weights" / "best.pt"
    )

    last_model = (
        Path(results.save_dir) / "weights" / "last.pt"
    )

    if best_model.exists():
        print(f"Best model: {best_model}")

    if last_model.exists():
        print(f"Last model: {last_model}")


if __name__ == "__main__":
    main()
