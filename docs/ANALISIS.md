# Análisis de la evaluación

Corpus: Ley 1801 de 2016 (**575 fragmentos**). Embeddings `gemini-embedding-2` (768d), coseno + HNSW, top-k = 5, umbral 0.65.
Detalle pregunta por pregunta, con fragmentos y similitudes: [`eval/results.md`](../eval/results.md).

## Resumen

| # | Tipo | Pregunta | Resultado |
|---|---|---|---|
| 1 | directa | Valor multa tipo 1 | Acierto (Art. 180 en 1.º, 0.719) |
| 2 | directa | Descuento por pronto pago | Acierto |
| 3 | directa | Qué es la amonestación | Acierto (Art. 174 en 1.º, 0.710) |
| 4 | multi-fragmento | Alcohol en un parque: medidas y multa | **Parcial** |
| 5 | multi-fragmento | Consecuencias de no pagar multas | Acierto (Arts. 182 y 183) |
| 6 | multi-fragmento | Cambiar multa por actividad pedagógica | Acierto |
| 7 | sin respuesta | Años de prisión por homicidio | Acierto (cortada por umbral) |
| 8 | sin respuesta | Multa tipo 2 en pesos de 2026 | Acierto (4 smdlv; dice que falta el valor en pesos) |
| 9 | sin respuesta | Capital de Australia | Acierto (cortada por umbral) |

**8 aciertos y 1 parcial.** En las 3 preguntas sin respuesta el sistema no inventó.

### Comparación con la primera versión

La primera versión (`gemini-embedding-001`, 509 fragmentos, tablas sin enriquecer) obtuvo 6 aciertos, 2 parciales y 1 fallo parcial.

| Pregunta | Antes | Ahora |
|---|---|---|
| Q4 alcohol en parque | Fallo parcial: no recuperaba la tabla de medidas y citaba mal el Art. 33 | Parcial: da las medidas correctas; falta el valor de la multa |
| Q6 conmutar multa | Parcial: omitía el plazo de 5 días hábiles | Acierto |
| Q2, Q1, Q3, Q5, Q7–Q9 | Acierto | Acierto |

**Advertencia metodológica:** se cambiaron dos cosas a la vez (enriquecer las tablas y el modelo de embeddings), así que no se puede atribuir la mejora a una sola. Para aislarla habría que reingerir con el modelo anterior más las tablas enriquecidas; no se hizo por el límite diario de la API gratuita.

## Qué se corrigió: tablas separadas de su comportamiento

**Problema original (Q4).** En el Art. 140 la lista de comportamientos y la tabla de medidas están en fragmentos distintos. La fila `Numeral 7 Multa General tipo 2; ...` no contenía las palabras "alcohol" ni "parque", así que su vector no se parecía a la pregunta y **nunca se recuperaba**, ni con k = 10.

**Corrección** (`enrich_tables()` en `rag/ingest.py`). Cada fila se reescribe uniéndola con el texto del comportamiento que sanciona:

```
Numeral 7 [Consumir bebidas alcohólicas, sustancias psicoactivas o prohibidas en estadios,
coliseos, centros deportivos, parques, ...] -> MEDIDA CORRECTIVA: Multa General tipo 2;
Destrucción de bien. Participación en programa comunitario ...
```

Los fragmentos pasaron de 509 a 575. Efecto: la fila del numeral 7 ahora queda en el 1.er lugar para la pregunta del alcohol (similitud 0.798) y la respuesta lista bien las tres medidas.

## Caso de fallo que persiste: Q4 (dos sub-preguntas)

**Qué pasa.** La pregunta pide (a) las medidas y (b) el valor de la multa **en salarios mínimos diarios**. Responde bien (a) y para (b) dice honestamente "falta esa información".

**Por qué.** Se verificó con k = 10: los 10 fragmentos son de los Arts. 140, 33, 34, 39 y 59 (todos sobre alcohol/sustancias). El **Art. 180**, que da el valor de cada tipo de multa, no aparece. La búsqueda vectorial usa **un solo vector** para toda la pregunta y ese vector queda dominado por el tema principal (alcohol en espacio público); la segunda mitad ("cuánto vale la multa tipo 2") queda diluida. Es el problema típico de preguntas **multi-salto**: una sola consulta no recupera evidencia de dos temas distintos.

**Cómo se mejoraría.**
- **Descomposición de la consulta:** pedirle al LLM que separe la pregunta en sub-preguntas ("¿qué medidas aplican al consumo de alcohol en parques?" y "¿cuánto vale la multa tipo 2?"), buscar por separado y unir los fragmentos.
- **Búsqueda híbrida** (BM25 + vectores): "salarios mínimos diarios" es un término literal que BM25 sí encontraría.
- **Reranking** con un modelo.
- Subir k no basta (a k = 10 tampoco aparece el Art. 180).

## Otros hallazgos

- **Ruido por tablas enriquecidas.** En Q1 y Q8 entran fragmentos de las tablas del Art. 146 (que mencionan "Multa tipo 1/2") entre los 5 primeros. No cambiaron la respuesta, pero ocupan lugares del top-5.
- **Duplicados del mismo artículo.** 3–4 de los 5 fragmentos suelen ser del mismo artículo largo (Art. 180, Art. 140), lo que reduce la diversidad. Una técnica como MMR lo mitigaría.
- **Contexto de más.** En Q2 el modelo agrega un descuento transitorio (25 %) que no se preguntó; es correcto pero excede la pregunta.

## Calibración del umbral de similitud

| Grupo | Similitud del mejor fragmento |
|---|---|
| Preguntas relevantes | 0.696 – 0.798 |
| Fuera de tema (Australia) | 0.504 |
| Parecida pero ausente (homicidio) | 0.603 |

Se fijó **0.65**, en el punto medio entre 0.603 y 0.696. Con él, las dos preguntas sin respuesta se cortan **antes** de llamar al LLM (ahorra cuota y evita que vea contexto irrelevante). Con el modelo anterior el valor adecuado era 0.62: al cambiar de modelo hay que **recalibrar**, porque la escala de similitudes cambia. Límite: con 9 preguntas el umbral es heurístico, y una pregunta relevante pero muy corta podría quedar bajo el umbral.

## Limitaciones observadas

1. **Subrayado perdido:** el PDF marca con subrayado las expresiones declaradas inexequibles (p. ej. Art. 140 num. 7, sentencia C-253 de 2019), pero ese formato no sobrevive a la extracción de texto; el sistema no sabe qué palabras exactas siguen vigentes.
2. **Recuperación ≠ relevancia:** el vector mide parecido de tema, no "contiene la respuesta".
3. **Multi-salto:** una sola búsqueda no cubre preguntas con dos temas (Q4).
4. **Disponibilidad y cuota de la API gratuita:** `gemini-2.5-flash` ya no se ofrece a cuentas nuevas y los modelos 3.x dieron 503; por eso la generación prueba una lista de modelos en orden y los reintentos usan espera exponencial. Los embeddings tienen un **límite de 1000 solicitudes por día y por modelo**; al agotarlo con `gemini-embedding-001` se cambió a `gemini-embedding-2`, que tiene cuota propia (y obliga a enviar cada texto como su propio `Content`, porque con una lista de strings devuelve un solo vector).
