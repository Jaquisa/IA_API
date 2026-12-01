"""Corre eval/questions.json y escribe eval/results.md para analizar aciertos y fallos."""
import json
import time
from pathlib import Path

from . import db, pipeline


def main() -> None:
    qs = json.loads(Path("eval/questions.json").read_text(encoding="utf-8"))
    conn = db.connect()
    lines = ["# Resultados de evaluacion\n"]
    for q in qs:
        text, hits = pipeline.answer(q["question"], conn=conn)
        time.sleep(4)  # evita el limite de RPM de la capa gratuita
        lines += [
            f"## [{q['type']}] {q['question']}",
            f"**Esperado:** {q['expected']}\n",
            f"**Respuesta:** {text}\n",
            "**Fragmentos recuperados:**",
            *[f"- ({h.similarity:.3f}) {h.label}: {h.content[:160].replace(chr(10), ' ')}..." for h in hits],
            "\n**Veredicto (completar a mano):** ACIERTO / PARCIAL / FALLO — por que: \n",
        ]
        print("ok:", q["question"])
    Path("eval/results.md").write_text("\n".join(lines), encoding="utf-8")
    print("Escrito eval/results.md")


if __name__ == "__main__":
    main()
