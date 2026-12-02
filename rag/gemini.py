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
            network = type(e).__module__.startswith(("httpx", "httpcore"))  # desconexiones, timeouts
            retriable = (code in (429, 500, 502, 503, 504) or "RESOURCE_EXHAUSTED" in str(e)
                         or network)
            if not retriable or attempt == max_tries - 1:
                raise
            wait = min(2 ** (attempt + 1), 60)
            print(f"  [limite/transitorio {code}] reintento {attempt + 1} en {wait}s")
            time.sleep(wait)


def _normalize(m: np.ndarray) -> np.ndarray:
    # Con dimensiones reducidas (Matryoshka) los vectores no vienen normalizados.
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def embed(texts: list[str], task_type: str) -> np.ndarray:
    """Embeddings de UN lote (el que llama decide el tamano del lote y las pausas).
    task_type: RETRIEVAL_DOCUMENT para fragmentos, RETRIEVAL_QUERY para preguntas."""
    # Cada texto va como su propio Content: con gemini-embedding-2, una lista de strings se
    # fusiona en UN solo vector; asi se obtiene un vector por texto.
    res = with_retry(
        lambda: client().models.embed_content(
            model=config.EMBED_MODEL,
            contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
            config=types.EmbedContentConfig(
                task_type=task_type, output_dimensionality=config.EMBED_DIM
            ),
        ),
        max_tries=8,
    )
    return _normalize(np.array([e.values for e in res.embeddings], dtype=np.float32))


def generate(prompt: str, system: str) -> str:
    """Prueba los modelos de GEN_MODELS en orden; si uno sigue saturado tras reintentar, usa el siguiente."""
    last = None
    for i, model in enumerate(config.GEN_MODELS):
        is_last = i == len(config.GEN_MODELS) - 1
        try:
            res = with_retry(
                lambda: client().models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(system_instruction=system, temperature=0.1),
                ),
                max_tries=6 if is_last else 3,
            )
            return res.text or ""
        except Exception as e:
            last = e
            if is_last or getattr(e, "code", None) not in (404, 429, 500, 503):
                raise
            print(f"  [{model} no disponible ({getattr(e, 'code', '?')}), probando {config.GEN_MODELS[i + 1]}]")
    raise last
