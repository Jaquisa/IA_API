# RAG con PostgreSQL + pgvector + Gemini

Sistema RAG que responde en lenguaje natural sobre un corpus propio, citando los fragmentos fuente.
**Tematica:** Codigo de Policia (Ley 1801 de 2016, Codigo Nacional de Seguridad y Convivencia Ciudadana) · **Integrantes:** Javier Quintero Santa + _(max. 3)_

**Corpus:** `data/ley_1801_2016.pdf` — texto compilado de la Ley 1801 de 2016 (versión del Gestor Normativo de Función Pública, publicada por la Policía Nacional: https://www.policia.gov.co/sites/default/files/2025-07/Ley_1801_de_2016_0.pdf). 82 páginas, 243 artículos, documento público. Incluye notas de modificaciones (Ley 2000 de 2019, Ley 2197 de 2022...) y de sentencias de la Corte Constitucional.

## Levantar todo con un comando

1. El documento ya está en `data/` (se pueden agregar más PDF/HTML/TXT públicos).
2. Copia `.env.example` a `.env` y pon tu `GEMINI_API_KEY` (gratis en https://aistudio.google.com/apikey).
3. Ejecuta:

```
docker compose up --build
```

Esto levanta PostgreSQL+pgvector, ingiere los documentos (idempotente: no reingiere lo ya cargado) y abre la interfaz en http://localhost:8501.

Extras: `docker compose exec app python -m rag.cli "tu pregunta"` y `docker compose exec app python -m rag.evaluate` (genera `eval/results.md`).

## Arquitectura

```
documento -> limpieza -> chunking -> embeddings (gemini-embedding-2, 768d)
          -> PostgreSQL (texto + doc + articulo + pagina + vector)      [INGESTA]

pregunta -> embedding -> pgvector top-k (coseno, HNSW) -> prompt (pregunta + fragmentos)
         -> Gemini (gemini-3.5-flash, respaldo gemini-3.1-flash-lite) -> respuesta con citas [n]      [CONSULTA]
```

| Archivo | Rol |
|---|---|
| `rag/ingest.py` | lectura, limpieza, chunking, carga |
| `rag/db.py` | conexion, esquema, indice HNSW |
| `rag/gemini.py` | embeddings y generacion con lotes + reintento exponencial |
| `rag/pipeline.py` | consulta SQL de similitud, prompt, umbral |
| `rag/app.py` | interfaz Streamlit (muestra fragmentos y similitud) |
| `rag/evaluate.py` | corre `eval/questions.json` |

## Decisiones de diseno (para sustentar)

- **Limpieza.** Se elimina el encabezado/pie que Función Pública repite en cada página ("Departamento Administrativo de la Función Pública / Ley 1801 de 2016 N EVA - Gestor Normativo"), se normaliza Unicode NFKC (el PDF trae ligaduras: "ﬁ" → "fi", que de otro modo rompen palabras como "modiﬁcado") y se compactan espacios.
- **Chunking por artículo.** En una ley la unidad de significado es el artículo, y los artículos cruzan páginas; por eso se une todo el texto y se corta en cada `ARTÍCULO N.` (se detectan los 243). Cada fragmento guarda como metadatos el **artículo** y la **página** donde empieza, para citar "Art. 180, pág. 65".
- **Tamaño 1000 caracteres (~150-200 palabras) y solapamiento 150 (15%).** La mayoría de artículos cabe entero en un fragmento. Los largos (p. ej. el Art. 140, ~5.000 caracteres, con lista de 14 comportamientos y una tabla de multas) se subdividen: un fragmento más grande mezclaría muchos numerales y diluiría el vector; uno más pequeño (<400) separaría el numeral de su contexto. El solapamiento evita que un numeral quede partido justo en el corte, y siempre empieza en inicio de línea. Cada sub-fragmento lleva como prefijo el encabezado del artículo, para que su embedding "sepa" de qué artículo es. Resultado: **575 fragmentos**, máximo ~1.150 caracteres.
- **Enriquecimiento de tablas.** Muchos artículos terminan con una tabla "Numeral N → medida correctiva" que no dice qué comportamiento sanciona (solo el número), por lo que su vector no se parece a ninguna pregunta. `enrich_tables()` reescribe cada fila anteponiendo el texto del numeral N del mismo artículo (`Numeral 7 [Consumir bebidas alcohólicas ... parques ...] -> MEDIDA CORRECTIVA: Multa tipo 2; ...`). Es lo que corrigió la pregunta del alcohol en el parque (ver `docs/ANALISIS.md`).
- **Modelo de embeddings: `gemini-embedding-2`** (768d, coseno). Se envía **cada texto como su propio `Content`**; con una lista de strings este modelo devuelve un solo vector.
- **Distancia coseno (`<=>`).** El significado semantico se codifica en la *direccion* del vector, no en su magnitud; el modelo esta entrenado para comparar por coseno. Como normalizamos los vectores (necesario al reducir a 768 dimensiones), coseno e producto interno dan el mismo ranking; elegimos coseno por ser interpretable (similitud = 1 - distancia, entre 0 y 1 en la practica). L2 tambien coincidiria con vectores normalizados.
- **Indice HNSW (`m=16, ef_construction=64`, `ef_search=100`).** Es busqueda aproximada (ANN): grafo navegable de multiples capas, buen recall y baja latencia, y no necesita datos de entrenamiento (IVFFlat requiere crear el indice despues de tener datos para formar centroides). Con un corpus pequeno la busqueda exacta tambien seria viable; HNSW se usa para mostrar la tecnica y porque escala. El indice debe usar el mismo operador (`vector_cosine_ops`) que la consulta.
- **Embeddings con `task_type`:** `RETRIEVAL_DOCUMENT` para fragmentos y `RETRIEVAL_QUERY` para preguntas (optimiza la asimetria pregunta/respuesta).
- **Prompt:** instruccion de responder solo con el contexto, citar `[n]`, y decir explicitamente "No encontre esa informacion" si falta. Temperatura 0.1. Ademas hay un **umbral de similitud** (`MIN_SIMILARITY`) que evita llamar al LLM cuando nada es relevante; calibrado en 0.65 con las similitudes medidas (gemini-embedding-2): fuera de tema 0.50-0.60, relevantes 0.70-0.80. Al cambiar de modelo de embeddings hay que recalibrarlo.
- **Cuota diaria de embeddings (importante):** la capa gratuita permite **1000 solicitudes de embeddings por dia y por modelo**, y cada fragmento y cada pregunta cuenta como una (agrupar en lotes no reduce el conteo). Una ingesta completa gasta ~575; el resto alcanza para ~400 preguntas. Evitar reingerir el corpus varias veces el mismo dia. La ingesta es **retomable**: si la cuota se agota, al relanzar (`docker compose up -d`) continua desde el ultimo fragmento guardado. Si se llega al limite se ve `429 ... Embed content requests per day limit exceeded`.
- **Limites de la capa gratuita:** embeddings en lotes de 20 con pausa de 8 s y guardado por lote (la ingesta se retoma si se interrumpe), backoff exponencial ante 429/5xx/errores de red, y lista de modelos de generacion con respaldo cuando uno responde 503.

## Privacidad

La API key vive en `.env` (en `.gitignore`, nunca se sube). En la capa gratuita de Gemini los datos enviados pueden usarse para mejorar productos de Google (verificar los terminos vigentes): **solo documentos publicos**.

## Evaluacion

`eval/questions.json` tiene 9 preguntas con su respuesta esperada verificada contra el PDF: 3 directas, 3 multi-fragmento y 3 sin respuesta. Ejecutar `docker compose exec app python -m rag.evaluate` y completar a mano el veredicto de cada una en `eval/results.md`.

**Resultado: 8 aciertos y 1 parcial (la primera version, sin enriquecer tablas, tenia 6 aciertos, 2 parciales y 1 fallo).** Análisis completo en [`docs/ANALISIS.md`](docs/ANALISIS.md).

### Limitaciones conocidas (casos de fallo para analizar)

1. **Expresiones inexequibles invisibles.** El PDF dice "(Expresiones subrayadas, declaradas INEXEQUIBLES ... C-253 de 2019)", pero al extraer el texto **el subrayado se pierde**: el sistema no puede saber qué palabras exactas del Art. 140 num. 7 (alcohol en espacio público) ya no están vigentes. El prompt pide advertirlo, pero la información no está en el texto.
2. **Preguntas con dos temas (multi-salto).** "¿Qué medidas aplican al alcohol en un parque y cuánto es la multa en salarios mínimos?" recupera bien el Art. 140 pero no el Art. 180 (valor de las multas), ni siquiera con k = 10: una sola búsqueda vectorial queda dominada por el tema principal. Mejora posible: descomponer la pregunta en sub-preguntas o búsqueda híbrida. (Las filas de las tablas de medidas sí se enriquecen con el texto del comportamiento: ver `enrich_tables()`.)
3. **Tablas aplanadas.** Las tablas del PDF se extraen como texto lineal y se reconstruyen por filas; el formato original se pierde.
4. **Datos externos.** Preguntas como "¿cuántos pesos es la multa?" requieren el salario mínimo del año, que no está en la ley: el LLM podría inventarlo.


