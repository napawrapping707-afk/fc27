import os
from datetime import datetime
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
        with st.spinner("Consultando datos reales en FUTBIN / FUT.GG para EA FC 27..."):
            try:
                client = genai.Client(api_key=api_key)
                fecha_hoy = datetime.now().strftime("%d de %B de %Y")
                
                prompt_con_busqueda = f"""
                FECHA ACTUAL DEL MUNDO REAL: {fecha_hoy}.
                Juego: EA Sports FC 27 Ultimate Team (lanzado en septiembre de 2026).

                Eres un asesor competitivo de EA Sports FC 27 Ultimate Team.
                Analiza la plantilla del usuario y sugiere fichajes REALES que YA EXISTAN en el mercado hoy ({fecha_hoy}).

                DATOS DEL USUARIO:
                - Plataforma: {plataforma}
                - Presupuesto disponible: {monedas:,} monedas
                - ¿Considerar venta de titulares transferibles (-5% impuesto EA)?: {"Sí" if vender_actuales else "No"}
                - Notas de plantilla: {texto_plantilla if texto_plantilla else "Analizar imagen adjunta"}
                - Prioridad: {prioridad if prioridad else "Mejorar los puntos más débiles frente al meta"}

                REGLAS ESTRICTAS DE VERIFICACIÓN (ANTI-ALUCINACIÓN):
                1. USA GOOGLE SEARCH obligatoriamente buscando términos como:
                   - "site:futbin.com/27/players" o "site:fut.gg/players"
                   - "FC 27 promo players December 2026" / "FC 27 meta players {monedas} coins"
                2. PROHIBIDO recomendar cartas de ediciones anteriores (FC 25 / FC 26) o eventos futuros que aún no salen en {fecha_hoy} (NO menciones TOTS, FUTTIES, Shapeshifters ni cartas de primavera/verano).
                3. Solo recomienda cartas cuyo precio y existencia en EA FC 27 hayas confirmado en los resultados de búsqueda de hoy.
                4. Detecta los 2 o 3 puestos más débiles de la plantilla y da 2 opciones reales por puesto dentro de {monedas:,} monedas:
                   - **Opción 1 (Mejor Calidad/Precio Meta en FC 27)**
                   - **Opción 2 (Alternativa de Química / Estelar en presupuesto)**
                5. Indica para cada carta: Nombre, Versión exacta, Precio verificado en {plataforma}, Stats clave, PlayStyles+ y Química.
                6. Cierra con un **Resumen de Compra** exacto con el gasto total y monedas sobrantes.
                """

                prompt_sin_busqueda = f"""
                FECHA ACTUAL DEL MUNDO REAL: {fecha_hoy}.
                Juego: EA Sports FC 27 Ultimate Team.
                AVISO IMPORTANTE: En este momento NO tienes acceso a internet ni a FUTBIN/FUT.GG en vivo.

                DATOS DEL USUARIO:
                - Plataforma: {plataforma}
                - Presupuesto disponible: {monedas:,} monedas
                - Notas de plantilla: {texto_plantilla if texto_plantilla else "Analizar imagen adjunta"}
                - Prioridad: {prioridad if prioridad else "Mejorar puntos débiles"}

                REGLAS ESTRICTAS (SIN INTERNET):
                1. PROHIBIDO inventar precios exactos o mencionar cartas de eventos/promos especiales, ya que no puedes consultar FUTBIN/FUT.GG en vivo y podrías mezclar cartas de años pasados o promos que aún no salen.
                2. Limítate ÚNICAMENTE a recomendar:
                   - Cartas **Oro Únicas (Rare Gold)** meta de la temporada 2026/27 (traspasos actuales 2026/27) cuyos PlayStyles+ base y perfiles sean seguros.
                   - **Heroes o Icons base** clásicos cuya existencia en el juego base es segura.
                   - Qué **PlayStyles+ y perfil de jugador** debe buscar el usuario directamente en los filtros de FUT.GG / FUTBIN para cada posición débil de su equipo dentro de {monedas:,} monedas.
                3. Aclara brevemente al inicio que se muestran perfiles meta base porque la búsqueda en vivo de FUTBIN/FUT.GG no estuvo disponible en esta consulta.
                """

                # Priorizar modelos con soporte de Google Search en nivel gratuito
                intentos = [
                    ("gemini-2.5-flash-lite", True),
                    ("gemini-2.0-flash", True),
                    ("gemini-3.5-flash-lite", True),
                    ("gemini-3.5-flash", True),
                    ("gemini-3.5-flash-lite", False),
                ]

                response = None
                ultimo_error = None
                uso_busqueda = False

                for modelo_nombre, usar_search in intentos:
                    try:
                        contenido = [prompt_con_busqueda if usar_search else prompt_sin_busqueda]
                        if imagen:
                            contenido.append(imagen)

                        config = types.GenerateContentConfig(
                            tools=[{"google_search": {}}] if usar_search else None,
                            temperature=0.2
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
                        err_str = str(err)
                        if any(code in err_str for code in ["429", "404", "400", "RESOURCE_EXHAUSTED", "NOT_FOUND"]):
                            continue
                        raise err

                if response is None:
                    raise ultimo_error

                if uso_busqueda:
                    st.success("✅ ¡Análisis completado con datos en vivo de la web!")
                else:
                    st.warning("⚠️ Tu API Key gratuita bloqueó la búsqueda en vivo (Error 429). Mostrando recomendaciones de cartas base/meta sin promos para evitar datos falsos.")

                st.markdown("---")
                st.markdown(response.text)

                # Mostrar enlaces reales consultados en FUTBIN / FUT.GG si hubo grounding
                if uso_busqueda and response.candidates:
                    meta = getattr(response.candidates[0], "grounding_metadata", None)
                    chunks = getattr(meta, "grounding_chunks", None) if meta else None
                    if chunks:
                        with st.expander("🔗 Fuentes web consultadas (FUTBIN / FUT.GG / Web)"):
                            urls_vistas = set()
                            for c in chunks:
                                web = getattr(c, "web", None)
                                if web and web.uri and web.uri not in urls_vistas:
                                    urls_vistas.add(web.uri)
                                    st.markdown(f"- [{web.title or web.uri}]({web.uri})")

            except Exception as e:
                st.error(f"Ocurrió un error al analizar: {e}")
