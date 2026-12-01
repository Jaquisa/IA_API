# Guion del video (8-15 min)

## Parte 1 — Teoria (~5-6 min)
1. **Problema (1 min):** los LLM alucinan, su conocimiento tiene fecha de corte, no conocen documentos privados/nuevos. RAG = darles el contexto correcto en el prompt, sin reentrenar.
2. **Embeddings (1,5 min):** texto -> vector denso (768d) donde textos semanticamente cercanos quedan cerca. Viene de Transformers (atencion, representaciones contextuales). Similitud: coseno = (a·b)/(|a||b|); con vectores normalizados = producto interno; relacion con L2. Conexion con la asignatura: representacion del conocimiento (de simbolica/logica a distribuida) y redes neuronales.
3. **Pipeline (1 min):** ingesta (limpiar, chunking con tamano y overlap, embed, guardar) y consulta (embed pregunta, top-k, prompt aumentado, generacion con citas).
4. **Como busca pgvector (1,5 min):** busqueda exacta = recorrer todo (O(n)); ANN: HNSW (grafo por capas, recall vs `ef_search`) vs IVFFlat (clusters, `lists`/`probes`). Es un problema de busqueda: exacta vs heuristica aproximada (conexion con busqueda informada).
5. **Limitaciones (1 min):** si el retrieval falla, el LLM falla; chunking que parte ideas; preguntas multi-salto; ambiguedad lexica; el LLM puede ignorar el contexto; limite de ventana; privacidad en capa gratuita; costo/latencia.

## Parte 2 — Sustentacion en vivo (~6-8 min)
1. `docker compose up --build`; mostrar contenedores (`docker ps`) y la tabla en psql: `docker compose exec db psql -U rag -c "\d chunks"` y `SELECT article, page, left(content,80) FROM chunks WHERE article='180';`.
2. Mostrar la ingesta (logs: fragmentos, lotes, reintentos si hay 429).
3. Mostrar el codigo clave: la consulta SQL `ORDER BY embedding <=> ...` y `build_prompt`. Explicar chunk/overlap, coseno, HNSW, umbral.
4. Preguntas en vivo (Código de Policía):
   - Directa: "¿Cuánto vale una multa general tipo 1?" → 2 smdlv, Art. 180.
   - Multi-fragmento: "Si alguien consume alcohol en un parque, ¿qué medidas le aplican y cuánto es la multa?" → mostrar que necesita 3 fragmentos: Art. 140 num. 7, la tabla del parágrafo 2 (Multa tipo 2) y Art. 180 (tipo 2 = 4 smdlv). Probar con top-k = 3 y con top-k = 8 en la barra lateral.
   - Sin respuesta: "¿Cuántos años de prisión tiene el homicidio?" → debe decir que no está (es Código Penal).
5. **Caso de fallo (obligatorio), candidatos:**
   - Art. 140 num. 7: el PDF dice "expresiones subrayadas declaradas INEXEQUIBLES (C-253 de 2019)" pero el subrayado se pierde al extraer el texto → el sistema no puede saber qué parte ya no rige. Es una limitación de la *ingesta*, no del LLM.
   - "¿Cuántos pesos es una multa tipo 2 en 2026?" → el dato (salario mínimo) no está en el corpus; ver si el LLM inventa la cifra.
   - Pregunta multi-fragmento con top-k bajo: la tabla de multas no se recupera y la respuesta queda incompleta.
   Analizar: ¿fragmento correcto no recuperado? ¿chunk partido? ¿LLM ignoró el contexto? Mejoras: subir k, reranking, búsqueda híbrida (BM25 + vectores), guardar tablas como metadatos estructurados, extraer el formato (subrayado) del PDF.
6. Resumen de `eval/results.md`: aciertos/errores.

## Checklist de entrega
- [ ] Registrar grupo y tematica en la planilla (hasta mar 24 nov 23:59)
- [ ] Video en YouTube + enlace en la planilla (hasta mar 1 dic 23:59)
- [ ] Repositorio GitHub con README; `.env` NO subido
- [ ] Comentario academico a 2 videos de otros grupos
