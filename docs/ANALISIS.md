# Análisis de la evaluación

Corpus: Ley 1801 de 2016 (509 fragmentos). Embeddings `gemini-embedding-001` (768d), coseno + HNSW, top-k = 5.
Detalle pregunta por pregunta, con fragmentos y similitudes: [`eval/results.md`](../eval/results.md).

## Resumen

| # | Tipo | Pregunta | Resultado |
|---|---|---|---|
| 1 | directa | Valor multa tipo 1 | Acierto (Art. 180 en 1.º, 0.734) |
| 2 | directa | Descuento por pronto pago | Acierto con ruido |
| 3 | directa | Qué es la amonestación | Acierto (Art. 174 en 1.º, 0.735) |
| 4 | multi-fragmento | Alcohol en un parque: medidas y multa | **Fallo parcial** |
| 5 | multi-fragmento | Consecuencias de no pagar multas | Acierto (Arts. 182 y 183) |
| 6 | multi-fragmento | Cambiar multa por actividad pedagógica | Parcial |
| 7 | sin respuesta | Años de prisión por homicidio | Acierto (no inventa) |
| 8 | sin respuesta | Multa tipo 2 en pesos de 2026 | Acierto (4 smdlv; dice que falta el valor en pesos) |
| 9 | sin respuesta | Capital de Australia | Acierto (cortada por umbral) |

6 aciertos, 2 parciales, 1 fallo parcial. En las 3 preguntas sin respuesta el sistema no inventó.

## Aciertos

- **Directas:** cuando la respuesta vive en un solo artículo, el fragmento correcto queda en 1.º lugar con similitud 0.73–0.76. Que cada fragmento lleve el encabezado "ARTÍCULO N. Título" ayuda: el embedding "sabe" de qué artículo es.
- **Multi-fragmento (Q5):** la pregunta es general y pide dos artículos contiguos (182 y 183); ambos entran al top-5 y la respuesta ordena los plazos (1 mes, 90 días, 6 meses).
- **Honestidad:** en Q4 y Q8 el modelo dijo explícitamente qué información falta en lugar de inventarla; el prompt (regla 3) funciona.

## Caso de fallo: Q4 (alcohol en un parque)

**Qué pasó.** Respondió correctamente que consumir alcohol en parques es un comportamiento del Art. 140 num. 7, pero **no dijo qué medida ni qué tipo de multa** corresponde, y lo admitió. Además citó el Art. 33 "literal c" como si tratara del alcohol, mezclando la nota de inexequibilidad (C-253 de 2019) que pertenece a otro numeral.

**Por qué.** Se verificó con k = 5 y k = 10: el fragmento con la fila de la tabla (`Numeral 7 Multa General tipo 2; Destrucción de bien. Participación en programa...`) **nunca se recupera**. La causa es de diseño, no del LLM:
1. La tabla de medidas está al final del Art. 140, en otro fragmento que el texto del numeral 7.
2. Esa fila solo dice "Numeral 7 ... Multa tipo 2": no contiene las palabras "alcohol" ni "parque", así que su vector no se parece a la pregunta. El prefijo del artículo no basta.
3. El top-5 se llena con artículos que sí hablan de alcohol (Art. 33, 59, 103) pero que no son la respuesta. Recuperar por similitud semántica no equivale a recuperar lo necesario.

**Cómo se mejoraría.**
- Al fragmentar tablas, reescribir cada fila uniéndola con el texto del comportamiento que sanciona ("Numeral 7 — Consumir bebidas alcohólicas...: Multa tipo 2; ...").
- Búsqueda híbrida (BM25 + vectores) o *reranking* con un modelo.
- Subir k no basta (a k = 10 tampoco aparece).

## Otros hallazgos

- **Ruido en Q2.** El top-5 incluyó fragmentos poco relevantes (Art. 185C, 223A) y el LLM los usó para añadir un descuento transitorio que no se preguntó. Más contexto no siempre mejora la respuesta.
- **Duplicados del mismo artículo.** En varias preguntas 3–4 de los 5 fragmentos son del Art. 180 (el artículo largo se subdivide), lo que reduce la diversidad. Una técnica como MMR lo mitigaría.
- **Q6 parcial.** Se recuperó el Art. 175 (6 horas) pero no el párrafo exacto del Art. 180 con el plazo de 5 días hábiles para conmutar multas tipo 1 y 2.

## Calibración del umbral de similitud

Con el umbral inicial (0.45) nunca se cortó nada: las preguntas fuera de tema obtuvieron 0.517–0.585 y llegaron al LLM, que igualmente respondió "no encontré". Las preguntas relevantes obtuvieron 1.º lugar entre 0.687 y 0.756. Se fijó **0.62**, en el hueco entre ambos grupos: ahorra llamadas a la API y evita que el LLM vea contexto irrelevante. Límite: con muestras tan pequeñas el umbral es heurístico, y una pregunta relevante pero muy corta podría quedar por debajo.

## Limitaciones del sistema y de RAG que se observaron

1. **Subrayado perdido:** el PDF marca con subrayado las expresiones declaradas inexequibles, pero ese formato no sobrevive a la extracción de texto; el sistema no sabe qué palabras exactas siguen vigentes.
2. **Tablas aplanadas** y separadas del texto que explican (Q4).
3. **Recuperación ≠ relevancia:** el vector mide parecido de tema, no "contiene la respuesta".
4. **Disponibilidad de la API gratuita:** `gemini-2.5-flash` ya no se ofrece a cuentas nuevas y los modelos de 3.x dieron 503 por demanda; por eso la generación prueba una lista de modelos en orden (`GEN_MODEL`) y los reintentos usan espera exponencial. Los límites 429 de embeddings se manejan con lotes de 20, pausa de 8 s y guardado por lote.
