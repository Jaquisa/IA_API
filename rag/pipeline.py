"""Recuperacion (pgvector) + construccion del prompt + generacion (Gemini)."""
from dataclasses import dataclass

from . import config, db, gemini

SYSTEM = (
    "Eres un asistente que responde preguntas sobre el Codigo Nacional de Seguridad y Convivencia "
    "Ciudadana de Colombia (Ley 1801 de 2016) usando SOLO los fragmentos de contexto. Reglas: "
    "(1) Cita cada afirmacion con [n] segun el numero del fragmento y menciona el articulo. "
    "(2) Si el contexto no contiene la respuesta, responde exactamente: "
    "'No encontre esa informacion en los documentos.' y no uses conocimiento externo. "
    "(3) Si el contexto solo la responde en parte, responde esa parte y di que falta. "
    "(4) Si el fragmento indica que una expresion fue declarada INEXEQUIBLE, advierte que esa parte "
    "puede no estar vigente. (5) Responde en espanol, de forma breve y precisa."
)

NO_ANSWER = "No encontre esa informacion en los documentos."


@dataclass
class Hit:
    doc: str
    article: str
    page: int
    content: str
    similarity: float

    @property
    def label(self) -> str:
        art = f"Art. {self.article}" if self.article not in ("-", "preambulo") else self.article
        return f"{self.doc}, {art}, pag. {self.page}"


def retrieve(question: str, k: int | None = None, conn=None) -> list[Hit]:
    conn = conn or db.connect()
    k = k or config.TOP_K
    qvec = gemini.embed([question], "RETRIEVAL_QUERY")[0]
    conn.execute("SET hnsw.ef_search = 100")
    # <=> es distancia coseno; similitud = 1 - distancia.
    rows = conn.execute(
        "SELECT doc, article, page, content, 1 - (embedding <=> %s) AS sim "
        "FROM chunks ORDER BY embedding <=> %s LIMIT %s",
        (qvec, qvec, k),
    ).fetchall()
    return [Hit(*r) for r in rows]


def build_prompt(question: str, hits: list[Hit]) -> str:
    ctx = "\n\n".join(f"[{i}] ({h.label})\n{h.content}" for i, h in enumerate(hits, 1))
    return f"CONTEXTO:\n{ctx}\n\nPREGUNTA: {question}\n\nRESPUESTA (con citas [n]):"


def answer(question: str, k: int | None = None, conn=None) -> tuple[str, list[Hit]]:
    hits = retrieve(question, k, conn)
    # Guarda de umbral: si ni el mejor fragmento se parece, no gastamos una llamada al LLM.
    if not hits or hits[0].similarity < config.MIN_SIMILARITY:
        return NO_ANSWER, hits
    return gemini.generate(build_prompt(question, hits), SYSTEM), hits
