"""Ingesta: lee documentos -> limpia -> fragmenta por ARTICULO -> embeddings -> PostgreSQL.

Estrategia de fragmentacion (ver README):
  1. Se une todo el documento (los articulos cruzan paginas) recordando en que pagina empieza cada caracter.
  2. Se parte por "ARTÍCULO N." -> cada articulo es una unidad semantica natural de una ley.
  3. Si un articulo supera CHUNK_SIZE, se subdivide con solapamiento CHUNK_OVERLAP y cada
     sub-fragmento lleva como prefijo el encabezado del articulo ("ARTÍCULO 140. Comportamientos...")
     para que su embedding no pierda el contexto.
"""
import bisect
import re
import sys
import time
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from . import config, db, gemini

# Encabezado/pie que Funcion Publica repite en cada pagina del PDF.
BOILERPLATE = re.compile(
    r"^(Departamento Administrativo de la Función Pública|Ley 1801 de 2016 \d+ EVA - Gestor Normativo)\s*$",
    re.MULTILINE,
)
ARTICLE = re.compile(r"^ART[ÍI]CULO\s+(\d+[A-Z]?)\s*[°º]?\.", re.MULTILINE)


def read_pages(path: Path) -> list[tuple[int, str]]:
    """Devuelve [(pagina, texto)]. Para HTML/TXT la pagina es 1."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(str(path))
        return [(i + 1, p.extract_text() or "") for i, p in enumerate(reader.pages)]
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if ext in (".html", ".htm"):
        soup = BeautifulSoup(raw, "html.parser")
        for t in soup(["script", "style", "nav", "footer", "header"]):
            t.decompose()
        raw = soup.get_text("\n")
    return [(1, raw)]


def clean(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)       # ligaduras: "ﬁ" -> "fi"
    text = text.replace("\x00", " ")
    text = BOILERPLATE.sub("", text)
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)            # lineas vacias de relleno
    return text.strip()


NUM_ITEM = re.compile(r"^(\d+)\.\s+(.*)")
TABLE_ROW = re.compile(r"^Numeral\s+(\d+)\b\s*(.*)")
STOP = ("Numeral", "(", "PARÁGRAFO", "ARTÍCULO", "COMPORTAMIENTOS")


def enrich_tables(body: str) -> str:
    """Las tablas 'Numeral N -> medida correctiva' de un articulo no dicen QUE comportamiento
    sancionan (solo el numero), asi que su embedding no se parece a ninguna pregunta.
    Se reescribe cada fila anteponiendo el texto del numeral N del mismo articulo:
        'Numeral 7 Multa tipo 2; ...'  ->
        'Numeral 7 [Consumir bebidas alcoholicas ...] -> MEDIDA CORRECTIVA: Multa tipo 2; ...'"""
    lines = body.split("\n")
    # 1. Comportamientos numerados (primera aparicion de cada numero = lista principal).
    behaviors, cur = {}, None
    for ln in lines:
        m = NUM_ITEM.match(ln)
        if m and m.group(1) not in behaviors:
            cur = m.group(1)
            behaviors[cur] = m.group(2)
        elif cur and not ln.startswith(STOP) and not NUM_ITEM.match(ln):
            behaviors[cur] += " " + ln
        else:
            cur = None
    if not behaviors:
        return body
    # 2. Reescribir las filas de la tabla.
    out, i = [], 0
    while i < len(lines):
        m = TABLE_ROW.match(lines[i])
        if not m or m.group(1) not in behaviors:
            out.append(lines[i]); i += 1; continue
        row = m.group(2)
        i += 1
        while i < len(lines) and not lines[i].startswith(STOP) and lines[i].strip():
            row += " " + lines[i]; i += 1
        what = behaviors[m.group(1)].strip()
        what = what[:300] + ("..." if len(what) > 300 else "")
        out.append(f"Numeral {m.group(1)} [{what}] -> MEDIDA CORRECTIVA: {row.strip()}")
    return "\n".join(out)


def split_text(text: str, size: int, overlap: int) -> list[tuple[int, str]]:
    """Ventana deslizante que prefiere cortar en salto de linea > oracion > espacio.
    Devuelve [(offset_inicio, texto)]."""
    out, start, n = [], 0, len(text)
    while start < n:
        end = min(start + size, n)
        if end < n:
            window = text[start:end]
            for sep in ("\n", ". ", " "):
                cut = window.rfind(sep)
                if cut > size * 0.5:
                    end = start + cut + len(sep)
                    break
        piece = text[start:end].strip()
        if len(piece) > 40:
            out.append((start, piece))
        if end >= n:
            break
        # El solapamiento arranca en inicio de linea (o de palabra), nunca a mitad de palabra.
        s = end - overlap
        nl = text.find("\n", s, end)
        sp = text.find(" ", s, end)
        s = nl + 1 if nl != -1 else (sp + 1 if sp != -1 else s)
        start = max(s, start + 1)
    return out


def chunk_document(pages: list[tuple[int, str]], size: int, overlap: int) -> list[dict]:
    # 1. Unir paginas recordando el offset donde empieza cada una.
    parts, starts, pos = [], [], 0
    for page, raw in pages:
        t = clean(raw) + "\n"
        starts.append(pos)
        parts.append(t)
        pos += len(t)
    full = "".join(parts)
    page_of = lambda off: pages[bisect.bisect_right(starts, off) - 1][0]

    # 2. Cortar por articulo (si no hay articulos, el documento entero es una unidad).
    marks = list(ARTICLE.finditer(full))
    units = []
    if marks:
        if marks[0].start() > 0:
            units.append(("preambulo", 0, full[: marks[0].start()]))
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(full)
            units.append((m.group(1), m.start(), full[m.start():end]))
    else:
        units.append(("-", 0, full))

    # 3. Subdividir articulos largos, anteponiendo el encabezado del articulo.
    chunks = []
    for article, base, body in units:
        body = enrich_tables(body.strip())
        header =body.split("\n", 1)[0][:160] if article not in ("-", "preambulo") else ""
        for j, (off, piece) in enumerate(split_text(body, size, overlap)):
            content = piece if (j == 0 or not header) else f"{header} [...]\n{piece}"
            chunks.append({"article": article, "page": page_of(base + off), "part": j, "content": content})
    return chunks


def main() -> None:
    conn = db.connect()
    db.init_schema(conn)
    files = [p for p in sorted(Path(config.DATA_DIR).glob("*")) if p.suffix.lower() in
             (".pdf", ".html", ".htm", ".txt", ".md")]
    if not files:
        print(f"No hay documentos en {config.DATA_DIR}/. Agrega PDFs/HTML/TXT publicos.")
        return
    for path in files:
        chunks = chunk_document(read_pages(path), config.CHUNK_SIZE, config.CHUNK_OVERLAP)
        have = {r[0] for r in conn.execute("SELECT chunk_idx FROM chunks WHERE doc = %s", (path.name,))}
        todo = [(i, c) for i, c in enumerate(chunks) if i not in have]
        if not todo:
            print(f"= {path.name}: ya ingerido ({len(have)} fragmentos), se omite")
            continue
        print(f"+ {path.name}: {len(chunks)} fragmentos ({len(have)} ya guardados), faltan {len(todo)}")
        # Lotes pequenos + pausa para respetar los limites de la capa gratuita; se guarda
        # cada lote al terminar, asi una interrupcion se retoma sin perder avance.
        B = config.EMBED_BATCH
        for s in range(0, len(todo), B):
            batch = todo[s : s + B]
            vecs = gemini.embed([c["content"] for _, c in batch], "RETRIEVAL_DOCUMENT")
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO chunks (doc, article, page, chunk_idx, content, embedding) "
                    "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    [(path.name, c["article"], c["page"], i, c["content"], v)
                     for (i, c), v in zip(batch, vecs)],
                )
            print(f"  {min(s + B, len(todo))}/{len(todo)} guardados", flush=True)
            if s + B < len(todo):
                time.sleep(config.EMBED_PAUSE)
        print("  listo.")
    total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    print(f"Total de fragmentos en la base: {total}")


if __name__ == "__main__":
    sys.exit(main())
