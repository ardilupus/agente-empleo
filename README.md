# Agente orquestador de búsqueda de empleo

Bot en Python que revisa LinkedIn (público y con sesión), Elempleo, Magneto y Computrabajo en intervalos aleatorios, filtra las ofertas por palabras clave en español e inglés, las compara con la hoja de vida usando IA local y envía cada una por Telegram con su puntaje de coincidencia. Cada perfil (datos e innovación) tiene su propio bot.

## Versión actual: v6

**Búsqueda y filtro**
- Scraping de 5 fuentes con Selenium y BeautifulSoup, en intervalos aleatorios.
- Filtro por palabras clave y puntaje por título.
- Deduplicación por mes (título, empresa y mes).

**Base de datos (MongoDB)**
- Base `agente_empleo`, colección `ofertas`: todas las ofertas con portal, perfil, título, empresa, enlace, salario, descripción, puntajes y estado.
- Colección `ofertas_match`: copia de las ofertas con match de 80% o más.
- La primera vez migra el historial del TXT a Mongo. Si Mongo no está encendido, el bot sigue funcionando solo con el TXT.

**Salario**
- Se lee de la tarjeta de la oferta y de la descripción completa.
- Por debajo de `SALARIO_MINIMO` (4.500.000 COP) la oferta se guarda en Mongo pero no se envía (perfil datos). "A convenir" o sin salario: se envía.

**Match con la hoja de vida (perfil datos)**
1. Descarga la descripción completa de cada oferta.
2. Embedding local (`qwen3-embedding:4b` en Ollama) y similitud con la hoja de vida `.md` más reciente de la carpeta `perfiles/`.
3. Si la similitud es de 50% o más, un LLM local (`gemma4:12b`) evalúa requisito por requisito y da un puntaje de 0 a 100 en JSON.
4. Telegram muestra `🧠 Embedding: X % · 🤖 LLM: Y %`; con 80% o más, `✅ MATCH DE ACUERDO A MI PERFIL`, lo que cumple y lo que falta.
- La evaluación corre en un hilo aparte, así que no frena la búsqueda. El LLM corre en CPU (`num_gpu: 0`) por compatibilidad con GPU AMD.

**Estados en Mongo:** `historico`, `salario_bajo`, `descartada_embedding`, `evaluada`, `match`, `sin_evaluar`.

## Cómo usarlo

1. `python -m pip install -r requirements.txt`
2. Instala [Ollama](https://ollama.com/download) y descarga los modelos:
   ```
   ollama pull qwen3-embedding:4b
   ollama pull gemma4:12b
   ```
3. Enciende MongoDB (servicio local en `mongodb://localhost:27017`).
4. Copia `.env.example` como `.env` y escribe tus tokens y chat IDs de Telegram (los creas con @BotFather).
5. Pon tu hoja de vida en Markdown dentro de `perfiles/` (no se sube al repositorio).
6. `python agente_empleo.py`

El archivo `.env`, `ofertas_enviadas.txt` y la carpeta `perfiles/` no se suben al repositorio.

## Pendiente (v7)

- Carpeta por vacante con match: `analisis.md`, hoja de vida ajustada a la oferta (`.docx`) y carta de presentación (`.docx`), generadas con el LLM local y sin inventar experiencia.
- Ruta de esa carpeta en el mensaje de Telegram (`📁 Perfil ajustado`).
- Ajustar los selectores de descripción por portal según las pruebas.
- Calibrar los umbrales de 50% (embedding) y 80% (LLM) con ofertas reales.
- Perfil de innovación con su propia hoja de vida, búsquedas en todos los portales y cargos directivos en el filtro.
- Estado de la postulación (postulé, entrevista, descartada) desde Telegram.

Autor: Andrés Ardila · [ardilupus.github.io](https://ardilupus.github.io)
