"""Local text embeddings for semantic memory.

Fully offline and free by default: Ollama serves `/api/embeddings`
locally (e.g. `ollama pull nomic-embed-text`). OLLAMA_HOST in config
can point at any OpenAI-compatible embedding endpoint instead -- no
paid API keys are required anywhere. Every caller degrades gracefully:
`embed()` returns None (not an exception) when the service is missing,
so keyword search takes over.
"""
import math

from core.logging_utils import add_log
from core.model_router import base_url as _default_base_url
from core.model_router import keep_alive, model_for

try:
    import requests
except ImportError:
    requests = None


def cosine_similarity(a, b) -> float:
    """Cosine similarity between two vectors. Uses numpy when available,
    otherwise a pure-Python fallback (fine for small embedding dims)."""
    if a is None or b is None:
        return 0.0
    try:
        import numpy as np
        va = np.asarray(a, dtype=float)
        vb = np.asarray(b, dtype=float)
        denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
        if denom == 0:
            return 0.0
        return float(np.dot(va, vb) / denom)
    except ImportError:
        pass

    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class OllamaEmbedder:
    def __init__(self, base_url=None, model=None, timeout=20):
        self.base_url = (base_url or _default_base_url()).rstrip("/")
        self.model = model or model_for("embed")
        self.timeout = timeout

    def embed(self, text: str):
        """Return an embedding vector for `text`, or None if unavailable."""
        if requests is None:
            add_log("embeddings", "requests not installed; embeddings unavailable.")
            return None
        try:
            resp = requests.post(
                f"{self.base_url}/api/embeddings",
                json={"model": self.model, "prompt": text, "keep_alive": keep_alive()},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            vec = resp.json().get("embedding")
            return list(vec) if vec else None
        except Exception as e:
            add_log("embeddings", f"embedding failed (is Ollama running?): {e}")
            return None
