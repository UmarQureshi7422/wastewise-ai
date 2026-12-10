
from pathlib import Path
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report
from sklearn.model_selection import cross_val_predict


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data" / "sample_cases.csv"


def load_dataset():
    df = pd.read_csv(DATA_PATH)

    required_columns = [
        "equipment_type",
        "symptom",
        "visible_condition",
        "inspection_category",
        "target_classification",
    ]

    missing = [col for col in required_columns if col not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df = df.dropna(subset=required_columns).copy()

    feature_columns = required_columns[:-1]

    X = df[feature_columns].fillna("").astype(str).agg(
        " ".join, axis=1
    )
    y = df["target_classification"].astype(str)

    return X, y


def build_classifier():
    return Pipeline([
        ("tfidf", TfidfVectorizer()),
        ("classifier", MultinomialNB())
    ])



def predict_case(
    equipment_type,
    symptom,
    visible_condition,
    inspection_category
):
    model = train_classifier()

    case_description = " ".join([
        equipment_type,
        symptom,
        visible_condition,
        inspection_category
    ])

    prediction = model.predict([case_description])[0]
    probabilities = model.predict_proba([case_description])[0]

    confidence = {
        str(label): float(probability)
        for label, probability in zip(
            model.classes_, probabilities
        )
    }

    sorted_scores = sorted(
        confidence.values(),
        reverse=True
    )

    top_score = sorted_scores[0]
    second_score = sorted_scores[1]

    uncertain = (
        top_score < 0.60
        or (top_score - second_score) < 0.10
    )

    return {
        "predicted_class": str(prediction),
        "class_probabilities": confidence,
        "uncertain": uncertain,
        "review_required": True
    }



def train_classifier():
    X, y = load_dataset()

    if len(X) < 2 or y.nunique() < 2:
        raise ValueError(
            "At least two cases and two target classes are required."
        )

    model = build_classifier()
    model.fit(X, y)

    return model



def evaluate_classifier():
    from sklearn.model_selection import StratifiedKFold
    from sklearn.metrics import (
        classification_report,
        confusion_matrix,
        accuracy_score
    )

    X, y = load_dataset()

    model = build_classifier()

    cv = StratifiedKFold(
        n_splits=4,
        shuffle=True,
        random_state=42
    )

    predictions = cross_val_predict(
        model,
        X,
        y,
        cv=cv
    )

    print("\nAccuracy:", accuracy_score(y, predictions))

    print("\nClassification Report:")
    print(
        classification_report(
            y,
            predictions,
            zero_division=0
        )
    )

    print("\nConfusion Matrix:")
    print(confusion_matrix(y, predictions))

    return predictions

def save_classifier():
    model = train_classifier()

    model_path = BASE_DIR / "artifacts" / "wastewise_classifier.joblib"

    model_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(model, model_path)

    print(f"Model saved to: {model_path}")

    return model_path


if __name__ == "__main__":
    model = train_classifier()

    print("WasteWise AI classifier trained successfully.")
    print("Classes:", list(model.classes_))

    try:
        print("\nEvaluation:")
        print(evaluate_classifier())
    except ValueError as error:
        print("\nEvaluation not yet reliable:", error)

    print("\nTesting a new case:")

    result = predict_case(
        equipment_type="Electric fan",
        symptom="Weak airflow",
        visible_condition="No obvious external damage",
        inspection_category="Basic inspection"
    )

    print("Complete prediction result:")
    print(result)

    save_classifier()
