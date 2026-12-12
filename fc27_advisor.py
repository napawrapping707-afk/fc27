import os
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types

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

    /* Fondo principal: Estadio nocturno sutil con degradado oscuro para no saturar */
    .stApp {
        background: 
            linear-gradient(180deg, rgba(10, 14, 23, 0.84) 0%, rgba(13, 20, 33, 0.88) 50%, rgba(8, 12, 20, 0.94) 100%),
            url("https://images.unsplash.com/photo-1518091043764-c1c4e30a2bd8?auto=format&fit=crop&w=1400&q=80");
        background-size: cover;
        background-position: center top;
        background-attachment: fixed;
        color: #F8FAFC;
    }

    /* Contenedor principal con efecto cristal esmerilado (legibilidad garantizada) */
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

    /* Textos y títulos con alto contraste */
    h1, h2, h3, p, label, .stMarkdown {
        color: #F1F5F9 !important;
    }
    
    /* Evita el auto-zoom en iPhone y Android al tocar inputs (mínimo 16px) */
    input, textarea, select, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
        font-size: 16px !important;
        color: #FFFFFF !important;
        background-color: rgba(15, 23, 42, 0.85) !important;
    }

    /* Caja de subida de archivos más limpia en móvil */
    [data-testid="stFileUploader"] {
        background-color: rgba(15, 23, 42, 0.65);
        border: 1px dashed rgba(56, 189, 248, 0.45);
        border-radius: 14px;
        padding: 0.5rem;
    }

    /* Expanders y alertas con fondo oscuro translúcido */
    [data-testid="stExpander"], [data-testid="stAlert"] {
        background-color: rgba(15, 23, 42, 0.78) !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        border-radius: 14px !important;
    }

    /* Botón principal táctil estilo FC Ultimate Team */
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

    /* Ocultar menú superior innecesario de Streamlit en celular */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {background: transparent !important;}
    </style>
""", unsafe_allow_html=True)

# --- ENCABEZADO ---
st.title("⚽ FC 27 Squad Advisor")
st.caption("Fichajes meta basados en FUT.GG y FUTBIN ajustados a tu presupuesto.")

# --- OBTENER API KEY ---
api_key = ""
if "GEMINI_API_KEY" in st.secrets:
    api_key = st.secrets["GEMINI_API_KEY"]
elif os.environ.get("GEMINI_API_KEY"):
    api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    with st.expander("🔑 Configurar Gemini API Key", expanded=True):
        api_key = st.text_input("Pega tu API Key aquí:", type="password")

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

# --- 3. BOTÓN DE ANÁLISIS ---
st.write("")
if st.button("🚀 Analizar Equipo en FUTBIN / FUT.GG"):
    if not api_key:
        st.error("⚠️ Falta configurar tu Gemini API Key.")
    elif not imagen and not texto_plantilla.strip():
        st.warning("⚠️ Sube una captura de tu plantilla o escribe tus jugadores.")
    else:
        with st.spinner("Consultando precios actuales, PlayStyles+ y meta de FC 27..."):
            try:
                client = genai.Client(api_key=api_key)
                
                prompt = f"""
                Eres un asesor competitivo de EA Sports FC 27 Ultimate Team (nivel Rango 1-3 en FUT Champions).
                Analiza la plantilla del usuario y sugiere las mejores compras reales según el mercado actual.

                DATOS DEL USUARIO:
                - Plataforma: {plataforma}
                - Presupuesto disponible: {monedas:,} monedas
                - ¿Considerar venta de titulares transferibles (descontando 5% impuesto EA)?: {"Sí" if vender_actuales else "No"}
                - Notas de plantilla: {texto_plantilla if texto_plantilla else "Analizar imagen adjunta"}
                - Prioridad: {prioridad if prioridad else "Mejorar los puntos más débiles frente al meta"}

                REGLAS DE RESPUESTA (Optimizada para lectura rápida en pantalla de celular):
                1. Toma como referencia valores de mercado, stats in-game y PlayStyles+ de FUTBIN y FUT.GG en FC 27.
                2. Detecta los 2 o 3 puestos más débiles de la plantilla.
                3. Para cada puesto, da 2 opciones claras dentro del presupuesto de {monedas:,} monedas:
                   - **Opción 1 (Mejor Calidad/Precio Meta)**
                   - **Opción 2 (Top Estelar dentro del presupuesto o Ganga de Química)**
                4. En cada carta indica con viñetas cortas y claras:
                   - **Carta exacta y Precio aprox.** en {plataforma}
                   - **Stats clave y PlayStyles+:** (Pace, Reacciones, Compostura, Intercept+, Finesse+, Incisive+, tipo de Aceleración, Pierna Mala/Skills)
                   - **Química:** Cómo encaja con el equipo actual.
                5. Cierra con un **Resumen de Compra** exacto (qué comprar, cuánto cuesta en total y cuántas monedas sobran).
                """

                contenido = [prompt]
                if imagen:
                    contenido.append(imagen)

                # Intentar primero con búsqueda web; si la cuota gratuita la bloquea (429), usar respaldo directo
                intentos = [
                    ("gemini-3.5-flash-lite", True),
                    ("gemini-3.5-flash", True),
                    ("gemini-3.5-flash-lite", False),
                    ("gemini-3.5-flash", False),
                ]

                response = None
                ultimo_error = None
                uso_busqueda = False

                for modelo_nombre, usar_search in intentos:
                    try:
                        config = types.GenerateContentConfig(
                            tools=[{"google_search": {}}] if usar_search else None,
                            temperature=0.3
                        )
                        response = client.models.generate_content(
                            model=modelo_nombre,
                            contents=contenido,
                            config=config
                        )
                        uso_busqueda = usar_search
                        break
                    except Exception as err:
                        ultimo_error = err
                        if "429" in str(err) or "404" in str(err) or "RESOURCE_EXHAUSTED" in str(err):
                            continue
                        raise err

                if response is None:
                    raise ultimo_error

                st.success("✅ ¡Análisis completado!")
                if not uso_busqueda:
                    st.caption("ℹ️ Ejecutado en modo estándar (cuota gratuita de búsqueda web agotada por hoy).")
                st.markdown("---")
                st.markdown(response.text)

            except Exception as e:
                st.error(f"Ocurrió un error al analizar: {e}")
