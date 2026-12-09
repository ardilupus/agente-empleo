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

# Tokens, IDs de Telegram y rutas personales van en el archivo .env (ver .env.example). El .env nunca se sube a GitHub.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("⚠ Falta python-dotenv (pip install python-dotenv): uso solo variables de entorno")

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

# v7: cada portal busca primero datos y luego innovación (mismo portal, cambia el término en la URL)
URLS_ELEMPLEO = [("datos", URL_ELEMPEO), ("innovación", URL_ELEMPEO.replace("trabajo-datos", "trabajo-innovacion"))]
URLS_MAGNETO = [("datos", URL_MAGNETO), ("innovación", URL_MAGNETO.replace("/datos?", "/innovacion?"))]
URLS_COMPUTRABAJO = [("datos", URL_COMPUTRABAJO), ("innovación", URL_COMPUTRABAJO.replace("trabajo-de-datos", "trabajo-de-innovacion"))]
ESPERA_ENTRE_BUSQUEDAS = 10   # segundos entre una búsqueda y otra del mismo portal

# ===========================
# BÚSQUEDAS LINKEDIN (ES + EN)
# ===========================

BUSQUEDAS_INNOVACION = [   # perfil innovación, de más a menos prioritaria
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

BUSQUEDAS_DATOS = [   # perfil datos, de más a menos prioritaria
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

BUSQUEDAS_LINKEDIN = BUSQUEDAS_INNOVACION + BUSQUEDAS_DATOS

# Rotación: vuelta impar = todas las de innovación + la mitad de arriba de datos;
#           vuelta par   = todas las de datos + la mitad de arriba de innovación.
vuelta_linkedin = 0

def busquedas_de_esta_vuelta():
    global vuelta_linkedin
    vuelta_linkedin += 1
    mitad = lambda lista: lista[:(len(lista) + 1) // 2]
    if vuelta_linkedin % 2 == 1:
        lista = BUSQUEDAS_INNOVACION + mitad(BUSQUEDAS_DATOS)
    else:
        lista = BUSQUEDAS_DATOS + mitad(BUSQUEDAS_INNOVACION)
    print(f"🔁 Vuelta {vuelta_linkedin} de LinkedIn: {len(lista)} búsquedas")
    return lista


# ===========================
# KEYWORDS FILTRO FINAL
# ===========================

KEYWORDS = [   # filtro del perfil datos: palabra completa, sin tildes, minúsculas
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
# PERFIL INNOVACIÓN: score propio por título
# Todo se compara sin tildes y por palabra completa.
# ===========================

# Área del cargo: suma el puntaje más alto que encuentre
INNOVACION_AREA = {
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
INNOVACION_NIVEL = {
    5: ["director", "directora", "head", "vicepresidente", "vp", "chief"],
    4: ["gerente", "manager", "jefe", "subgerente", "subdirector", "subdirectora"],
    2: ["lider", "lead", "coordinador", "coordinadora", "especialista", "specialist", "owner", "pmo", "senior", "sr"],
}

# Cargos que no encajan: restan 8 puntos
INNOVACION_EXCLUIR = [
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

# Habilidades del perfil (se usan en la hoja de vida .md del perfil innovación para el embedding y el LLM)
KEYWORDS_HABILIDADES_INNOVACION = [
    "nuevos modelos de negocio", "roadmap", "priorización de iniciativas",
    "pilotos y experimentación", "escalamiento de soluciones", "diseño de producto",
    "Design Thinking", "Lean Startup", "SIT", "gestión del cambio", "adopción de IA",
    "cultura de innovación", "liderazgo de equipos multidisciplinarios",
    "gestión de presupuesto", "gestión de proveedores", "alianzas estratégicas",
    "medición de resultados e impacto", "presentación a alta dirección",
]

UMBRAL_SCORE_INNOVACION = 6            # desde 6 puntos la oferta es del perfil innovación
SALARIO_MINIMO_INNOVACION = 8_000_000  # si la oferta trae salario y es menor, se guarda pero no se envía


def norm(texto):
    """minúsculas y sin tildes"""
    return "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower())
                   if unicodedata.category(c) != "Mn")


def _tiene(t, palabra):
    return re.search(r"(?<![a-z0-9])" + re.escape(palabra) + r"(?![a-z0-9])", t) is not None


def score_innovacion(titulo):
    t = norm(titulo)
    area = max([p for p, lista in INNOVACION_AREA.items() if any(_tiene(t, w) for w in lista)], default=0)
    if area == 0:
        return 0
    nivel = max([p for p, lista in INNOVACION_NIVEL.items() if any(_tiene(t, w) for w in lista)], default=0)
    castigo = 8 if any(_tiene(t, w) for w in INNOVACION_EXCLUIR) else 0
    return area + nivel - castigo


def clasificar_oferta(titulo, termino=None):
    """Devuelve (perfiles, score). perfiles puede ser {'datos'}, {'innovacion'} o los dos."""
    perfiles = set()
    s_innovacion = score_innovacion(titulo)
    if s_innovacion >= UMBRAL_SCORE_INNOVACION:
        perfiles.add("innovacion")
    s_datos = calcular_score(titulo) if pasa_filtro(titulo) else 0
    if s_datos >= 5:
        perfiles.add("datos")
    score = s_datos if "datos" in perfiles else s_innovacion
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

options_login.add_argument("--user-data-dir=" + os.getenv("SELENIUM_PROFILE", r"C:\selenium_profile"))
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
PREFIJO_ID_INNOVACION = os.getenv("PREFIJO_ID_INNOVACION", "innovacion")   # _id en Mongo de las ofertas del perfil innovación
SALARIO_MINIMO = 5_500_000   # v7.1: 5,5 M. No es obligatorio: si la oferta no dice salario, igual llega
ARCHIVO_PENDIENTES = "pendientes_mongo.jsonl"   # respaldo: lo que no se pudo guardar mientras Mongo estaba cerrado
col_ofertas = col_match = None
try:
    from pymongo import MongoClient
    from pymongo.errors import DuplicateKeyError, BulkWriteError
except ImportError:
    MongoClient = None
    class DuplicateKeyError(Exception): pass
    class BulkWriteError(Exception): pass
    print("⚠ Falta pymongo (pip install pymongo): sigo solo con el TXT")


def conectar_mongo(avisar=True):
    """Conecta (o reconecta) a Mongo. Devuelve True si quedó conectado."""
    global col_ofertas, col_match
    if MongoClient is None:
        return False
    try:
        cliente = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        cliente.admin.command("ping")
        col_ofertas = cliente[MONGO_DB]["ofertas"]        # todas las ofertas (histórico)
        col_match = cliente[MONGO_DB]["ofertas_match"]    # solo las de match >= 80 %
        col_ofertas.create_index("fecha_envio")
        col_ofertas.create_index("estado_match")
        col_ofertas.create_index("perfil")
        col_ofertas.create_index("id_oferta")
        print("🍃 Mongo conectado:", MONGO_DB)
        return True
    except Exception as e:
        col_ofertas = col_match = None
        if avisar:
            print("⚠ Mongo no disponible; guardo en", ARCHIVO_PENDIENTES, "y reintento cada 5 min:", e)
        return False


def _respaldar(doc):
    with open(ARCHIVO_PENDIENTES, "a", encoding="utf-8") as f:
        f.write(json.dumps(doc, ensure_ascii=False, default=str) + "\n")


def reconectar_y_vaciar_pendientes():
    """Cada 5 min: si Mongo estaba cerrado, reconecta y sube lo que quedó en el respaldo."""
    if col_ofertas is None and not conectar_mongo(avisar=False):
        return
    if not os.path.exists(ARCHIVO_PENDIENTES) or os.path.getsize(ARCHIVO_PENDIENTES) == 0:
        return
    with open(ARCHIVO_PENDIENTES, encoding="utf-8") as f:
        lineas = [l for l in f.read().splitlines() if l.strip()]
    quedan, subidas = [], 0
    for l in lineas:
        try:
            doc = json.loads(l)
            if isinstance(doc.get("fecha_envio"), str):
                doc["fecha_envio"] = datetime.fromisoformat(doc["fecha_envio"])
            _upsert_oferta(doc, doc.pop("solo_si_no_existe", False))
            subidas += 1
        except DuplicateKeyError:
            pass
        except Exception:
            quedan.append(l)
    with open(ARCHIVO_PENDIENTES, "w", encoding="utf-8") as f:
        f.write("\n".join(quedan) + ("\n" if quedan else ""))
    if subidas:
        print(f"🍃 Subidas a Mongo {subidas} ofertas que estaban en el respaldo")


conectar_mongo()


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


def _upsert_oferta(doc, solo_si_no_existe=False):
    """v7.8: guarda o actualiza la oferta en `ofertas` (una sola fila por oferta y perfil)."""
    resto = {k: v for k, v in doc.items() if k not in ("_id", "fecha_registro")}
    alta = {"fecha_registro": doc.get("fecha_registro") or datetime.now()}
    if solo_si_no_existe:
        cambios = {"$setOnInsert": {**resto, **alta}}
    else:
        cambios = {"$set": resto, "$setOnInsert": alta}
    col_ofertas.update_one({"_id": doc["_id"]}, cambios, upsert=True)


def guardar_en_mongo(clave, mensaje, perfil, datos, solo_si_no_existe=False):
    global col_ofertas, col_match
    datos = datos or {}
    doc = {
        "_id": clave if perfil in ("datos", "ninguno") else f"{PREFIJO_ID_INNOVACION}|{clave}",
        "clave": clave,
        "version": "v7.8",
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
        "id_oferta": datos.get("id_oferta"),
        "carpeta": datos.get("carpeta"),
        "perfil_ajustado": datos.get("perfil_ajustado"),
        "carta": datos.get("carta"),
        "cumple": (datos.get("llm_detalle") or {}).get("cumple"),
        "implicito": (datos.get("llm_detalle") or {}).get("implicito"),
        "falta": (datos.get("llm_detalle") or {}).get("falta"),
        "estado_match": datos.get("estado_match", "pendiente"),
        "enviado_telegram": datos.get("enviado_telegram", True),
        "mensaje": mensaje,
        "fecha_envio": datetime.now(),
        "solo_si_no_existe": solo_si_no_existe,
    }
    if col_ofertas is None:
        _respaldar(doc)
        return
    try:
        doc.pop("solo_si_no_existe")
        _upsert_oferta(doc, solo_si_no_existe)
    except Exception as e:
        print("⚠ Mongo se cayó; guardo en el respaldo y reconecto luego:", e)
        col_ofertas = col_match = None
        _respaldar(doc)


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
OLLAMA_LLM = "qwen3:8b"   # v7.4: corre en tu GPU AMD (gemma4 en la GPU repetía <unused50>)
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

# v7: LangChain organiza el trabajo alrededor del modelo local (mismos modelos, gratis, en tu computador):
# plantilla del prompt -> modelo en Ollama -> revisión de la forma de la respuesta (y reintento si viene mal)
from typing import List
try:
    from pydantic import BaseModel, Field
    from langchain_ollama import ChatOllama, OllamaEmbeddings
    from langchain_core.prompts import ChatPromptTemplate
    LC = True
except ImportError:
    LC = False
    print("⚠ Falta LangChain (pip install langchain-ollama): uso Ollama directo como en la v6.2")
try:
    import docx
    from docx.shared import Pt
except ImportError:
    docx = None
    print("⚠ Falta python-docx (pip install python-docx): no se crean los Word por vacante")

CARPETA_OFERTAS = os.getenv("CARPETA_OFERTAS", "Ofertas_Empleo")   # mes en curso, en Drive (se ve desde el celular)
CARPETA_ARCHIVO = os.getenv("CARPETA_ARCHIVO", "Ofertas_Empleo_archivo")             # meses vencidos, en el disco local
CARPETA_PLANTILLAS = os.getenv("CARPETA_PLANTILLAS", "plantillas")   # aquí está tu hoja de vida más reciente
PATRON_CV_ES = os.getenv("PATRON_CV_ES", "CV*ES*.docx")
PATRON_CV_EN = os.getenv("PATRON_CV_EN", "CV*EN*.docx")
import hashlib, shutil
NOMBRE_CANDIDATO = os.getenv("NOMBRE_CANDIDATO", "Tu Nombre")
CIUDAD = os.getenv("CIUDAD", "Bogotá")
# v7.3 - uso del procesador. El modelo corre en Ollama, no en LangChain: LangChain solo organiza los pasos.
OLLAMA_HILOS = 3     # v7.4: ~20 % de tu Ryzen (16 hilos). El trabajo pesado lo hace la GPU
OLLAMA_NUM_GPU = 99  # 99 = todo lo que quepa en la GPU; 0 = solo CPU
OLLAMA_CONTEXTO = 8192   # la hoja de vida + la oferta no caben en 4096: así el modelo lee todo

PROMPT_LLM_V62 = """Eres un reclutador experto en el área de la oferta. Compara la OFERTA con la HOJA DE VIDA del candidato.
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


REGLAS = """Usa SOLO lo que está escrito en la hoja de vida; no inventes experiencia, herramientas, cifras ni títulos.
Una herramienta equivalente cuenta a medias (por ejemplo, la oferta pide Tableau y la hoja de vida tiene Power BI).
Escribe en el idioma de la oferta (español o inglés)."""

if LC:
    class Evaluacion(BaseModel):
        # v7.5: obligatorios. Con default vacío, qwen3 los omitía y Telegram dejó de mostrar Cumple / Falta
        cumple: List[str] = Field(min_length=1, description="Entre 2 y 5 requisitos de la oferta que sí cumple, cada uno en pocas palabras")
        # v7.6: semáforo. Verde = escrito en la hoja de vida; amarillo = lo tiene pero no está explícito; rojo = falta de verdad
        implicito: List[str] = Field(default_factory=list, description="Hasta 3 requisitos que la oferta pide con otras palabras y que la hoja de vida respalda con una experiencia, herramienta o certificación concreta. Formato: 'requisito (evidencia: ...)'")
        falta: List[str] = Field(min_length=1, description="Entre 1 y 3 requisitos que no cumple y que nada en la hoja de vida respalda, cada uno en pocas palabras")
        # v7.7: el puntaje va DESPUÉS del semáforo. Antes el modelo lo escribía primero, sin haber analizado, y a veces ponía 0
        puntaje: int = Field(ge=0, le=100, description="Calcúlalo al final, a partir del semáforo: cada verde cuenta completo, cada amarillo casi completo y cada rojo resta. De 0 a 100")
        salario: str = Field(default="", description="Salario si la oferta lo menciona; si no, vacío")
        resumen: str = Field(default="", description="Una sola frase corta en español")

    class PerfilAjustado(BaseModel):
        titular: str = Field(description="Línea de titular bajo el nombre, con el mismo estilo separado por | y el mismo largo o menos")
        perfil: List[str] = Field(description="Los párrafos del perfil profesional, la misma cantidad que la hoja de vida actual, cada uno igual de largo o más corto")
        tecnicas: List[str] = Field(description="Las líneas de competencias técnicas, la misma cantidad, ordenadas de la más a la menos pedida por la oferta")
        analiticas: List[str] = Field(description="Las líneas de competencias analíticas, la misma cantidad, ordenadas por relevancia para la oferta")
        brechas: List[str] = Field(default_factory=list, description="Lo que pide la oferta y no está en la hoja de vida")
        consejo: str = Field(default="", description="Un consejo corto para preparar la entrevista o cerrar las brechas")

    class Carta(BaseModel):
        saludo: str = Field(description="Saludo, por ejemplo: Estimado equipo de selección de <empresa>:")
        parrafos: List[str] = Field(description="3 párrafos: interés en el cargo, experiencia que lo respalda, cierre con disponibilidad")
        despedida: str = Field(description="Despedida corta, por ejemplo: Cordialmente,")

    PROMPT_EVAL = ChatPromptTemplate.from_template(
        "Eres un reclutador experto en el área de la oferta. Compara la OFERTA con la HOJA DE VIDA del candidato. "
        "Clasifica cada requisito como un semáforo: cumple (verde) si está escrito en la hoja de vida; implicito (amarillo) si "
        "la oferta lo pide con otras palabras pero la hoja de vida tiene una experiencia, herramienta o certificación concreta "
        "que lo respalda (por ejemplo, la oferta pide regulaciones de privacidad y la hoja de vida tiene la certificación "
        "Privacy and Data Protection o gobierno del dato), citando esa evidencia; falta (rojo) solo si nada en la hoja de vida "
        "lo respalda. Antes de poner algo en falta, revisa toda la hoja de vida, también certificaciones y proyectos. "
        "Cada requisito va en UNA sola lista, sin repetirlo. Un requisito amarillo cuenta casi como cumplido en el puntaje. "
        "Llena siempre cumple y falta, y calcula el puntaje al final.\n"
        + REGLAS + "\n\nHOJA DE VIDA:\n{cv}\n\nOFERTA:\n{oferta}")
    PROMPT_PERFIL = ChatPromptTemplate.from_template(
        "Eres un experto en hojas de vida. Ajusta SOLO el titular, el perfil profesional y las competencias "
        "de esta hoja de vida para la OFERTA. La experiencia y la formación no cambian.\n" + REGLAS +
        "\nReglas de formato: misma cantidad de párrafos y de líneas que la versión actual; cada párrafo y cada "
        "línea igual de largo o más corto que el actual (la hoja de vida debe seguir en 2 páginas). "
        "Puedes reordenar, reescribir con las palabras de la oferta y cambiar una línea por otra experiencia "
        "real de la hoja de vida completa. Escribe en {idioma}."
        "\nLo que el reclutador vio que cumple: {cumple}\nLo que vio que falta: {falta}"
        "\nLo que SÍ tiene pero no está explícito (hazlo explícito en el perfil o en las competencias, con las palabras "
        "de la oferta y usando solo la evidencia indicada): {implicito}"
        "\n\nTITULAR ACTUAL:\n{titular}\n\nPERFIL ACTUAL (párrafos):\n{perfil}"
        "\n\nCOMPETENCIAS TÉCNICAS ACTUALES:\n{tecnicas}\n\nCOMPETENCIAS ANALÍTICAS ACTUALES:\n{analiticas}"
        "\n\nHOJA DE VIDA COMPLETA:\n{cv}\n\nOFERTA:\n{oferta}")
    PROMPT_CARTA = ChatPromptTemplate.from_template(
        "Escribe una carta de presentación breve (máximo 250 palabras) para el cargo {cargo} en {empresa}, "
        "en primera persona y con tono profesional y cercano.\n" + REGLAS +
        "\nPerfil ajustado del candidato:\n{perfil}\n\nHOJA DE VIDA:\n{cv}\n\nOFERTA:\n{oferta}")

    def _llm(temperatura, max_tokens):
        return ChatOllama(model=OLLAMA_LLM, temperature=temperatura, num_gpu=OLLAMA_NUM_GPU, num_thread=OLLAMA_HILOS, num_ctx=OLLAMA_CONTEXTO, repeat_penalty=1.15,
                          num_predict=max_tokens, keep_alive="30m", reasoning=False)

    # Las tres "bandas": plantilla -> modelo -> revisión del formulario (reintenta si la forma viene mal)
    CADENA_EVALUAR = PROMPT_EVAL | _llm(0.2, 600).with_structured_output(Evaluacion).with_retry(stop_after_attempt=2)
    CADENA_PERFIL = PROMPT_PERFIL | _llm(0.3, 1800).with_structured_output(PerfilAjustado).with_retry(stop_after_attempt=2)
    CADENA_CARTA = PROMPT_CARTA | _llm(0.4, 1000).with_structured_output(Carta).with_retry(stop_after_attempt=2)
    EMBEDDINGS = OllamaEmbeddings(model=OLLAMA_EMBED, keep_alive=1800, num_thread=OLLAMA_HILOS, num_gpu=OLLAMA_NUM_GPU)


def _es_conexion(e):
    t = (type(e).__name__ + " " + str(e)).lower()
    return any(k in t for k in ("connect", "refused", "10061", "unreachable", "timed out", "timeout"))


def con_reintento(fn, intentos=4, espera=30):
    """Si Ollama está cerrado o se reinicia, espera y vuelve a intentar en lugar de perder la oferta."""
    for i in range(intentos):
        try:
            return fn()
        except Exception as e:
            if i == intentos - 1 or not _es_conexion(e):
                raise
            print(f"🔌 Ollama no responde; reintento en {espera} s ({i + 1}/{intentos - 1})")
            time.sleep(espera)


def _embed(texto):
    if LC:
        return EMBEDDINGS.embed_query(texto)
    return ollama.embed(model=OLLAMA_EMBED, input=texto).embeddings[0]


def cargar_perfil(nombre):
    """Lee la hoja de vida .md más reciente del perfil y calcula su embedding. Devuelve True si quedó lista."""
    p = PERFILES_IA[nombre]
    archivos = sorted(glob.glob(os.path.join(CARPETA_PERFILES, p["patron"])), key=os.path.getmtime)
    if not archivos:
        print(f"⚠ Perfil {nombre}: no hay hoja de vida {p['patron']} en", CARPETA_PERFILES)
        return False
    try:
        p["archivo"] = os.path.basename(archivos[-1])
        p["texto"] = open(archivos[-1], encoding="utf-8").read()
        p["vector"] = con_reintento(lambda: _embed(p["texto"]), intentos=2, espera=10)
        print(f"🧠 Perfil {nombre} cargado:", p["archivo"])
        return True
    except Exception as e:
        print(f"⚠ Ollama no responde (perfil {nombre}); lo intento de nuevo con la próxima oferta:", e)
        p["vector"] = None
        return False


def cargar_perfiles():
    """Lee la hoja de vida .md de cada perfil y calcula su embedding."""
    if ollama is None and not LC:
        return
    for nombre in PERFILES_IA:
        cargar_perfil(nombre)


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
    if p["vector"] is None and not cargar_perfil(perfil):   # reconexión con Ollama
        return
    texto = "\n".join(str(datos.get(k) or "") for k in ("titulo", "empresa", "ubicacion", "texto_tarjeta", "descripcion"))
    try:
        v = con_reintento(lambda: _embed(texto))
        datos["emb_score"] = round(coseno(p["vector"], v), 3)
    except Exception as e:
        print("⚠ Error de embedding:", e)
        return
    if datos["emb_score"] < UMBRAL_EMBEDDING:
        return
    try:
        if LC:
            det = con_reintento(lambda: CADENA_EVALUAR.invoke({"cv": p["texto"], "oferta": texto})).model_dump()
        else:
            prompt = PROMPT_LLM_V62.replace("<<CV>>", p["texto"]).replace("<<OFERTA>>", texto)
            r = con_reintento(lambda: ollama.chat(model=OLLAMA_LLM, messages=[{"role": "user", "content": prompt}],
                              format="json", think=False, keep_alive="30m",
                              options={"num_gpu": OLLAMA_NUM_GPU, "num_thread": OLLAMA_HILOS, "temperature": 0.2, "repeat_penalty": 1.15, "num_predict": 500}))
            det = json.loads(r.message.content)
        det["cumple"] = [str(x) for x in (det.get("cumple") or [])][:5]
        det["implicito"] = [str(x) for x in (det.get("implicito") or [])][:3]
        det["falta"] = [str(x) for x in (det.get("falta") or [])][:3]
        datos["llm_score"] = max(0, min(100, int(det.get("puntaje", 0))))
        # v7.7: control. Si el puntaje no cuadra con el semáforo (p. ej. 0 % con varios verdes), se recalcula
        v, a, r = len(det.get("cumple", [])), len(det.get("implicito", [])), len(det.get("falta", []))
        if v + a + r:
            semaforo = round(100 * (v + 0.75 * a) / (v + a + r))
            if abs(datos["llm_score"] - semaforo) > 35:
                det["puntaje_modelo"] = datos["llm_score"]
                datos["llm_score"] = semaforo
        datos["llm_detalle"] = det
        datos["texto_evaluado"] = texto
    except Exception as e:
        print("⚠ Error del LLM (tras reintentos):", e)


def id_oferta(clave):
    """ID corto y estable de la oferta: es el mismo en el nombre de la carpeta, en Telegram y en Mongo."""
    return "OF-" + hashlib.sha1(clave.encode("utf-8")).hexdigest()[:6].upper()


def _nombre_seguro(t, n):
    t = re.sub(r'[<>:"/\\|?*\r\n\t]+', " ", str(t or "")).strip()
    return re.sub(r"\s+", " ", t)[:n].strip(" .") or "sin dato"


def _docx_base():
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    return d


def idioma_oferta(texto):
    """'en' si la oferta está en inglés, 'es' si no (cuenta palabras frecuentes de cada idioma)."""
    t = " " + norm(texto) + " "
    en = sum(t.count(f" {w} ") for w in ("the", "and", "with", "you", "will", "experience", "skills", "our", "to"))
    es = sum(t.count(f" {w} ") for w in ("de", "la", "con", "para", "experiencia", "los", "las", "y", "en"))
    return "en" if en > es else "es"


def _plantilla_cv(idioma):
    patron = PATRON_CV_EN if idioma == "en" else PATRON_CV_ES
    archivos = sorted(glob.glob(os.path.join(CARPETA_PLANTILLAS, patron)), key=os.path.getmtime)
    archivos = [a for a in archivos if not os.path.basename(a).startswith("~$")]
    return archivos[-1] if archivos else None


def _secciones_cv(d):
    """Ubica en la plantilla el titular, los párrafos del perfil y las líneas de competencias."""
    ps = d.paragraphs
    titulos = [i for i, p in enumerate(ps) if p.text.strip() and p.text.strip().isupper() and len(p.text.strip()) < 40]
    def bloque(nombres):
        for n, i in enumerate(titulos):
            if any(x in ps[i].text.upper() for x in nombres):
                fin = titulos[n + 1] if n + 1 < len(titulos) else len(ps)
                return [k for k in range(i + 1, fin) if ps[k].text.strip()]
        return []
    return {"titular": [1],
            "perfil": bloque(["PERFIL", "SUMMARY"]),
            "tecnicas": bloque(["TÉCNICAS", "TECNICAS", "TECHNICAL"]),
            "analiticas": bloque(["ANALÍTICAS", "ANALITICAS", "ANALYTICAL"])}


def _poner_texto(par, texto):
    """Cambia el texto del párrafo conservando el formato del primer fragmento."""
    if not par.runs:
        par.add_run(texto)
        return
    par.runs[0].text = texto
    for r in par.runs[1:]:
        r.text = ""


def crear_carpeta_vacante(datos):
    """Match >= 80 % del perfil datos: carpeta con tu hoja de vida ajustada (2 páginas) y la carta. Devuelve la ruta."""
    if not LC or docx is None:
        return None
    p, det = PERFILES_IA["datos"], datos.get("llm_detalle") or {}
    oferta = datos.get("texto_evaluado") or ""
    empresa, cargo = datos.get("empresa") or "la empresa", datos.get("titulo") or "el cargo"
    idioma = idioma_oferta(oferta)
    plantilla = _plantilla_cv(idioma)
    if not plantilla:
        print("⚠ No encontré tu hoja de vida .docx en", CARPETA_PLANTILLAS)
        return None
    cv_doc = docx.Document(plantilla)
    sec = _secciones_cv(cv_doc)
    ps = cv_doc.paragraphs
    actual = {k: [ps[i].text for i in v] for k, v in sec.items()}

    perfil = con_reintento(lambda: CADENA_PERFIL.invoke({
        "cv": p["texto"], "oferta": oferta, "idioma": "inglés" if idioma == "en" else "español",
        "cumple": ", ".join(det.get("cumple", [])), "falta": ", ".join(det.get("falta", [])),
        "implicito": ", ".join(det.get("implicito", [])),
        "titular": actual["titular"][0], "perfil": "\n\n".join(actual["perfil"]),
        "tecnicas": "\n".join(actual["tecnicas"]), "analiticas": "\n".join(actual["analiticas"])}))
    nuevo = {"titular": [perfil.titular], "perfil": perfil.perfil, "tecnicas": perfil.tecnicas, "analiticas": perfil.analiticas}

    # Reemplaza línea por línea; si una línea nueva es mucho más larga, se deja la original (cuida las 2 páginas)
    for k, idx in sec.items():
        for n, i in enumerate(idx):
            if n < len(nuevo[k]) and nuevo[k][n].strip() and len(nuevo[k][n]) <= len(ps[i].text) * 1.1 + 10:
                _poner_texto(ps[i], nuevo[k][n].strip())

    carta = con_reintento(lambda: CADENA_CARTA.invoke({"cv": p["texto"], "oferta": oferta, "perfil": " ".join(perfil.perfil),
                          "empresa": empresa, "cargo": cargo}))

    nombre = f"{datetime.now():%Y-%m-%d} {datos['id_oferta']} {_nombre_seguro(empresa, 30)} - {_nombre_seguro(cargo, 50)}"
    ruta = os.path.join(CARPETA_OFERTAS, nombre)
    os.makedirs(ruta, exist_ok=True)

    # 1) Hoja de vida ajustada: tu plantilla completa con titular, perfil y competencias ajustados
    sufijo = "Resume_EN" if idioma == "en" else "CV"
    cv_doc.save(os.path.join(ruta, f"{NOMBRE_CANDIDATO.replace(' ', '_')}_{sufijo}_{_nombre_seguro(empresa, 25).replace(' ', '_')}.docx"))

    # 2) Carta de presentación (Word)
    c = _docx_base()
    c.add_paragraph(f"{CIUDAD}, {datetime.now():%d/%m/%Y}")
    c.add_paragraph(carta.saludo)
    for par in carta.parrafos:
        c.add_paragraph(par)
    c.add_paragraph(carta.despedida)
    c.add_paragraph(NOMBRE_CANDIDATO).runs[0].bold = True
    c.save(os.path.join(ruta, "Carta_presentacion.docx"))

    datos["perfil_ajustado"] = perfil.model_dump()
    datos["perfil_ajustado"]["plantilla"] = os.path.basename(plantilla)
    datos["carta"] = carta.model_dump()
    return ruta


def archivar_meses_vencidos():
    """Pasa las carpetas de meses anteriores de Drive a CARPETA_ARCHIVO/AAAA-MM. Corre al iniciar y cada día."""
    if not os.path.isdir(CARPETA_OFERTAS):
        return
    mes_hoy = datetime.now().strftime("%Y-%m")
    movidas = 0
    for nombre in sorted(os.listdir(CARPETA_OFERTAS)):
        origen = os.path.join(CARPETA_OFERTAS, nombre)
        mes = nombre[:7]
        if not os.path.isdir(origen) or not re.match(r"\d{4}-\d{2}$", mes) or mes >= mes_hoy:
            continue
        destino_mes = os.path.join(CARPETA_ARCHIVO, mes)
        try:
            os.makedirs(destino_mes, exist_ok=True)
            destino = os.path.join(destino_mes, nombre)
            if os.path.exists(destino):
                destino += f" ({datetime.now():%H%M%S})"
            shutil.move(origen, destino)
            movidas += 1
        except Exception as e:
            print(f"⚠ No se pudo archivar {nombre}:", e)
    if movidas:
        print(f"🗂 Archivadas {movidas} carpetas de meses anteriores en", CARPETA_ARCHIVO)
        try:
            _enviar(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, f"🗂 Pasé {movidas} carpetas del mes anterior a {CARPETA_ARCHIVO}")
        except Exception:
            pass


def _enviar(token, chat_id, texto):
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat_id, "text": texto[:4000]}, timeout=20)
    except Exception as e:
        print("⚠ Telegram no respondió:", e)


def _semaforo(det):
    """v7.6: las tres líneas del semáforo para Telegram."""
    t = ""
    if det.get("cumple"):
        t += "\n🟢 Cumple: " + ", ".join(map(str, det["cumple"]))
    if det.get("implicito"):
        t += "\n🟡 Lo tienes, falta hacerlo explícito: " + ", ".join(map(str, det["implicito"]))
    if det.get("falta"):
        t += "\n🔴 Falta: " + ", ".join(map(str, det["falta"]))
    return t


def procesar_oferta(mensaje, clave, datos, perfil):
    """Evalúa la oferta contra la hoja de vida del perfil, arma el mensaje, lo envía y lo guarda."""
    datos["id_oferta"] = id_oferta(clave)
    datos["descripcion"] = obtener_descripcion(datos.get("link"))
    minimo = SALARIO_MINIMO if perfil == "datos" else SALARIO_MINIMO_INNOVACION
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
        cabecera = f"{PERFILES_IA[perfil]['match']} · {datos['id_oferta']}\n🧠 Embedding: {emb*100:.0f} % · 🤖 LLM: {llm} %"
        mensaje += _semaforo(det)
        datos["estado_match"] = "match"
    else:
        det = datos.get("llm_detalle") or {}
        cabecera = f"🧠 Embedding: {emb*100:.0f} % · 🤖 LLM: {llm} %"
        mensaje += _semaforo(det)
        datos["estado_match"] = "evaluada"
    mensaje = cabecera + "\n" + mensaje

    # v7.3: en un match del perfil datos, primero se crea la carpeta y todo llega en un solo mensaje
    if datos.get("estado_match") == "match" and perfil == "datos":
        try:
            ruta = crear_carpeta_vacante(datos)
            if ruta:
                datos["carpeta"] = ruta
                mensaje += f"\n📁 Hoja de vida ajustada y carta: Ofertas_Empleo/{os.path.basename(ruta)}"
                brechas = (datos.get("perfil_ajustado") or {}).get("brechas") or []
                if brechas:
                    mensaje += "\n🎯 Para cerrar la brecha: " + ", ".join(map(str, brechas))
        except Exception as e:
            print("⚠ No se pudo crear la carpeta de la vacante:", e)

    if perfil == "datos":
        _enviar(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, mensaje)                  # perfil datos
    else:
        _enviar(TELEGRAM_BOT_TOKEN2, TELEGRAM_CHAT_ID2, mensaje)                # perfil innovación
        _enviar(TELEGRAM_BOT_TOKEN_2, TELEGRAM_CHAT_ID_2, "👀 Copia de lo enviado al perfil innovación\n" + mensaje)  # bot de copia

    guardar_en_mongo(clave, mensaje, perfil, datos)
    if datos.get("estado_match") == "match" and col_match is not None:
        _id = clave if perfil == "datos" else f"{PREFIJO_ID_INNOVACION}|{clave}"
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

# Score del perfil datos: base 3; cada grupo suma una sola vez si aparece alguna de sus palabras
DATOS_SCORE = [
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
    return 3 + sum(p for p, palabras in DATOS_SCORE if any(_tiene(t, w) for w in palabras))


EXCLUIR_DATOS = ["aprendiz", "auxiliar", "practicante", "pasante", "practica", "practicas",
                "intern", "internship", "trainee", "sena"]


def pasa_filtro(titulo):
    t = norm(titulo)
    if any(_tiene(t, k) for k in EXCLUIR_DATOS):
        return False
    return any(_tiene(t, k) for k in KEYWORDS)

# ===========================
# TELEGRAM
# ===========================

# ===========================
# CONFIG
# ===========================

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "PON_AQUI_EL_TOKEN_DEL_BOT_DE_TELEGRAM_DATOS")        # bot perfil datos
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "PON_AQUI_EL_ID_DE_TELEGRAM_DATOS")

TELEGRAM_BOT_TOKEN_2 = os.getenv("TELEGRAM_BOT_TOKEN_2", "PON_AQUI_EL_TOKEN_DEL_BOT_DE_COPIA")     # copia de lo que llega al perfil innovación
TELEGRAM_CHAT_ID_2 = os.getenv("TELEGRAM_CHAT_ID_2", "PON_AQUI_EL_ID_DE_TELEGRAM_COPIA")

TELEGRAM_BOT_TOKEN2 = os.getenv("TELEGRAM_BOT_TOKEN2", "PON_AQUI_EL_TOKEN_DEL_BOT_DE_TELEGRAM_INNOVACION")      # bot perfil innovación
TELEGRAM_CHAT_ID2 = os.getenv("TELEGRAM_CHAT_ID2", "PON_AQUI_EL_ID_DE_TELEGRAM_INNOVACION")

def enviar_telegram(mensaje, clave, datos=None):
    """datos -> bot 1. innovacion -> bot 2 + copia al bot de copia. Si es de los dos perfiles, llega a ambos."""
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
        d["perfil_score"] = score_innovacion(d.get("titulo") or "") if perfil == "innovacion" else d.get("score")
        d["id_oferta"] = id_oferta(clave)
        minimo = SALARIO_MINIMO if perfil == "datos" else SALARIO_MINIMO_INNOVACION
        if sal_min and sal_min < minimo:
            d["estado_match"], d["enviado_telegram"] = "salario_bajo", False
            guardar_en_mongo(clave, mensaje, perfil, d)
            print(f"💸 Salario bajo para {perfil} ({sal_txt}), guardada sin enviar:", clave)
            continue
        # v7.8: queda en Mongo desde ya; cuando el LLM la evalúe se actualiza esta misma fila
        guardar_en_mongo(clave, mensaje, perfil, dict(d, estado_match="en_cola", enviado_telegram=False))
        COLAS[perfil].put((mensaje, clave, d, perfil))


def registrar_descartada(clave, portal, termino, titulo, empresa=None, link=None, ubicacion=None):
    """v7.8: las ofertas que no pasan el filtro por título también quedan en `ofertas` (no se evalúan ni se envían)."""
    datos = {"portal": portal, "termino": termino, "titulo": titulo, "empresa": empresa, "link": link,
             "ubicacion": ubicacion, "score": 0, "id_oferta": id_oferta(clave),
             "estado_match": "filtrada_titulo", "enviado_telegram": False}
    try:
        guardar_en_mongo(clave, None, "ninguno", datos, solo_si_no_existe=True)
    except Exception as e:
        print("⚠ No se pudo registrar la oferta descartada:", e)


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
                clave = f"li-{titulo.lower().strip()}-{empresa.lower().strip()}-{mes_actual}"
                if not perfiles:
                    _l = locals()
                    registrar_descartada(clave, "LinkedIn", _l.get("termino"), titulo, _l.get("empresa"), _l.get("link"), _l.get("location") or _l.get("ubicacion"))
                    continue
                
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
            clave = f"lilog-{titulo.lower().strip()}-{empresa.lower().strip()}-{mes_actual}"
            if not perfiles:
                _l = locals()
                registrar_descartada(clave, "LinkedIn LOGIN", _l.get("termino"), titulo, _l.get("empresa"), _l.get("link"), _l.get("location") or _l.get("ubicacion"))
                continue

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
    for n, (termino, url) in enumerate(URLS_ELEMPLEO):
        if n:
            time.sleep(ESPERA_ENTRE_BUSQUEDAS)
        try:
            _buscar_elempleo(url, termino)
        except Exception as e:
            print(f"❌ Error Elempleo ({termino}):", e)


def _buscar_elempleo(url, termino):
    print(f"🔎 Buscando en Elempleo: {termino}...", datetime.now().strftime("%H:%M:%S"))

    driver.get(url)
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
            perfiles, score = clasificar_oferta(titulo, termino)
            clave = f"El-{titulo.lower()}-{empresa.lower()}-{mes_actual}"
            if not perfiles:
                _l = locals()
                registrar_descartada(clave, "Elempleo", _l.get("termino"), titulo, _l.get("empresa"), _l.get("link"), _l.get("location") or _l.get("ubicacion"))
                continue
            mensaje = (
                f"💼 Elempleo · {termino}\n"
                f"⭐ Score: {score}/15\n"
                f"{titulo}\n"
                f"🏢 {empresa}\n"
                f"🔗 {link}"
            )
            enviar_telegram(mensaje, clave, {"portal": "Elempleo", "termino": termino, "titulo": titulo, "empresa": empresa, "link": link, "score": score, "texto_tarjeta": oferta.get_text(" ", strip=True) + " " + raw})

        except Exception as e:
            print(f"Error procesando oferta: {e}")
            continue

# ===========================
# MAGNETO
# ===========================

def buscar_magneto():
    for n, (termino, url) in enumerate(URLS_MAGNETO):
        if n:
            time.sleep(ESPERA_ENTRE_BUSQUEDAS)
        try:
            _buscar_magneto(url, termino)
        except Exception as e:
            print(f"❌ Error Magneto ({termino}):", e)


def _buscar_magneto(url, termino):
    print(f"🔎 Buscando en Magneto: {termino}...", datetime.now().strftime("%H:%M:%S"))

    driver.get(url)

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

            perfiles, score = clasificar_oferta(titulo, termino)
            clave = f"mg-{titulo.lower().strip()}-{mes_actual}"
            if not perfiles:
                _l = locals()
                registrar_descartada(clave, "Magneto", _l.get("termino"), titulo, _l.get("empresa"), _l.get("link"), _l.get("location") or _l.get("ubicacion"))
                continue

            mensaje = (
                f"💼 Magneto · {termino}\n"
                f"⭐ Score: {score}/15\n"
                f"{titulo}\n"
                f"🔗 {link}"
            )

            enviar_telegram(mensaje, clave, {"portal": "Magneto", "termino": termino, "titulo": titulo, "link": link, "score": score, "texto_tarjeta": titulo})

        except:
            continue
            
# ===========================
# Computrabajo
# ===========================          
def buscar_computrabajo():
    for n, (termino, url) in enumerate(URLS_COMPUTRABAJO):
        if n:
            time.sleep(ESPERA_ENTRE_BUSQUEDAS)
        _buscar_computrabajo(url, termino)


def _buscar_computrabajo(url, termino):
    print(f"🔎 Buscando en Computrabajo: {termino}...", datetime.now().strftime("%H:%M:%S"))

    try:
        driver.get(url)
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
                perfiles, score = clasificar_oferta(titulo, termino)
                clave = f"ct-{titulo.lower().strip()}-{empresa.lower().strip()}-{mes_actual}"
                if not perfiles:
                    _l = locals()
                    registrar_descartada(clave, "Computrabajo", _l.get("termino"), titulo, _l.get("empresa"), _l.get("link"), _l.get("location") or _l.get("ubicacion"))
                    continue

                mensaje = (
                    f"💼 Computrabajo · {termino}\n"
                    f"⭐ Score: {score}/15\n"
                    f"{titulo}\n"
                    f"🏢 {empresa}\n"
                    f"🔗 {link}"
                )

                enviar_telegram(mensaje, clave, {"portal": "Computrabajo", "termino": termino, "titulo": titulo, "empresa": empresa, "link": link, "score": score, "texto_tarjeta": oferta.get_text(" ", strip=True)})

            except Exception as e:
                #print("Error en oferta Computrabajo:", e)
                continue

    except Exception as e:
        print("❌ Error general Computrabajo:", e)

# ===========================
# SCHEDULER
# ===========================
print("🚀 JOB HUNTER Agent Orchestator BOT  v7.8 iniciado...")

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





schedule.every(5).minutes.do(reconectar_y_vaciar_pendientes)   # v7: reconexión con Mongo + respaldo
archivar_meses_vencidos()                                        # v7.1: mes vencido de Drive a D:
schedule.every().day.at("07:00").do(archivar_meses_vencidos)
cargar_perfiles()
for _perfil in PERFILES_IA:
    threading.Thread(target=trabajador_evaluacion, args=(_perfil,), daemon=True).start()
print("🤖 Evaluación activa por perfil (datos → bot 1, innovación → bot 2 + bot de copia)")
def recuperar_en_cola():
    """v7.8: si el agente se cerró con ofertas esperando al LLM, se evalúan al volver a arrancar."""
    if col_ofertas is None:
        return
    n = 0
    for doc in col_ofertas.find({"estado_match": "en_cola", "clave": {"$exists": True}}):
        perfil = doc.get("perfil")
        if perfil not in COLAS:
            continue
        campos = ("portal", "termino", "titulo", "empresa", "ubicacion", "link", "score", "salario_texto", "salario_min")
        d = {k: doc.get(k) for k in campos}
        d["perfil_score"] = score_innovacion(d.get("titulo") or "") if perfil == "innovacion" else d.get("score")
        COLAS[perfil].put((doc.get("mensaje") or "", doc["clave"], d, perfil))
        n += 1
    if n:
        print(f"🍃 {n} ofertas que quedaron en cola vuelven a evaluarse")


recuperar_en_cola()
print(schedule.jobs)
while True:
    schedule.run_pending()
    time.sleep(1)