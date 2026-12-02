import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "gemini-embedding-001")
# Lista separada por comas: se usa el primero; si esta saturado (503) se pasa al siguiente.
GEN_MODELS = [m.strip() for m in os.environ.get(
    "GEN_MODEL", "gemini-3.5-flash,gemini-3.1-flash-lite").split(",") if m.strip()]
GEN_MODEL = GEN_MODELS[0]
EMBED_DIM = int(os.environ.get("EMBED_DIM", 768))
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", 1000))
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", 150))
EMBED_BATCH = int(os.environ.get("EMBED_BATCH", 20))     # fragmentos por llamada
EMBED_PAUSE = float(os.environ.get("EMBED_PAUSE", 8))    # segundos entre lotes (capa gratuita)
TOP_K =int(os.environ.get("TOP_K", 5))
MIN_SIMILARITY = float(os.environ.get("MIN_SIMILARITY", 0.45))
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://rag:rag@localhost:5432/rag")
DATA_DIR = os.environ.get("DATA_DIR", "data")
