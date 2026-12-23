
import requests


OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "nomic-embed-text"


def generate_embedding(text: str) -> list[float]:
    """Generate a local text embedding using Ollama."""

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Embedding text cannot be empty.")

    payload = {
        "model": EMBEDDING_MODEL,
        "input": text
    }

    try:
        response = requests.post(
            OLLAMA_EMBED_URL,
            json=payload,
            timeout=(10, 120)
        )

        response.raise_for_status()
        data = response.json()

        embeddings = data.get("embeddings")

        if not embeddings or not embeddings[0]:
            raise RuntimeError(
                "Ollama returned an empty embedding."
            )

        return embeddings[0]

    except requests.exceptions.ConnectionError as error:
        raise RuntimeError(
            "Cannot connect to Ollama. Make sure Ollama is running."
        ) from error

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "Embedding generation timed out."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"Ollama embedding request failed: {error}"
        ) from error
