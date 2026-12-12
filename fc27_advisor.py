import os
from datetime import datetime
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from tavily import TavilyClient

# 1. Configuración de página móvil (iOS y Android)
st.set_page_config(
    page_title="FC 27 Squad Advisor",
    page_icon="⚽",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# 2. CSS: Fondo sutil tipo estadio + Tarjetas Glassmorphism oscuras + Ajustes iOS/Android
st.markdown("""
    <style>
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }

    .stApp {
        background: 
            linear-gradient(180deg, rgba(10, 14, 23, 0.84) 0%, rgba(13, 20, 33, 0.88) 50%, rgba(8, 12, 20, 0.94) 100%),
            url("https://images.unsplash.com/photo-1518091043764-c1c4e30a2bd8?auto=format&fit=crop&w=1400&q=80");
        background-size: cover;
        background-position: center top;
        background-attachment: fixed;
        color: #F8FAFC;
    }

    .block-container {
        background: rgba(17, 25, 40, 0.72);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 20px;
        padding: 1.5rem 1.2rem 3rem 1.2rem !important;
        margin-top: 0.8rem;
        margin-bottom: 1.5rem;
        max-width: 680px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45);
    }

    h1, h2, h3, p, label, .stMarkdown {
        color: #F1F5F9 !important;
    }
    
    input, textarea, select, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
        font-size: 16px !important;
        color: #FFFFFF !important;
        background-color: rgba(15, 23, 42, 0.85) !important;
    }

    [data-testid="stFileUploader"] {
        background-color: rgba(15, 23, 42, 0.65);
        border: 1px dashed rgba(56, 189, 248, 0.45);
        border-radius: 14px;
        padding: 0.5rem;
    }

    [data-testid="stExpander"], [data-testid="stAlert"] {
        background-color: rgba(15, 23, 42, 0.78) !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        border-radius: 14px !important;
    }

    .stButton > button {
        width: 100%;
        min-height: 3.3rem;
        font-size: 1.05rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.3px;
        color: #090D16 !important;
        background: linear-gradient(135deg, #34D399 0%, #10B981 100%) !important;
        border: none !important;
        border-radius: 14px !important;
        box-shadow: 0 4px 15px rgba(16, 185, 129, 0.35);
        transition: transform 0.15s ease;
    }
    .stButton > button:active {
        transform: scale(0.98);
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {background: transparent !important;}
    </style>
""", unsafe_allow_html=True)

# --- ENCABEZADO ---
st.title("⚽ FC 27 Squad Advisor")
st.caption("Fichajes meta en tiempo real desde FUT.GG y FUTBIN ajustados a tus monedas.")

# --- OBTENER API KEYS ---
api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
tavily_key = st.secrets.get("TAVILY_API_KEY", os.environ.get("TAVILY_API_KEY", ""))

if not api_key or not tavily_key:
    with st.expander("🔑 Configurar API Keys (Gemini + Tavily)", expanded=True):
        if not api_key:
            api_key = st.text_input("Gemini API Key (AIzaSy...):", type="password")
        if not tavily_key:
            tavily_key = st.text_input("Tavily API Key gratis (tvly-...):", type="password")

# --- 1. PRESUPUESTO Y PLATAFORMA ---
st.subheader("💰 1. Presupuesto y Mercado")

c1, c2 = st.columns([3, 2])
with c1:
    monedas = st.number_input(
        "Monedas disponibles",
        min_value=0,
        max_value=50_000_000,
        value=250000,
        step=10000,
        format="%d"
    )
with c2:
    plataforma = st.selectbox(
        "Plataforma",
        ["PS5 / Xbox", "PC"],
        index=0
    )

st.info(f"Presupuesto activo: **{monedas:,} monedas** · Mercado **{plataforma}**")

vender_actuales = st.toggle(
    "Sumar monedas de venta de mis titulares transferibles (-5% EA Tax)",
    value=True
)

# --- 2. TU PLANTILLA ---
st.subheader("📸 2. Tu Plantilla")
uploaded_file = st.file_uploader(
    "Sube captura de Companion App, Web App o consola",
    type=["png", "jpg", "jpeg", "webp"]
)

imagen = None
if uploaded_file is not None:
    imagen = Image.open(uploaded_file)
    st.image(imagen, caption="Plantilla cargada", use_container_width=True)

with st.expander("✍️ Detalles, intransferibles y qué quieres mejorar", expanded=True):
    texto_plantilla = st.text_area(
        "Jugadores intransferibles / formación (opcional si subiste captura):",
        placeholder="Ej: 4-2-1-3. Courtois y Saliba son intransferibles...",
        height=85
    )
    prioridad = st.text_input(
        "¿Qué posición o estilo buscas mejorar?",
        placeholder="Ej: Un MCD rápido con Intercept+ o mejorar mi delantero"
    )

def llamar_gemini(client, contenidos, temp=0.2):
    """Llama a Gemini con respaldo automático entre modelos disponibles."""
    modelos = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash-lite"]
    ultimo_err = None
    for mod in modelos:
        try:
            resp = client.models.generate_content(
                model=mod,
                contents=contenidos,
                config=types.GenerateContentConfig(temperature=temp)
            )
            return resp.text
        except Exception as e:
            ultimo_err = e
            if any(k in str(e) for k in ["404", "429", "NOT_FOUND", "RESOURCE_EXHAUSTED"]):
                continue
            raise e
    raise ultimo_err

# --- 3. BOTÓN DE ANÁLISIS ---
st.write("")
if st.button("🚀 Analizar Equipo en FUTBIN / FUT.GG"):
    if not api_key:
        st.error("⚠️ Falta configurar tu Gemini API Key.")
    elif not tavily_key:
        st.error("⚠️ Falta configurar tu Tavily API Key gratuita (tavily.com).")
    elif not imagen and not texto_plantilla.strip():
        st.warning("⚠️ Sube una captura de tu plantilla o escribe tus jugadores.")
    else:
        try:
            client = genai.Client(api_key=api_key)
            tavily = TavilyClient(api_key=tavily_key)
            fecha_hoy = datetime.now().strftime("%B %Y")

            # PASO 1: Identificar la plantilla y generar consultas exactas para FUTBIN / FUT.GG
            with st.spinner("1/2 Leyendo tu plantilla y detectando puestos débiles..."):
                prompt_diagnostico = f"""
                Eres un experto de EA Sports FC 27 Ultimate Team ({fecha_hoy}).
                Analiza la plantilla del usuario (imagen y/o texto) y responde ÚNICAMENTE con un formato estructurado:
                1. Lista los jugadores actuales que ves en cada posición y la formación.
                2. Identifica los 2 o 3 puestos más flojos frente al meta actual.
                3. Escribe exactamente 3 búsquedas cortas en inglés para consultar precios y cartas vigentes de EA FC 27 en FUTBIN y FUT.GG dentro de un presupuesto de {monedas:,} monedas ({plataforma}), considerando la prioridad: "{prioridad}".
                Formato de las 3 búsquedas (una por línea empezando con QUERY:):
                QUERY: FC 27 best meta [posicion] under {monedas} coins futbin
                QUERY: FC 27 best [posicion/liga] players fut.gg
                QUERY: FC 27 meta [posicion] playstyles price futbin
                Notas del usuario: {texto_plantilla}
                """
                cont_diag = [prompt_diagnostico]
                if imagen:
                    cont_diag.append(imagen)

                diagnostico = llamar_gemini(client, cont_diag, temp=0.2)

                # Extraer las queries generadas
                queries = []
                for linea in diagnostico.splitlines():
                    if linea.strip().startswith("QUERY:"):
                        q = linea.replace("QUERY:", "").strip()
                        if q:
                            queries.append(q)

                if not queries:
                    queries = [
                        f"EA FC 27 best meta players under {monedas} coins futbin",
                        f"EA FC 27 meta squad upgrades {fecha_hoy} fut.gg",
                        f"EA FC 27 cheapest meta players {plataforma} futbin"
                    ]

            # PASO 2: Buscar en vivo en FUTBIN y FUT.GG usando Tavily
            with st.spinner("2/2 Consultando precios y cartas reales en FUTBIN y FUT.GG..."):
                resultados_web = []
                fuentes_unicas = {}

                for q in queries[:3]:
                    res = tavily.search(
                        query=q,
                        search_depth="basic",
                        max_results=4,
                        include_domains=["futbin.com", "fut.gg", "ea.com", "fifauteam.com"]
                    )
                    for item in res.get("results", []):
                        titulo = item.get("title", "")
                        url = item.get("url", "")
                        contenido_web = item.get("content", "")
                        resultados_web.append(f"- [{titulo}]({url}): {contenido_web}")
                        if url:
                            fuentes_unicas[url] = titulo or url

                contexto_mercado = "\n".join(resultados_web) if resultados_web else "No se encontraron resultados directos."

                # PASO 3: Generar recomendaciones finales basadas en los datos reales encontrados
                prompt_final = f"""
                FECHA ACTUAL: {datetime.now().strftime("%d de %B de %Y")}.
                Eres un asesor competitivo de EA Sports FC 27 Ultimate Team (nivel Rango 1-3 en FUT Champions).

                DIAGNÓSTICO DE LA PLANTILLA ACTUAL DEL USUARIO:
                {diagnostico}

                DATOS REALES EN VIVO EXTRAÍDOS DE FUTBIN / FUT.GG HOY:
                {contexto_mercado}

                PARÁMETROS DEL USUARIO:
                - Plataforma: {plataforma}
                - Presupuesto disponible: {monedas:,} monedas
                - ¿Considerar venta de titulares transferibles (-5% EA Tax)?: {"Sí" if vender_actuales else "No"}
                - Notas adicionales: {texto_plantilla}
                - Prioridad: {prioridad if prioridad else "Mejorar los puntos más débiles"}

                INSTRUCCIONES ESTRICTAS:
                1. Basa tus recomendaciones en los datos reales de EA FC 27 extraídos arriba y cartas confirmadas existentes a fecha de {datetime.now().strftime("%B %Y")}.
                2. PROHIBIDO mencionar cartas de juegos anteriores (FC 25/FC 26) o eventos futuros que aún no salen en {datetime.now().strftime("%B %Y")} (nada de TOTS ni FUTTIES).
                3. Para cada uno de los 2 o 3 puestos más débiles, recomienda 2 opciones concretas dentro de {monedas:,} monedas:
                   - **Opción 1 (Mejor Calidad/Precio Meta en FC 27)**
                   - **Opción 2 (Alternativa de Química / Estelar en presupuesto)**
                4. Para cada carta incluye:
                   - **Nombre, Versión exacta y Precio aprox.** en {plataforma}
                   - **Stats clave y PlayStyles+:** (Ritmo, Reacciones, Compostura, PlayStyles+ clave, Pierna Mala/Skills)
                   - **Química:** Cómo encaja con los jugadores actuales de su plantilla.
                5. Cierra con un **Resumen de Compra** exacto (qué comprar, cuánto cuesta en total y cuántas monedas sobran).
                """

                cont_final = [prompt_final]
                if imagen:
                    cont_final.append(imagen)

                respuesta_final = llamar_gemini(client, cont_final, temp=0.25)

            st.success("✅ ¡Análisis completado con datos en vivo de FUTBIN / FUT.GG!")
            st.markdown("---")
            st.markdown(respuesta_final)

            if fuentes_unicas:
                with st.expander("🔗 Fuentes reales consultadas en FUTBIN / FUT.GG"):
                    for u, t in fuentes_unicas.items():
                        st.markdown(f"- [{t}]({u})")

        except Exception as e:
            st.error(f"Ocurrió un error al analizar: {e}")
