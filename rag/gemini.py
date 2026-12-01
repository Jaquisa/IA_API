"""Cliente Gemini con manejo de limites de la capa gratuita (lotes + backoff exponencial)."""
import time
import numpy as np
from google import genai
from google.genai import types

from . import config

_client = None


def client() -> genai.Client:
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY or config.GEMINI_API_KEY.startswith("pon_tu"):
            raise RuntimeError("Falta GEMINI_API_KEY en el archivo .env")
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def with_retry(fn, max_tries: int = 6):
    """Reintenta ante 429 / 5xx con espera exponencial (2, 4, 8, ... s)."""
    for attempt in range(max_tries):
        try:
            return fn()
        except Exception as e:  # google.genai.errors.APIError
            code = getattr(e, "code", None)
            retriable = code in (429, 500, 502, 503, 504) or "RESOURCE_EXHAUSTED" in str(e)
            if not retriable or attempt == max_tries - 1:
                raise
            wait = min(2 ** (attempt + 1), 60)
            print(f"  [limite/transitorio {code}] reintento {attempt + 1} en {wait}s")
            time.sleep(wait)


def _normalize(m: np.ndarray) -> np.ndarray:
    # Con dimensiones reducidas (Matryoshka) los vectores no vienen normalizados.
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def embed(texts: list[str], task_type: str, batch_size: int = 50, pause: float = 1.0) -> np.ndarray:
    """task_type: RETRIEVAL_DOCUMENT para fragmentos, RETRIEVAL_QUERY para preguntas."""
    out = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        res = with_retry(
            lambda: client().models.embed_content(
                model=config.EMBED_MODEL,
                contents=batch,
                config=types.EmbedContentConfig(
                    task_type=task_type, output_dimensionality=config.EMBED_DIM
                ),
            )
        )
        out.extend(e.values for e in res.embeddings)
        if i + batch_size < len(texts):
            time.sleep(pause)  # respeta RPM de la capa gratuita
    return _normalize(np.array(out, dtype=np.float32))


def generate(prompt: str, system: str) -> str:
    res = with_retry(
        lambda: client().models.generate_content(
            model=config.GEN_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=system, temperature=0.1),
        )
    )
    return res.text or ""
