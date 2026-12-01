import sys

from . import pipeline

q = " ".join(sys.argv[1:]) or input("Pregunta: ")
text, hits = pipeline.answer(q)
print("\n" + text + "\n\nFragmentos:")
for i, h in enumerate(hits, 1):
    print(f"[{i}] {h.similarity:.3f} {h.label}: {h.content[:200]!r}")
