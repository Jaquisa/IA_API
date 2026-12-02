# Guion del video — RAG sobre el Código de Policía (Ley 1801 de 2016)

**Duración objetivo: 12–13 min** (mínimo 8, máximo 15). **Tres voces:** A = teoría, B = código, C = demo (reparten como quieran; los nombres son sugerencia).
Todo lo que está entre comillas es texto sugerido: léanlo con sus palabras, no de corrido.

## Preparación (antes de grabar)

- [ ] Docker Desktop abierto, contenedores arriba y **575 fragmentos** cargados (`docker compose exec db psql -U rag -tc "select count(*) from chunks"`).
- [ ] **Cuota de embeddings:** 1000 solicitudes/día; cada pregunta gasta 1. No reingieran el mismo día. Dejen margen para ~20 preguntas de ensayo y grabación.
- [ ] Ensayar las 4 preguntas de la demo una vez; si Gemini responde 503, el sistema cambia solo de modelo pero tarda unos segundos.
- [ ] Pestañas listas: README en GitHub, `rag/pipeline.py`, `rag/ingest.py`, `eval/results.md`, interfaz en http://localhost:8501, terminal con psql.
- [ ] Zoom del navegador y de la terminal al 125–150 % para que se lea en YouTube. Ocultar la clave (`.env` nunca en pantalla).
- [ ] Subir a YouTube como **no listado** y pegar el enlace en la planilla.

## Línea de tiempo

| Tiempo | Bloque | Voz |
|---|---|---|
| 0:00–0:45 | Intro y objetivo | A |
| 0:45–6:30 | **Parte 1 — Teoría de RAG** | A |
| 6:30–8:00 | Arquitectura y decisiones de diseño | B |
| 8:00–13:00 | **Parte 2 — Sistema funcionando** | C (+B) |
| 13:00–13:45 | Conclusiones | todos |

---

## Intro (0:00–0:45) — A

**Pantalla:** diapositiva con título, integrantes y tema.

> "Somos [nombres]. Construimos un sistema RAG que responde preguntas sobre el Código Nacional de Seguridad y Convivencia Ciudadana, la Ley 1801 de 2016, citando el artículo y la página de donde saca la respuesta. Usa PostgreSQL con pgvector y la API gratuita de Gemini. Primero explicamos la teoría y después mostramos el sistema funcionando, incluido un caso donde falla."

---

## PARTE 1 — Teoría (0:45–6:30) — A

### 1. El problema que resuelve (0:45–1:45)
**Pantalla:** diapositiva con tres íconos: alucinación, conocimiento viejo, documentos privados.

> "Un LLM como Gemini aprende de un corpus enorme y luego queda congelado. Eso trae tres problemas. **Uno:** alucina; si no sabe, igual genera algo que suena convincente. **Dos:** su conocimiento tiene fecha de corte; no sabe lo que cambió después. Nuestra ley, por ejemplo, fue modificada por la Ley 2000 de 2019 y la 2197 de 2022. **Tres:** no conoce documentos privados o específicos de una organización. RAG, Retrieval-Augmented Generation, resuelve esto sin reentrenar el modelo: antes de preguntar, **buscamos** los fragmentos relevantes en nuestros documentos y se los **damos al modelo en el prompt**."

**Ejemplo para decir:** "Si le preguntas a un LLM 'cuánto vale una multa tipo 1', podría inventar un valor en pesos. Con RAG recibe el Art. 180 y responde: 2 salarios mínimos diarios."

### 2. Embeddings y similitud (1:45–3:15)
**Pantalla:** diagrama 2D de puntos: "alcohol en parque" cerca de "consumo en espacio público" y lejos de "capital de Australia".

> "Un embedding convierte un texto en un vector de números, aquí de 768 dimensiones, donde textos con significado parecido quedan cerca. Esos vectores los produce un modelo basado en Transformers: la atención permite que cada palabra se represente según su contexto, así 'banco' de dinero y 'banco' de parque tienen vectores distintos."
>
> "Para medir qué tan parecidos son dos vectores usamos la **similitud coseno**: el coseno del ángulo entre ellos, producto punto dividido por el producto de las normas. Vale 1 si apuntan igual y baja cuando se separan. Usamos coseno porque lo que codifica el significado es la **dirección** del vector, no su largo. Como además normalizamos los vectores, coseno y producto interno dan el mismo ranking."

**Dato real para mostrar:** en nuestras pruebas, una pregunta relevante saca similitud 0.70–0.80 con su artículo, y una fuera de tema (capital de Australia) saca 0.50.

**Conexión con la asignatura:** "En la materia vimos representación del conocimiento simbólica, con reglas y lógica. Los embeddings son la versión **distribuida**: el conocimiento no está en reglas explícitas sino en posiciones de un espacio vectorial aprendido por una red neuronal."

### 3. El pipeline completo (3:15–4:30)
**Pantalla:** diagrama de dos carriles (copiar del README).

> "El pipeline tiene dos fases. **Ingesta, una sola vez:** leemos el PDF, lo limpiamos, lo partimos en fragmentos, calculamos el embedding de cada fragmento y lo guardamos en PostgreSQL junto con su texto, el artículo y la página. **Consulta, en cada pregunta:** convertimos la pregunta en un embedding, buscamos en la base los k fragmentos más cercanos, armamos un prompt con la pregunta y esos fragmentos, y se lo enviamos al modelo generativo, que responde citando."

### 4. Cómo busca pgvector (4:30–5:30)
**Pantalla:** dos mini-diagramas: recorrido lineal vs. grafo HNSW por capas.

> "Buscar el vecino más cercano de forma exacta significa comparar la pregunta contra **todos** los vectores: O(n). Con 509 fragmentos eso es trivial, pero no escala. pgvector ofrece búsqueda **aproximada** con índices. **IVFFlat** agrupa los vectores en clusters y busca solo en los más cercanos; necesita datos para entrenar los centroides. **HNSW** construye un grafo navegable por capas: se entra por una capa gruesa y se desciende acercándose al objetivo. Elegimos HNSW porque da muy buen recall con baja latencia y no requiere entrenamiento. Es un problema de **búsqueda**: cambiamos exactitud garantizada por velocidad, una heurística, como en la búsqueda informada vista en clase."

### 5. Limitaciones de RAG (5:30–6:30)
**Pantalla:** lista con 5 viñetas (se retoma con el caso real en la Parte 2).

> "RAG no es magia. **Primero:** si la búsqueda no trae el fragmento correcto, el modelo no puede responder bien; recuperación no es lo mismo que relevancia. **Segundo:** el fragmentado puede partir una idea. **Tercero:** las preguntas que combinan varios fragmentos son difíciles. **Cuarto:** el modelo puede ignorar el contexto o mezclarlo. **Quinto:** hay costos y límites, y en la capa gratuita los datos pueden usarse para mejorar productos de Google, por eso usamos solo un documento público. Ahora le cedo la palabra a [B] para ver cómo lo construimos."

---

## Arquitectura y decisiones de diseño (6:30–8:00) — B

**Pantalla:** README del repositorio (sección "Decisiones de diseño") y luego `rag/ingest.py`.

> "Cada decisión la justificamos:"

| Decisión | Valor | Por qué (decirlo) |
|---|---|---|
| **Limpieza** | quitar encabezado repetido, normalizar Unicode | "El PDF repite 'Departamento Administrativo de la Función Pública' en cada página y trae ligaduras como 'ﬁ' que rompen palabras." |
| **Chunking** | por **artículo**, máx. 1000 caracteres, solape 150 (15 %) | "En una ley el artículo es la unidad natural. Los largos, como el Art. 140, se subdividen; el solape evita partir un numeral justo en el corte; cada pieza lleva el encabezado del artículo para no perder contexto. Resultado: 575 fragmentos de 243 artículos." |
| **Metadatos** | documento, artículo, página | "Permiten citar 'Art. 180, pág. 65'." |
| **Embeddings** | `gemini-embedding-2`, 768d | "Vectores para recuperación; 768 dimensiones ahorran espacio con poca pérdida. Cambiamos de `embedding-001` a este modelo porque agotamos la cuota diaria del primero (1000 solicitudes/día)." |
| **Métrica** | coseno (`<=>`) | "Dirección, no magnitud; vectores normalizados." |
| **Índice** | HNSW (`m=16`, `ef_construction=64`, `ef_search=100`) | "Aproximado, rápido, sin entrenamiento; el operador del índice debe ser el mismo de la consulta: `vector_cosine_ops`." |
| **top-k** | 5 | "Suficiente contexto sin llenar el prompt de ruido." |
| **Umbral** | 0.65 | "Medimos: fuera de tema 0.50–0.60, relevantes 0.70–0.80. Si ni el mejor fragmento llega a 0.65, ni llamamos al modelo. Al cambiar de modelo hubo que recalibrarlo." |
| **Límites API** | lotes de 20, pausa, backoff exponencial, modelos de respaldo | "La capa gratuita da error 429 y a veces 503; reintentamos con espera 2, 4, 8… segundos y probamos otro modelo." |

**Mostrar en código (30 s):** en `rag/pipeline.py`, la consulta SQL:

```sql
SELECT doc, article, page, content, 1 - (embedding <=> %s) AS sim
FROM chunks ORDER BY embedding <=> %s LIMIT %s
```

> "`<=>` es la distancia coseno; la similitud es uno menos la distancia. El `ORDER BY ... LIMIT` es lo que usa el índice HNSW."

---

## PARTE 2 — Sistema funcionando (8:00–13:00) — C (+B)

### 1. Levantar el sistema (8:00–9:00)
**Pantalla:** terminal.

```powershell
docker compose up --build
```

> "Un solo comando levanta PostgreSQL con pgvector y la aplicación. La ingesta tarda unos cinco minutos por los límites de la capa gratuita, así que ya la tenemos hecha. Les muestro los registros: [mostrar `docker compose logs app` con 'N/575 guardados']. La ingesta es retomable: guarda cada lote."

### 2. La base de datos (9:00–9:45)
```powershell
docker compose exec db psql -U rag -c "\d chunks"
docker compose exec db psql -U rag -c "SELECT article, page, left(content,70) FROM chunks WHERE article='180' LIMIT 3;"
docker compose exec db psql -U rag -tc "SELECT count(*), count(distinct article) FROM chunks"
```

> "Aquí está la tabla: texto, artículo, página y la columna `embedding` de tipo `vector(768)`, con el índice HNSW. 575 fragmentos."

### 3. Preguntas en vivo (9:45–11:45)
**Pantalla:** interfaz en http://localhost:8501. Abrir los fragmentos recuperados en cada pregunta y señalar la similitud.

**a) Directa.** *"¿Cuánto vale una multa general tipo 1?"*
> Esperado: 2 salarios mínimos diarios, Art. 180. "Vean: el Art. 180 quedó primero con 0.72 y la respuesta lo cita."

**b) Combina fragmentos.** *"¿Qué consecuencias tiene no pagar una multa del Código de Policía?"*
> Esperado: intereses al mes, cobro coactivo a los 90 días (Art. 182), restricciones a los 6 meses (Art. 183). "Combina dos artículos; los dos entran al top-5."

**c) Sin respuesta, fuera de tema.** *"¿Cuántos años de prisión tiene el homicidio?"*
> Esperado: "No encontré esa información en los documentos." "No inventa: eso es del Código Penal."

**d) Trampa.** *"¿Cuántos pesos colombianos es una multa tipo 2 en 2026?"*
> Esperado: responde "4 salarios mínimos diarios" y aclara que el valor en pesos no está en la ley. "Podría haber inventado una cifra; dijo qué falta."

*(Opcional si sobra tiempo: pregunta de Australia → "No encontré…" sin siquiera llamar al modelo, porque la similitud 0.50 queda bajo el umbral de 0.65.)*

### 4. Caso de fallo (11:45–13:00) — **obligatorio**
**Pantalla:** la pregunta del alcohol, luego `eval/results.md`.

**Pregunta:** *"Si una persona consume bebidas alcohólicas en un parque, ¿qué medidas correctivas le aplican y cuánto es la multa en salarios mínimos diarios?"*

> "Esta pregunta tiene **dos partes**: las medidas correctivas y cuánto vale la multa en salarios mínimos. El sistema acierta la primera y **falla la segunda**. Responde bien: Multa tipo 2, destrucción de bien y programa pedagógico con remisión a un centro de atención. Pero sobre el valor dice honestamente 'falta esa información'. No inventó nada, pero la respuesta queda incompleta."
>
> "**¿Por qué?** Miremos los fragmentos recuperados: casi todos son del Art. 140 y del Art. 33, que hablan de alcohol. El **Art. 180**, que dice que la multa tipo 2 vale 4 salarios mínimos diarios, **no aparece ni siquiera con k = 10**. La búsqueda vectorial usa **un solo vector** para toda la pregunta, y ese vector queda dominado por el tema principal, el alcohol en el espacio público. La segunda mitad, 'cuánto vale la multa', se diluye. Es el problema de las preguntas **multi-salto**."
>
> "**¿Cómo se arreglaría?** Pedirle al modelo que descomponga la pregunta en sub-preguntas y buscar cada una por separado; o usar búsqueda híbrida con BM25, que sí encuentra el término literal 'salarios mínimos'; o un reranker."

**Antes/después (opcional, 30 s):** "Esta misma pregunta **fallaba peor** en la primera versión: la tabla de medidas nunca se recuperaba, porque la fila decía solo 'Numeral 7, Multa tipo 2', sin la palabra 'alcohol'. Lo corregimos con `enrich_tables()`, que une cada fila con el texto del comportamiento que sanciona. Con eso, el sistema pasó de 6 a 8 aciertos. Aclaramos que cambiamos a la vez el modelo de embeddings, así que no podemos atribuir toda la mejora a las tablas."

**Segundo problema para mencionar (20 s):** "El PDF marca con subrayado las expresiones declaradas inexequibles, pero el subrayado se pierde al extraer el texto; el sistema no puede saber qué palabras ya no rigen. Es una limitación de la ingesta, no del modelo."

---

## Conclusiones (13:00–13:45) — todos

**Pantalla:** tabla resumen de `docs/ANALISIS.md`.

> "Evaluamos con 9 preguntas: 3 directas, 3 que combinan fragmentos y 3 sin respuesta. Resultado: **8 aciertos y 1 parcial**, y en las tres sin respuesta el sistema no inventó. Aprendimos que en RAG la calidad depende más de **qué se recupera** que del modelo generativo, que cómo se fragmenta importa tanto como el índice, y que hay que calibrar el umbral con datos reales. Gracias por ver. El repositorio está en github.com/Jaquisa/IA_API."

---

## Preguntas que el profesor podría hacer (ensayen las respuestas)

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué 1000 caracteres y 150 de solape? | "Un artículo típico cabe entero; los largos se subdividen. Más grande diluye el vector; más chico separa el numeral de su contexto. El 15 % evita cortar ideas en el límite." |
| ¿Por qué coseno y no L2? | "Con vectores normalizados dan el mismo ranking; coseno es más interpretable y es para lo que se entrena el modelo." |
| ¿Por qué HNSW y no IVFFlat o exacta? | "HNSW: buen recall, baja latencia, sin entrenamiento. Con 575 filas la exacta bastaría, pero queríamos mostrar la técnica y que escale." |
| ¿Qué es `ef_search`? | "Cuántos candidatos explora el grafo en la consulta: más alto = más recall y más lento." |
| ¿Cómo evitan alucinaciones? | "Prompt que exige usar solo el contexto, citar y decir 'No encontré' si falta; temperatura 0.1; umbral de similitud que evita llamar al modelo si nada es relevante." |
| ¿Por qué `task_type` distinto en documentos y preguntas? | "Optimiza la asimetría: la pregunta es corta y el fragmento es largo." |
| ¿Qué pasa si el modelo se cae o hay límite? | "Reintentos con espera exponencial, lotes con pausa, modelos de respaldo y la ingesta guarda por lote para retomar." |
| ¿Dónde está la API key? | "En `.env`, ignorado por git; el repo solo trae `.env.example`." |
| ¿Qué mejorarían? | "Unir las filas de tablas con su comportamiento, búsqueda híbrida, reranking, MMR para evitar fragmentos repetidos del mismo artículo." |
| ¿Se pierde privacidad con Gemini gratis? | "Puede usarse para mejorar productos de Google, por eso solo usamos un documento público." |

## Checklist de entrega

- [x] Repositorio en GitHub: https://github.com/Jaquisa/IA_API (`.env` no subido)
- [ ] Agregar a los 3 integrantes en el README
- [ ] Si el repo es privado: agregar al profesor como colaborador
- [ ] Probar un clon limpio: `docker compose up --build`
- [ ] Video en YouTube (no listado) de 8–15 min
- [ ] Enlaces del video y del repositorio en la planilla
- [ ] Comentario académico en los videos de 2 grupos

