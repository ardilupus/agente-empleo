# Agente orquestador de búsqueda de empleo

Bot en Python que revisa LinkedIn (público y con sesión), Elempleo, Magneto y Computrabajo en intervalos aleatorios, filtra las ofertas por palabras clave en español e inglés, las compara con la hoja de vida usando IA local y envía cada una por Telegram con su puntaje de coincidencia. Cada perfil (datos e innovación) tiene su propio bot.

## Versión actual: v6.2

**Búsqueda**
- LinkedIn (público y con sesión), Elempleo, Magneto y Computrabajo con Selenium y BeautifulSoup.
- Espera de 10 segundos entre búsquedas de LinkedIn (no quitarla: evita bloqueos).
- Dos listas de búsqueda ordenadas por prioridad, una por perfil, con rotación: vuelta impar = todas las del perfil innovación + la mitad de arriba del perfil datos; vuelta par = todas las del perfil datos + la mitad de arriba del perfil innovación.

**Dos perfiles, cada uno con su score**
- **Datos:** base 3 + grupos de palabras (Python, SQL, ETL, visualización, IA/LLM, Machine Learning, cloud, estadística…). Pasa con 5 o más.
- **Innovación:** área (innovación, transformación digital, producto, nuevos negocios, estrategia, IA…) + nivel (director, gerente, jefe, líder…) − 8 si el cargo no encaja (practicante, analista, ventas, docente…). Pasa con 6 o más.
- Todo se compara en minúsculas, sin tildes y por palabra completa.

**Envío por Telegram**
- Datos → bot del perfil datos. Innovación → bot del perfil innovación + copia a un bot de seguimiento. Si la oferta es de los dos perfiles, llega a ambos.
- Salario mínimo por perfil (5.000.000 datos, 8.000.000 innovación): si la oferta trae un salario menor, se guarda en Mongo y no se envía.

**Match con la hoja de vida (Ollama, local)**
1. Descarga la descripción completa de la oferta.
2. Embedding (`qwen3-embedding:4b`) contra la hoja de vida `.md` del perfil.
3. Desde 50 %, un LLM (`gemma4:12b`, en CPU) evalúa requisito por requisito y da un puntaje en JSON.
4. Telegram muestra `🧠 Embedding: X % · 🤖 LLM: Y %`; con 80 % o más, `✅ MATCH`, lo que cumple y lo que falta.
- Una cola y un hilo por perfil, para que un perfil no espere al otro.

**MongoDB:** base `agente_empleo`, colecciones `ofertas` (todas) y `ofertas_match`. Si Mongo no está encendido al arrancar, el bot sigue solo con el TXT (hay que reiniciarlo después de abrir Mongo).

## Cómo usarlo

1. `python -m pip install -r requirements.txt`
2. Instala [Ollama](https://ollama.com/download) y descarga los modelos:
   ```
   ollama pull qwen3-embedding:4b
   ollama pull gemma4:12b
   ```
3. Enciende MongoDB (servicio local en `mongodb://localhost:27017`).
4. Copia `.env.example` como `.env` y escribe tus tokens y chat IDs de Telegram (los creas con @BotFather).
5. Pon las hojas de vida en Markdown dentro de `perfiles/` con los nombres de `PERFIL_DATOS_PATRON` y `PERFIL_INNOVACION_PATRON` (no se suben al repositorio).
6. `python agente_empleo.py`

El archivo `.env`, `ofertas_enviadas.txt` y la carpeta `perfiles/` no se suben al repositorio.

## Pendiente (v7)

- Carpeta por vacante con match: `analisis.md`, hoja de vida ajustada a la oferta (`.docx`) y carta de presentación (`.docx`), generadas con el LLM local y sin inventar experiencia.
- Ruta de esa carpeta en el mensaje de Telegram (`📁 Perfil ajustado`).
- Ajustar los selectores de descripción por portal según las pruebas.
- Calibrar los umbrales de 50% (embedding) y 80% (LLM) con ofertas reales.
- Búsquedas del perfil innovación también en Elempleo, Magneto y Computrabajo.
- Reconexión automática a Mongo y Ollama si se abren después de arrancar el bot.
- Estado de la postulación (postulé, entrevista, descartada) desde Telegram.

Autor: Andrés Ardila · [ardilupus.github.io](https://ardilupus.github.io)
