# Agente orquestador de búsqueda de empleo

Agente en Python que revisa LinkedIn (público y con sesión), Elempleo, Magneto y Computrabajo, filtra las ofertas por perfil, las compara con la hoja de vida usando IA local (LangChain + Ollama, sin modelos de pago), guarda todo en MongoDB y avisa por Telegram. Cada perfil (datos e innovación) tiene su propio bot.

## Versión actual: v7.8

**Búsqueda**
- LinkedIn (público y con sesión), Elempleo, Magneto y Computrabajo con Selenium y BeautifulSoup.
- Espera de 10 segundos entre búsquedas de LinkedIn (no quitarla: evita bloqueos).
- Dos listas de búsqueda por prioridad, una por perfil, con rotación entre vueltas.

**Dos perfiles, cada uno con su score**
- **Datos:** base 3 + grupos de palabras (Python, SQL, ETL, visualización, IA/LLM, Machine Learning, cloud, estadística…). Pasa con 5 o más. Excluye aprendiz, auxiliar, practicante, pasante, intern, trainee y SENA.
- **Innovación:** área + nivel del cargo, con castigo si el cargo no encaja. Pasa con 6 o más.
- Salario mínimo por perfil (5.500.000 datos, 8.000.000 innovación), no obligatorio: si la oferta trae un salario menor, se guarda en Mongo y no se envía.

**Match con la hoja de vida (Ollama local, en la GPU)**
1. Descarga la descripción completa de la oferta.
2. Embedding (`qwen3-embedding:4b`) contra la hoja de vida `.md` del perfil.
3. Desde 50 %, el LLM (`qwen3:8b`) evalúa requisito por requisito con salida estructurada y un **semáforo**: 🟢 cumple · 🟡 lo tiene pero no está explícito · 🔴 falta. El puntaje se calcula al final, a partir del semáforo.
4. Con 80 % o más (perfil datos): un solo mensaje de Telegram con la carpeta de la vacante, que trae la hoja de vida completa ajustada (Word, español o inglés según la oferta) y la carta de presentación.
- Una cola y un hilo por perfil, para que un perfil no espere al otro.

**MongoDB** (`agente_empleo`)
- `ofertas`: **todas** las ofertas scrapeadas, una fila por oferta y perfil. Se guardan apenas se encuentran (`en_cola`) y la misma fila se actualiza cuando el LLM las evalúa.
- `ofertas_match`: solo las de 80 % o más.
- Estados (`estado_match`): `filtrada_titulo`, `salario_bajo`, `en_cola`, `descartada_embedding`, `sin_evaluar`, `evaluada`, `match`.
- Si Mongo se cae, guarda en `pendientes_mongo.jsonl` y reintenta cada 5 minutos. Al arrancar, las ofertas que quedaron `en_cola` vuelven a evaluarse.

**Archivo:** cada día a las 07:00 mueve las carpetas de vacantes de meses vencidos a `CARPETA_ARCHIVO`.

## Cómo usarlo

1. `python -m pip install -r requirements.txt`
2. Instala [Ollama](https://ollama.com/download) y descarga los modelos:
   ```
   ollama pull qwen3-embedding:4b
   ollama pull qwen3:8b
   ```
3. Enciende MongoDB (servicio local en `mongodb://localhost:27017`).
4. Copia `.env.example` como `.env` y escribe tus tokens y chat IDs de Telegram (los creas con @BotFather) y tus carpetas.
5. Pon las hojas de vida en Markdown dentro de `perfiles/` con los nombres de `PERFIL_DATOS_PATRON` y `PERFIL_INNOVACION_PATRON`, y las plantillas Word en `CARPETA_PLANTILLAS`.
6. `python agente_empleo.py`

El archivo `.env`, `ofertas_enviadas.txt`, `pendientes_mongo.jsonl`, las hojas de vida y las carpetas de vacantes no se suben al repositorio.

## Historial

- **v7.8:** `ofertas` guarda todas las ofertas (también las filtradas por título y las que esperan al LLM); recuperación de la cola al arrancar.
- **v7.7:** el puntaje del LLM se calcula después del semáforo y se corrige si no cuadra.
- **v7.6:** semáforo verde / amarillo / rojo.
- **v7.5:** "Cumple" y "Falta" obligatorios en la respuesta del LLM.
- **v7.4:** cambio a `qwen3:8b` en la GPU.
- **v7.1–7.3:** LangChain, carpeta por vacante con hoja de vida ajustada y carta, reconexión a Mongo y Ollama, archivo mensual.
- **v6.2:** dos perfiles con score propio y match con IA local.

## Pendiente

- Leer la descripción de LinkedIn cuando llega vacía (página pública del aviso).
- Conversar por Telegram (aplicar / no me interesa) y aprender de las respuestas.
- Resumen en vivo para la página web.

Autor: Andrés Ardila · [ardilupus.github.io](https://ardilupus.github.io)
