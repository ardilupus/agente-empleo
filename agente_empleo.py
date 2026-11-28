# -*- coding: utf-8 -*-
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
#from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import requests
import schedule
import time
import json
import os
from urllib.parse import quote
from datetime import datetime
import random
import time
import threading
import re
import unicodedata

mes_actual = datetime.now().strftime("%Y-%m")
# ===========================
# CONFIG
# ===========================


URL_LINKEDIN = "https://www.linkedin.com/jobs/search/?currentJobId=4413503372&f_TPR=r86400&f_WT=2&geoId=91000011&keywords=data%20analyst&sortBy=DD"         
URL_ELEMPEO = "https://www.elempleo.com/co/ofertas-empleo/trabajo-datos?Salaries=4-45-millones:45-55-millones:55-6-millones:6-8-millones:8-10-millones:10-125-millones:125-15-millones:15-18-millones:18-21-millones:mas-21-millones:salario-confidencial&PublishDate=hoy"
URL_MAGNETO = "https://www.magneto365.com/co/trabajos/buscar/loc-bogota-d.c.-co/datos?order=desc_fecha-publicacion"
URL_INDEED = "https://co.indeed.com/jobs?q=data&l=Bogot%C3%A1%2C+Cundinamarca&sort=date&vjk=1732ecfd9a089776"
URL_MICHEL = "https://www.michaelpage.com.co/jobs/data?sort_by=most_recent"
URL_JOBGETHER = "https://jobs.lever.co/jobgether?location=Colombia&workplaceType=remote&commitment=Full-time"
URL_INFOJOBS = "https://www.infojobs.net/jobsearch/search-results/list.xhtml?keyword=data&searchByType=country&referer=search-filtered&segmentId=&page=1&sortBy=RELEVANCE&onlyForeignCountry=false&countryIds=11&sinceDate=_24_HOURS"
URL_EPAM = "https://careers.epam.com/en/jobs?country=8150000000000001044&search=data%20analyst&seniority=lead,middle%20management,junior,middle&sort_by=relevance"
URL_COMPUTRABAJO = "https://co.computrabajo.com/trabajo-de-datos?pubdate=1&sal=7&by=publicationtime"
URL_MASTERCARD ="https://mastercard.wd1.myworkdayjobs.com/en-US/CorporateCareers?q=data&locations=60e8f8188b901000c330d5992aef0000&locations=5ce3d45a86824dcbb8736efbe3201cb1"
ARCHIVO_OFERTAS = "ofertas_enviadas.txt"

# ===========================
# BÚSQUEDAS LINKEDIN (ES + EN)
# ===========================

BUSQUEDAS_DAYI = [   # perfil innovación (Dayi), de más a menos prioritaria
    "innovación",
    "innovation",
    "transformación digital",
    "digital transformation",
    "gerente de producto",
    "product manager",
    "nuevos negocios",
    "estrategia",
    "product owner",
    "PMO",
    "vigilancia tecnológica",
    "nuevas tecnologías",
]

BUSQUEDAS_ANDY = [   # perfil datos (Andy), de más a menos prioritaria
    "data analyst",
    "analista de datos",
    "business intelligence",
    "business analyst",
    "data analyst AI",
    "data engineer",
    "ingeniero de datos",
    "data visualization",
    "ETL",
    "machine learning",
    "analista de negocio",
    "analista de procesos",
    "process automation",
    "automatización de procesos",
    "mejora continua",
    "continuous improvement",
    "data",
    "NoSQL",
    "MongoDB",
]

BUSQUEDAS_LINKEDIN = BUSQUEDAS_DAYI + BUSQUEDAS_ANDY

# Rotación: vuelta impar = todas las de Dayi + la mitad de arriba de Andy;
#           vuelta par   = todas las de Andy + la mitad de arriba de Dayi.
vuelta_linkedin = 0

def busquedas_de_esta_vuelta():
    global vuelta_linkedin
    vuelta_linkedin += 1
    mitad = lambda lista: lista[:(len(lista) + 1) // 2]
    if vuelta_linkedin % 2 == 1:
        lista = BUSQUEDAS_DAYI + mitad(BUSQUEDAS_ANDY)
    else:
        lista = BUSQUEDAS_ANDY + mitad(BUSQUEDAS_DAYI)
    print(f"🔁 Vuelta {vuelta_linkedin} de LinkedIn: {len(lista)} búsquedas")
    return lista


# ===========================
# KEYWORDS FILTRO FINAL
# ===========================

KEYWORDS = [   # filtro del perfil de Andy (datos): palabra completa, sin tildes, minúsculas
    "data", "datos", "analyst", "analista", "analytics", "analitica",
    "business intelligence", "bi", "business analyst", "analista de negocio",
    "analista funcional", "business systems", "etl", "elt", "pipeline", "pipelines",
    "data engineer", "ingeniero de datos", "data visualization", "visualizacion",
    "dashboard", "dashboards", "reportes", "reporting", "mejora continua", "continuous improvement",
    "operations", "operaciones", "process", "procesos", "automation", "automatizacion",
    "workflow", "low code", "python", "sql", "nosql", "mongodb", "json", "dax",
    "power bi", "tableau", "power automate", "power apps", "powerapps", "power platform",
    "snowflake", "streamlit", "cloud", "aws", "google cloud", "gcp",
    "ia", "ai", "inteligencia artificial", "ia generativa", "generative ai", "genai", "llm", "langchain", "prompt",
    "machine learning", "deep learning", "estadistica", "statistics", "forecasting", "pronostico",
    "treasury", "finance", "financial", "audit",
]

# ===========================
# PERFIL DAYI (innovación): score propio por título
# Todo se compara sin tildes y por palabra completa.
# ===========================

# Área del cargo: suma el puntaje más alto que encuentre
DAYI_AREA = {
    5: ["innovacion", "innovation", "innovador", "transformacion digital", "digital transformation",
        "vigilancia tecnologica", "nuevas tecnologias", "emerging technologies",
        "intraemprendimiento", "intrapreneurship", "corporate venture"],
    4: ["nuevos negocios", "new business", "nuevos productos", "new products", "new product",
        "producto", "productos", "product", "estrategia", "strategy", "estrategico", "strategic",
        "inteligencia artificial", "ia", "ai"],
    3: ["pmo", "programa", "programas", "program", "programs", "portafolio", "portfolio",
        "venture", "ventures", "open innovation",
        "laboratorio", "lab", "transformacion", "transformation", "gestion del cambio", "change management"],
}

# Nivel del cargo: suma el puntaje más alto que encuentre
DAYI_NIVEL = {
    5: ["director", "directora", "head", "vicepresidente", "vp", "chief"],
    4: ["gerente", "manager", "jefe", "subgerente", "subdirector", "subdirectora"],
    2: ["lider", "lead", "coordinador", "coordinadora", "especialista", "specialist", "owner", "pmo", "senior", "sr"],
}

# Cargos que no encajan: restan 8 puntos
DAYI_EXCLUIR = [
    # Niveles que no encajan
    "practicante", "aprendiz", "pasante", "intern", "internship", "trainee",
    "asistente", "assistant", "auxiliar", "analista", "analyst", "junior", "jr",
    # Gerencias que no son su campo
    "gerente general", "general manager", "gerente de cuenta", "gerente de cuentas", "account manager",
    "key account", "gerente de operaciones", "operations manager", "investigacion y desarrollo",
    "gerente de planta", "plant manager", "gerente financiero", "finance manager", "financial manager",
    # Otros que se cuelan
    "docente", "profesor", "teacher", "formador", "universidad", "hseq",
    "ventas", "sales", "comercial", "commercial", "cartera", "logistica", "logistics",
]

# Habilidades del perfil (se usan en la hoja de vida .md de Dayi para el embedding y el LLM)
KEYWORDS_HABILIDADES_DAYI = [
    "nuevos modelos de negocio", "roadmap", "priorización de iniciativas",
    "pilotos y experimentación", "escalamiento de soluciones", "diseño de producto",
    "Design Thinking", "Lean Startup", "SIT", "gestión del cambio", "adopción de IA",
    "cultura de innovación", "liderazgo de equipos multidisciplinarios",
    "gestión de presupuesto", "gestión de proveedores", "alianzas estratégicas",
    "medición de resultados e impacto", "presentación a alta dirección",
]

UMBRAL_SCORE_DAYI = 6            # desde 6 puntos la oferta es del perfil de Dayi
SALARIO_MINIMO_DAYI = 8_000_000  # si la oferta trae salario y es menor, se guarda pero no se envía


def norm(texto):
    """minúsculas y sin tildes"""
    return "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower())
                   if unicodedata.category(c) != "Mn")


def _tiene(t, palabra):
    return re.search(r"(?<![a-z0-9])" + re.escape(palabra) + r"(?![a-z0-9])", t) is not None


def score_dayi(titulo):
    t = norm(titulo)
    area = max([p for p, lista in DAYI_AREA.items() if any(_tiene(t, w) for w in lista)], default=0)
    if area == 0:
        return 0
    nivel = max([p for p, lista in DAYI_NIVEL.items() if any(_tiene(t, w) for w in lista)], default=0)
    castigo = 8 if any(_tiene(t, w) for w in DAYI_EXCLUIR) else 0
    return area + nivel - castigo


def clasificar_oferta(titulo, termino=None):
    """Devuelve (perfiles, score). perfiles puede ser {'datos'}, {'innovacion'} o los dos."""
    perfiles = set()
    s_dayi = score_dayi(titulo)
    if s_dayi >= UMBRAL_SCORE_DAYI:
        perfiles.add("innovacion")
    s_andy = calcular_score(titulo) if pasa_filtro(titulo) else 0
    if s_andy >= 5:
        perfiles.add("datos")
    score = s_andy if "datos" in perfiles else s_dayi
    return perfiles, score

# ===========================
# CHROME DRIVER
# ===========================

options = webdriver.ChromeOptions()


options.add_argument("--start-maximized")
options.add_argument("--log-level=3")
options.add_argument("--disable-webrtc")
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-logging"])
driver = webdriver.Chrome(options=options)

wait = WebDriverWait(driver, 10)
#driver = webdriver.Chrome()

# ===========================
# CHROME DRIVER LOGIN
# ===========================

options_login = webdriver.ChromeOptions()

options_login.add_argument(r"--user-data-dir=C:\selenium_profile")
options_login.add_argument("--start-maximized")
options_login.add_argument("--log-level=3")
options_login.add_argument("--disable-webrtc")
options_login.add_argument("--disable-blink-features=AutomationControlled")

options_login.add_experimental_option(
    "excludeSwitches",
    ["enable-logging"]
)

driver_login = webdriver.Chrome(options=options_login)

wait_login = WebDriverWait(driver_login, 10)

# ===========================
# MEMORIA PERSISTENTE
# ===========================

# ===========================
# MONGO (v6): todas las ofertas enviadas quedan guardadas
# ===========================
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "agente_empleo")
SALARIO_MINIMO = 5_000_000   # por debajo: se guarda en Mongo pero no se envía a tu Telegram (perfil datos)
col_ofertas = col_match = None
try:
    from pymongo import MongoClient
    from pymongo.errors import DuplicateKeyError, BulkWriteError
    _mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    _mongo.admin.command("ping")
    col_ofertas = _mongo[MONGO_DB]["ofertas"]        # todas las ofertas (histórico)
    col_match = _mongo[MONGO_DB]["ofertas_match"]    # solo las de match >= 80 % (v7)
    col_ofertas.create_index("fecha_envio")
    col_ofertas.create_index("estado_match")
    col_ofertas.create_index("perfil")
    print("🍃 Mongo conectado:", MONGO_DB)
except Exception as e:
    print("⚠ Mongo no disponible, sigo solo con el TXT:", e)


def extraer_salario(texto):
    """Devuelve (texto_salario, salario_minimo_en_pesos) o (None, None)."""
    if not texto:
        return None, None
    t = texto.lower()
    m = re.search(r"\$\s?([\d\.,]{5,})(?:\s*(?:a|y|-|–|hasta)\s*\$?\s?([\d\.,]{5,}))?", texto)
    if m:
        bruto = re.sub(r"[\.,]\d{2}$", "", m.group(1))
        valor = int(re.sub(r"[^\d]", "", bruto) or 0)
        if valor >= 500000:
            return m.group(0).strip(), valor
    m = re.search(r"(\d+(?:[\.,]\d+)?)\s*(?:a|y|-|–)?\s*(?:\d+(?:[\.,]\d+)?)?\s*(?:millones|mill\b)", t)
    if m:
        valor = float(m.group(1).replace(",", "."))
        if 0.5 <= valor <= 100:
            return m.group(0).strip(), int(valor * 1_000_000)
    if re.search(r"a convenir|salario confidencial|salario: confidencial|no especificado|salario oculto|por definir", t):
        return "A convenir / confidencial", None
    return None, None


def guardar_en_mongo(clave, mensaje, perfil, datos):
    if col_ofertas is None:
        return
    datos = datos or {}
    doc = {
        "_id": clave if perfil == "datos" else f"dayi|{clave}",
        "version": "v6.2",
        "portal": datos.get("portal"),
        "perfil": perfil,
        "termino": datos.get("termino"),
        "titulo": datos.get("titulo"),
        "empresa": datos.get("empresa"),
        "ubicacion": datos.get("ubicacion"),
        "link": datos.get("link"),
        "score": datos.get("score"),
        "salario_texto": datos.get("salario_texto"),
        "salario_min": datos.get("salario_min"),
        "descripcion": datos.get("descripcion"),
        "emb_score": datos.get("emb_score"),
        "llm_score": datos.get("llm_score"),
        "llm_detalle": datos.get("llm_detalle"),
        "estado_match": datos.get("estado_match", "pendiente"),  # la v7 lo evalúa con embeddings y LLM
        "enviado_telegram": datos.get("enviado_telegram", True),
        "mensaje": mensaje,
        "fecha_envio": datetime.now(),
    }
    try:
        col_ofertas.insert_one(doc)
    except DuplicateKeyError:
        pass
    except Exception as e:
        print("⚠ No se pudo guardar en Mongo:", e)


def migrar_txt_a_mongo():
    """Primera vez: pasa las claves del TXT a Mongo para no reenviar ofertas viejas."""
    if col_ofertas is None or col_ofertas.count_documents({"origen": "txt_v4"}, limit=1):
        return
    docs = [{"_id": c, "origen": "txt_v4", "estado_match": "historico"} for c in ofertas_enviadas if c]
    if not docs:
        return
    try:
        col_ofertas.insert_many(docs, ordered=False)
    except BulkWriteError:
        pass
    print(f"🍃 Migradas {len(docs)} claves del TXT a Mongo")

# ===========================
# MATCH CON EL PERFIL (embeddings + LLM local con Ollama), uno por persona
# ===========================
import glob, queue, math
OLLAMA_EMBED = "qwen3-embedding:4b"
OLLAMA_LLM = "gemma4:12b"
UMBRAL_EMBEDDING = 0.50   # 50 %: desde aquí la oferta pasa al LLM
UMBRAL_LLM = 80           # 80 %: match de acuerdo al perfil
CARPETA_PERFILES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "perfiles")

# Cada perfil lee la hoja de vida .md más reciente que cumpla su patrón dentro de /perfiles
PERFILES_IA = {
    "datos":      {"patron": os.getenv("PERFIL_DATOS_PATRON", "DATOS*.md"), "texto": None, "vector": None,
                   "match": "✅ MATCH DE ACUERDO A MI PERFIL"},
    "innovacion": {"patron": os.getenv("PERFIL_INNOVACION_PATRON", "INNOVACION*.md"), "texto": None, "vector": None,
                   "match": "✅ MATCH DE ACUERDO A TU PERFIL"},
}
COLAS = {p: queue.Queue() for p in PERFILES_IA}
try:
    import ollama
except ImportError:
    ollama = None
    print("⚠ Falta la librería ollama (pip install ollama): las ofertas se envían sin puntaje")

PROMPT_LLM = """Eres un reclutador experto en el área de la oferta. Compara la OFERTA con la HOJA DE VIDA del candidato.
Evalúa solo con lo que está escrito en la hoja de vida; no supongas habilidades que no aparecen.
Una herramienta o experiencia equivalente cuenta a medias (por ejemplo, pide Tableau y tiene Power BI).
Responde SOLO un JSON con este formato:
{"puntaje": <entero de 0 a 100: qué tanto cumple con la oferta tal como está su hoja de vida>,
 "cumple": [<hasta 5 requisitos de la oferta que sí cumple>],
 "falta": [<hasta 3 requisitos que no cumple o no aparecen en la hoja de vida>],
 "salario": "<salario si la oferta lo menciona; si no, vacío>",
 "resumen": "<una frase en español>"}

HOJA DE VIDA:
<<CV>>

OFERTA:
<<OFERTA>>"""


def cargar_perfiles():
    """Lee la hoja de vida .md de cada perfil y calcula su embedding."""
    if ollama is None:
        return
    for nombre, p in PERFILES_IA.items():
        archivos = sorted(glob.glob(os.path.join(CARPETA_PERFILES, p["patron"])), key=os.path.getmtime)
        if not archivos:
            print(f"⚠ Perfil {nombre}: no hay hoja de vida {p['patron']} en", CARPETA_PERFILES)
            continue
        try:
            p["texto"] = open(archivos[-1], encoding="utf-8").read()
            p["vector"] = ollama.embed(model=OLLAMA_EMBED, input=p["texto"]).embeddings[0]
            print(f"🧠 Perfil {nombre} cargado:", os.path.basename(archivos[-1]))
        except Exception as e:
            print(f"⚠ Ollama no responde (perfil {nombre}), se envía sin puntaje:", e)
            p["vector"] = None


def coseno(a, b):
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0


def obtener_descripcion(link):
    """Descarga la página de la oferta y devuelve el texto de la descripción (máx. 6000 caracteres)."""
    if not link:
        return ""
    try:
        r = requests.get(link, timeout=15, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept-Language": "es-CO,es;q=0.9,en;q=0.8"})
        soup = BeautifulSoup(r.text, "html.parser")
        for sel in ["div.show-more-less-html__markup", "div.description__text", "div.box_detail",
                    "div[class*=description]", "section[class*=description]", "article"]:
            el = soup.select_one(sel)
            if el and len(el.get_text(" ", strip=True)) > 200:
                return el.get_text(" ", strip=True)[:6000]
        for t in soup(["script", "style", "nav", "header", "footer"]):
            t.decompose()
        return soup.get_text(" ", strip=True)[:6000]
    except Exception:
        return ""


def evaluar_oferta(datos, perfil):
    """Llena emb_score, llm_score y llm_detalle en datos, contra la hoja de vida del perfil."""
    p = PERFILES_IA[perfil]
    if p["vector"] is None:
        return
    texto = "\n".join(str(datos.get(k) or "") for k in ("titulo", "empresa", "ubicacion", "texto_tarjeta", "descripcion"))
    try:
        v = ollama.embed(model=OLLAMA_EMBED, input=texto).embeddings[0]
        datos["emb_score"] = round(coseno(p["vector"], v), 3)
    except Exception as e:
        print("⚠ Error de embedding:", e)
        return
    if datos["emb_score"] < UMBRAL_EMBEDDING:
        return
    prompt = PROMPT_LLM.replace("<<CV>>", p["texto"]).replace("<<OFERTA>>", texto)
    try:
        r = ollama.chat(model=OLLAMA_LLM, messages=[{"role": "user", "content": prompt}],
                        format="json", think=False, keep_alive="30m",
                        options={"num_gpu": 0, "temperature": 0.2, "repeat_penalty": 1.15, "num_predict": 500})
        det = json.loads(r.message.content)
        datos["llm_score"] = max(0, min(100, int(det.get("puntaje", 0))))
        datos["llm_detalle"] = det
    except Exception as e:
        print("⚠ Error del LLM:", e)


def _enviar(token, chat_id, texto):
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat_id, "text": texto[:4000]}, timeout=20)
    except Exception as e:
        print("⚠ Telegram no respondió:", e)


def procesar_oferta(mensaje, clave, datos, perfil):
    """Evalúa la oferta contra la hoja de vida del perfil, arma el mensaje, lo envía y lo guarda."""
    datos["descripcion"] = obtener_descripcion(datos.get("link"))
    minimo = SALARIO_MINIMO if perfil == "datos" else SALARIO_MINIMO_DAYI
    if not datos.get("salario_min"):
        sal_txt, sal_min = extraer_salario(datos["descripcion"])
        if sal_min:
            datos["salario_texto"], datos["salario_min"] = sal_txt, sal_min
            mensaje += f"\n💰 {sal_txt}"
    if datos.get("salario_min") and datos["salario_min"] < minimo:
        datos["estado_match"], datos["enviado_telegram"] = "salario_bajo", False
        guardar_en_mongo(clave, mensaje, perfil, datos)
        print(f"💸 Salario bajo para {perfil} ({datos.get('salario_texto')}), guardada sin enviar:", clave)
        return

    evaluar_oferta(datos, perfil)
    emb, llm = datos.get("emb_score"), datos.get("llm_score")
    if emb is None:
        cabecera = "🧠 Sin evaluar (Ollama no disponible)"
        datos["estado_match"] = "sin_evaluar"
    elif llm is None:
        cabecera = f"🧠 Embedding: {emb*100:.0f} % · 🤖 LLM: no evaluada"
        datos["estado_match"] = "descartada_embedding" if emb < UMBRAL_EMBEDDING else "sin_evaluar"
    elif llm >= UMBRAL_LLM:
        det = datos.get("llm_detalle") or {}
        cabecera = f"{PERFILES_IA[perfil]['match']}\n🧠 Embedding: {emb*100:.0f} % · 🤖 LLM: {llm} %"
        if det.get("cumple"):
            mensaje += "\n✔ Cumple: " + ", ".join(map(str, det["cumple"]))
        if det.get("falta"):
            mensaje += "\n⚠ Falta: " + ", ".join(map(str, det["falta"]))
        datos["estado_match"] = "match"
    else:
        cabecera = f"🧠 Embedding: {emb*100:.0f} % · 🤖 LLM: {llm} %"
        datos["estado_match"] = "evaluada"
    mensaje = cabecera + "\n" + mensaje

    if perfil == "datos":
        _enviar(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, mensaje)                  # Andy
    else:
        _enviar(TELEGRAM_BOT_TOKEN2, TELEGRAM_CHAT_ID2, mensaje)                # Dayi
        _enviar(TELEGRAM_BOT_TOKEN_2, TELEGRAM_CHAT_ID_2, "👀 Copia del perfil innovación\n" + mensaje)  # copia para Andy

    guardar_en_mongo(clave, mensaje, perfil, datos)
    if datos.get("estado_match") == "match" and col_match is not None:
        _id = clave if perfil == "datos" else f"dayi|{clave}"
        try:
            col_match.replace_one({"_id": _id}, col_ofertas.find_one({"_id": _id}) or {"_id": _id}, upsert=True)
        except Exception as e:
            print("⚠ No se pudo guardar el match:", e)
    print(f"✅ Enviado ({perfil}):", clave, "\n", mensaje, "\n", datetime.now().strftime("%H:%M:%S"), "\n\n")


def trabajador_evaluacion(perfil):
    cola = COLAS[perfil]
    while True:
        item = cola.get()
        try:
            procesar_oferta(*item)
        except Exception as e:
            print("❌ Error procesando oferta:", e)
        finally:
            cola.task_done()

if os.path.exists(ARCHIVO_OFERTAS):
    
    with open(ARCHIVO_OFERTAS, "r", encoding="utf-8") as f:
        ofertas_enviadas = set(f.read().splitlines())
else:
    ofertas_enviadas = set()

migrar_txt_a_mongo()

def guardar_oferta(clave):
    with open(ARCHIVO_OFERTAS, "a", encoding="utf-8") as f:
        f.write(clave + "\n")

# ===========================
# SCORE INTELIGENTE (BASE 3)
# ===========================

# Score de Andy: base 3; cada grupo suma una sola vez si aparece alguna de sus palabras
ANDY_SCORE = [
    (3, ["python"]),
    (3, ["sql"]),
    (3, ["nosql", "mongodb", "mongo"]),
    (3, ["etl", "elt", "pipeline", "pipelines"]),
    (3, ["data", "datos"]),
    (3, ["analytics", "analitica"]),
    (3, ["analyst", "analista"]),
    (3, ["business analyst", "analista de negocio"]),
    (3, ["data engineer", "ingeniero de datos"]),
    (3, ["data visualization", "visualizacion", "dashboard", "dashboards", "tableau", "power bi", "reportes", "reporting", "reportes gerenciales"]),
    (3, ["ia", "ai", "inteligencia artificial", "ia generativa", "generative ai", "genai", "llm", "langchain", "prompt"]),
    (3, ["machine learning", "deep learning"]),
    (3, ["automation", "automatizacion"]),
    (3, ["low code", "lowcode"]),
    (3, ["power apps", "powerapps", "power automate", "power platform"]),
    (2, ["snowflake", "streamlit", "cloud", "aws", "google cloud", "gcp"]),
    (2, ["estadistica", "statistics", "predictivo", "predictive", "forecasting", "pronostico"]),
    (2, ["business"]),
    (2, ["mejora continua", "continuous improvement"]),
    (1, ["process", "procesos"]),
    (1, ["operations", "operaciones"]),
]


def calcular_score(titulo):
    t = norm(titulo)
    return 3 + sum(p for p, palabras in ANDY_SCORE if any(_tiene(t, w) for w in palabras))


def pasa_filtro(titulo):
    t = norm(titulo)
    return any(_tiene(t, k) for k in KEYWORDS)

# ===========================
# TELEGRAM
# ===========================

# ===========================
# CONFIG
# ===========================

# Credenciales: se leen de variables de entorno (archivo .env), nunca del código.
from dotenv import load_dotenv
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "PON_AQUI_EL_TOKEN_DEL_BOT_DE_TELEGRAM_DATOS")        # bot perfil datos
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "PON_AQUI_EL_ID_DE_TELEGRAM_DATOS")

TELEGRAM_BOT_TOKEN_2 = os.getenv("TELEGRAM_BOT_TOKEN_2", "PON_AQUI_EL_TOKEN_DEL_BOT_DE_COPIA")     # copia de lo que llega al perfil innovación
TELEGRAM_CHAT_ID_2 = os.getenv("TELEGRAM_CHAT_ID_2", "PON_AQUI_EL_ID_DE_TELEGRAM_COPIA")

TELEGRAM_BOT_TOKEN2 = os.getenv("TELEGRAM_BOT_TOKEN2", "PON_AQUI_EL_TOKEN_DEL_BOT_DE_TELEGRAM_INNOVACION")      # bot perfil innovación
TELEGRAM_CHAT_ID2 = os.getenv("TELEGRAM_CHAT_ID2", "PON_AQUI_EL_ID_DE_TELEGRAM_INNOVACION")

def enviar_telegram(mensaje, clave, datos=None):
    """datos -> Andy (bot 1). innovacion -> Dayi (bot de ella) + copia a Andy (bot _2). Los dos -> a ambos."""
    if clave in ofertas_enviadas:
        return
    datos = datos or {}
    perfiles, _ = clasificar_oferta(datos.get("titulo") or clave, datos.get("termino"))
    if not perfiles:
        perfiles = {"datos"}

    # 💰 salario si viene en la tarjeta de la oferta
    sal_txt, sal_min = extraer_salario(datos.get("texto_tarjeta", ""))
    datos["salario_texto"], datos["salario_min"] = sal_txt, sal_min
    if sal_txt:
        mensaje += f"\n💰 {sal_txt}"

    # se marca de una vez para no repetirla
    ofertas_enviadas.add(clave)
    guardar_oferta(clave)

    for perfil in sorted(perfiles):
        d = dict(datos)
        d["perfil_score"] = score_dayi(d.get("titulo") or "") if perfil == "innovacion" else d.get("score")
        minimo = SALARIO_MINIMO if perfil == "datos" else SALARIO_MINIMO_DAYI
        if sal_min and sal_min < minimo:
            d["estado_match"], d["enviado_telegram"] = "salario_bajo", False
            guardar_en_mongo(clave, mensaje, perfil, d)
            print(f"💸 Salario bajo para {perfil} ({sal_txt}), guardada sin enviar:", clave)
            continue
        COLAS[perfil].put((mensaje, clave, d, perfil))


# ===========================
# DESCRIPTION LINKEDIN
# ===========================

def obtener_descripcion_linkedin_debug(link):
    try:
        original_window = driver.current_window_handle
        driver.execute_script("window.open('');")
        driver.switch_to.window(driver.window_handles[-1])

        driver.get(link)

        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        

        descripcion = driver.find_element(
            By.CLASS_NAME, "show-more-less-html__markup"
        ).text

        driver.close()
        driver.switch_to.window(original_window)

        return descripcion

    except Exception as e:
        try:
            driver.switch_to.window(original_window)
        except:
            pass
        return f"Error: {str(e)}"

# ===========================
# LINKEDIN MULTI SEARCH
# ===========================
contador_url = 0  # variable global
def buscar_linkedin():
    print("🔎 Buscando en LinkedIn...",datetime.now().strftime("%H:%M:%S"))
    global contador_url
    LIMITE = random.randint(100, 170)

    for termino in busquedas_de_esta_vuelta():
        
        # 🔀 Condicional de cambio de URL
        if contador_url >= LIMITE:
            url = (
                "https://www.linkedin.com/jobs/search?keywords=Data&location=Colombia&geoId=100876405&f_TPR=r86400&f_WT=2&position=1&pageNum=0"
            )
            print("🌐 Usando URL REMOTO")
            contador_url = 0  # 🔁 reinicia
        else:
            # 👉 URL original (Bogotá)

            url = (
                "https://www.linkedin.com/jobs/search?"
                #f"keywords={quote(termino)}&location=Colombia&f_TPR=r86400&origin=JOB_SEARCH_PAGE_JOB_FILTER&sortBy=DD"
                f"keywords={quote(termino)}&location=Bogotá%2C+Distrito+Capital%2C+Colombia&geoId=102361989&trk=public_jobs_jobs-search-bar_search-submit&f_TPR=r86400&origin=JOB_SEARCH_PAGE_JOB_FILTER&sortBy=DD"
            )
        contador_url += 1  # 🔢 suma al final
        driver.get(url)
        #print(driver.page_source)
        time.sleep(10)
            # 🔥 Espera inteligente a que carguen los resultados
        try:
            wait.until(
                EC.presence_of_element_located((By.CLASS_NAME, "base-card"))
            ) # PARA NO LOGEADO

        except:
            #print("⚠ LinkedIn no cargó resultados (posible login o bloqueo)")
            continue

        soup = BeautifulSoup(driver.page_source, "html.parser")
        ofertas = soup.find_all("div", class_="base-card") #PARA NO LOGUEADOS

        for oferta in ofertas[:20]:
            try:
                titulo = oferta.find("h3").text.strip()
                empresa = oferta.find("h4").text.strip()
                link = oferta.find("a")["href"]
                tiempo = oferta.find("time").text.strip() if oferta.find("time") else "Sin tiempo"
                location = oferta.find("span").text.strip() 
                perfiles, score = clasificar_oferta(titulo)
                if not perfiles:
                    continue

                
                clave = f"li-{titulo.lower().strip()}-{empresa.lower().strip()}-{mes_actual}"
                
                mensaje = (
                    f"💼 LinkedIn\n"
                    f"🔎 {termino}\n"
                    f"⭐ Score: {score}/15\n"
                    f"{titulo}\n"
                    f"🏢 {empresa}\n"
                    f"🏢 {location}\n"
                    f"⏱ {tiempo}\n"
                    f"🔗 {link}"
                    
                )

                enviar_telegram(mensaje, clave, {"portal": "LinkedIn", "termino": termino, "titulo": titulo, "empresa": empresa, "ubicacion": location, "link": link, "score": score, "texto_tarjeta": oferta.get_text(" ", strip=True)})

            except:
                continue
                
                
# ===========================
# LinkedIN
# ===========================                
                
def buscar_linkedin_Login():
    print("🔎 Buscando en LinkedIn REMOTO LATAM...",datetime.now().strftime("%H:%M:%S"))
    print("🌐 Usando URL REMOTO LATAM ---")
   
    driver_login.get(URL_LINKEDIN)
    time.sleep(10)
    
    
    
    
# Scroll para cargar lazy load
    for _ in range(30):
        driver_login.execute_script("window.scrollBy(0, 800);")
        time.sleep(0.7)
    time.sleep(3)

    datos = driver_login.execute_script("""
        const resultados = [];
        const vistos = new Set();
        const jobLinks = [...document.querySelectorAll('a[href*="/jobs/view/"]')];

        jobLinks.forEach(a => {
            try {
                const href = a.href || '';
                const match = href.match(/\\/jobs\\/view\\/(\\d+)/);
                if (!match) return;

                const jobId = match[1];
                if (vistos.has(jobId)) return;
                vistos.add(jobId);

                // Tomar solo la primera linea del texto del <a>
                const textoA = (a.innerText || '').trim();
                let titulo = textoA.split('\\n')[0].trim();
                titulo = titulo.replace(/\\s*with verification\\s*/gi, '').trim();
                titulo = titulo.replace(/\\s*empleo verificado\\s*/gi, '').trim();
                if (!titulo || titulo.length < 5) return;

                // Subir hasta contenedor con suficiente texto
                let container = a.parentElement;
                let lineas = [];
                for (let i = 0; i < 20; i++) {
                    if (!container) break;
                    const texto = container.innerText || '';
                    lineas = texto.split('\\n')
                        .map(l => l.trim())
                        .filter(l => l.length > 2);
                    // Necesitamos al menos titulo + empresa + ubicacion
                    if (lineas.length >= 4) break;
                    container = container.parentElement;
                }

                // Filtrar lineas que sean el titulo
                const lineasSinTitulo = lineas.filter(l => 
                    l !== titulo && 
                    !l.toLowerCase().includes(titulo.toLowerCase().substring(0, 25))
                );

                const empresa   = lineasSinTitulo[0] || 'Sin empresa';
                const ubicacion = lineasSinTitulo[1] || 'Sin ubicación';

                // Tiempo — buscar en lineas restantes
                let tiempo = 'Sin tiempo';
                for (const l of lineasSinTitulo) {
                    if (/ago|hour|day|week|month|minute/i.test(l) ||
                        /hace|hora|día|semana|mes|minuto/i.test(l)) {
                        tiempo = l;
                        break;
                    }
                }

                const link = `https://www.linkedin.com/jobs/view/${jobId}/`;
                resultados.push({ jobId, titulo, empresa, ubicacion, tiempo, link });

            } catch(e) {}
        });
        return resultados;
    """)

    if not datos:
        print("❌ No se encontraron ofertas")
        return

    print(f"📦 Ofertas encontradas: {len(datos)}")

    for oferta in datos:
        try:
            titulo    = oferta.get('titulo', '').strip()
            empresa   = oferta.get('empresa', 'Sin empresa').strip()
            ubicacion = oferta.get('ubicacion', 'Sin ubicación').strip()
            tiempo    = oferta.get('tiempo', 'Sin tiempo').strip()
            link      = oferta.get('link', '')

            if not titulo or not link:
                continue

            #print(f"📌 {titulo} | 🏢 {empresa} | 📍 {ubicacion} | ⏱ {tiempo}")

            perfiles, score = clasificar_oferta(titulo)
            if not perfiles:
                continue

            clave = f"lilog-{titulo.lower().strip()}-{empresa.lower().strip()}-{mes_actual}"

            mensaje = (
                f"💼 LinkedIn LOGIN\n"
                f"⭐ Score: {score}/15\n"
                f"{titulo}\n"
                f"🏢 {empresa}\n"
                f"📍 {ubicacion}\n"
                f"⏱ {tiempo}\n"
                f"🔗 {link}"
            )

            enviar_telegram(mensaje, clave, {"portal": "LinkedIn LOGIN", "titulo": titulo, "empresa": empresa, "ubicacion": ubicacion, "link": link, "score": score})

        except Exception as e:
            print("❌ ERROR:", e)
            continue
            
            
            
# ===========================
# ELEMPEO
# ===========================

def buscar_elempleo():
    print("🔎 Buscando en Elempleo...",datetime.now().strftime("%H:%M:%S"))

    driver.get(URL_ELEMPEO)
    time.sleep(10)

    soup = BeautifulSoup(driver.page_source, "html.parser")
    ofertas = soup.find_all("div", class_="result-item")
    #print(f"Ofertas encontradas: {len(ofertas)}")

    for oferta in ofertas[:20]:
        try:
            # Fuente primaria: data-ga4-offerdata
            data_attr = oferta.find("div", class_="js-area-bind")
            if not data_attr:
                continue

            raw = data_attr.get("data-ga4-offerdata", "").strip()

            if raw:
                # Oferta con JSON completo
                data_json = json.loads(raw)
                titulo  = data_json.get("title", "").strip()
                empresa = data_json.get("company", "").strip()
                link    = "https://www.elempleo.com" + data_attr.get("data-url", "")
            else:
                # Fallback: leer atributos del botón compartir
                share_btn = oferta.find(attrs={"data-offer-title": True})
                if not share_btn:
                    continue
                titulo  = share_btn.get("data-offer-title", "").strip()
                link    = share_btn.get("data-offer-url", "").strip()

                # Empresa desde el span visible
                empresa_tag = oferta.find("span", class_="info-company-name")
                empresa = empresa_tag.get_text(strip=True) if empresa_tag else "Confidencial"

            if not titulo:
                continue
            perfiles, score = clasificar_oferta(titulo)
            if not perfiles:
                continue

            clave = f"El-{titulo.lower()}-{empresa.lower()}-{mes_actual}"
            mensaje = (
                f"💼 Elempleo\n"
                f"⭐ Score: {score}/15\n"
                f"{titulo}\n"
                f"🏢 {empresa}\n"
                f"🔗 {link}"
            )
            enviar_telegram(mensaje, clave, {"portal": "Elempleo", "titulo": titulo, "empresa": empresa, "link": link, "score": score, "texto_tarjeta": oferta.get_text(" ", strip=True) + " " + raw})

        except Exception as e:
            print(f"Error procesando oferta: {e}")
            continue

# ===========================
# MAGNETO
# ===========================

def buscar_magneto():
    print("🔎 Buscando en Magneto...",datetime.now().strftime("%H:%M:%S"))

    driver.get(URL_MAGNETO)

    wait = WebDriverWait(driver, 10)

    # Esperar a que carguen las tarjetas de empleo
    ofertas = wait.until(EC.presence_of_all_elements_located(
        (By.TAG_NAME, "a")
    ))

    for oferta in ofertas:
        try:
            titulo = oferta.text.strip()
            link = oferta.get_attribute("href")
            #print("DEBUG:", titulo, link)
            if len(titulo) < 15:
                continue

            perfiles, score = clasificar_oferta(titulo)
            if not perfiles:
                continue

            clave = f"mg-{titulo.lower().strip()}-{mes_actual}"

            mensaje = (
                f"💼 Magneto\n"
                f"⭐ Score: {score}/15\n"
                f"{titulo}\n"
                f"🔗 {link}"
            )

            enviar_telegram(mensaje, clave, {"portal": "Magneto", "titulo": titulo, "link": link, "score": score, "texto_tarjeta": titulo})

        except:
            continue
            
# ===========================
# Computrabajo
# ===========================          
def buscar_computrabajo():
    print("🔎 Buscando en Computrabajo...",datetime.now().strftime("%H:%M:%S"))

    try:
        driver.get(URL_COMPUTRABAJO)
        time.sleep(10)

        # Esperar a que carguen las ofertas
        wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "article"))
        )

        soup = BeautifulSoup(driver.page_source, "html.parser")

        ofertas = soup.find_all("article")

        for oferta in ofertas[:30]:
            try:
                # 🔹 Título y link
                a_tag = oferta.find("a", href=True)
                if not a_tag:
                    continue

                titulo = a_tag.text.strip()
                link = a_tag["href"]

                if not link.startswith("http"):
                    link = "https://co.computrabajo.com" + link

                # 🔹 Empresa (correcto desde el DOM real)
                empresa = "Empresa no visible"

                contenedor_empresa = oferta.find("p", class_="dFlex vm_fx fs16 fc_base mt5")

                if contenedor_empresa:
                    # Caso 1: viene con <a> (empresa real)
                    a_tag = contenedor_empresa.find("a")
                    if a_tag:
                        empresa = a_tag.text.strip()
                    else:
                        # Caso 2: texto plano tipo "Empresa del sector"
                        empresa = contenedor_empresa.get_text(strip=True)

                # 🔹 Validación por keywords
                perfiles, score = clasificar_oferta(titulo)
                if not perfiles:
                    continue

                clave = f"ct-{titulo.lower().strip()}-{empresa.lower().strip()}-{mes_actual}"

                mensaje = (
                    f"💼 Computrabajo\n"
                    f"⭐ Score: {score}/15\n"
                    f"{titulo}\n"
                    f"🏢 {empresa}\n"
                    f"🔗 {link}"
                )

                enviar_telegram(mensaje, clave, {"portal": "Computrabajo", "titulo": titulo, "empresa": empresa, "link": link, "score": score, "texto_tarjeta": oferta.get_text(" ", strip=True)})

            except Exception as e:
                #print("Error en oferta Computrabajo:", e)
                continue

    except Exception as e:
        print("❌ Error general Computrabajo:", e)

# ===========================
# SCHEDULER
# ===========================
print("🚀 JOB HUNTER Agent Orchestator BOT  v6.2 iniciado...")

# ===========================
# LINKEDIN RANDOM CONTROLADO
# ===========================

def linkedin_job():
    buscar_linkedin()

    # 🎲 nuevo intervalo aleatorio
    nuevo_intervalo = random.randint(61, 91)
    print(f"⏳ Próximo LinkedIn en {nuevo_intervalo} segundos")

    # 🔄 modificar el MISMO job (sin crear otro)
    job.interval = nuevo_intervalo


# crear el job UNA sola vez
#job = schedule.every(65).seconds.do(linkedin_job) # ~61~91 min

schedule.every(61).seconds.do(buscar_linkedin)
time.sleep(2) # Pausa pequeña entre registros
schedule.every(13).minutes.do(buscar_linkedin_Login)
time.sleep(29) # Pausa pequeña entre registros
schedule.every(11).minutes.do(buscar_computrabajo) # ~13 min
time.sleep(157) # Pausa pequeña entre registros
schedule.every(8).minutes.do(buscar_elempleo)      # ~9 min
time.sleep(37) # Pausa pequeña entre registros
schedule.every(19).minutes.do(buscar_magneto)       # ~19 min
time.sleep(199) # Pausa pequeña entre registros





cargar_perfiles()
for _perfil in PERFILES_IA:
    threading.Thread(target=trabajador_evaluacion, args=(_perfil,), daemon=True).start()
print("🤖 Evaluación activa por perfil (datos → Andy, innovación → Dayi + copia a Andy)")
print(schedule.jobs)
while True:
    schedule.run_pending()
    time.sleep(1)