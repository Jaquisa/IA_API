import time
import psycopg
from pgvector.psycopg import register_vector

from . import config


def connect(retries: int = 20) -> psycopg.Connection:
    """Conecta a PostgreSQL (reintenta mientras el contenedor arranca)."""
    last = None
    for _ in range(retries):
        try:
            conn = psycopg.connect(config.DATABASE_URL, autocommit=True)
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            register_vector(conn)
            return conn
        except psycopg.OperationalError as e:
            last = e
            time.sleep(2)
    raise last


def init_schema(conn: psycopg.Connection) -> None:
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS chunks (
            id        BIGSERIAL PRIMARY KEY,
            doc       TEXT    NOT NULL,   -- nombre del documento
            article   TEXT    NOT NULL,   -- numero de articulo ('-' si no aplica)
            page      INTEGER NOT NULL,   -- pagina donde empieza el fragmento
            chunk_idx INTEGER NOT NULL,   -- posicion del fragmento en el documento
            content   TEXT    NOT NULL,
            embedding vector({config.EMBED_DIM}) NOT NULL,
            UNIQUE (doc, chunk_idx)
        )
        """
    )
    # HNSW + distancia coseno (ver README, seccion "Decisiones de diseno").
    conn.execute(
        "CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw "
        "ON chunks USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64)"
    )
