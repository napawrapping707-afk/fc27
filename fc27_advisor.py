import os
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types

# Configuración optimizada para pantalla móvil (layout centered)
st.set_page_config(
    page_title="FC 27 Squad Advisor",
    page_icon="⚽",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Estilos CSS ligeros para botones grandes y táctiles en celular
st.markdown("""
    <style>
    .stButton>button {
        height: 3.2em;
        font-size: 1.1em;
        font-weight: bold;
        border-radius: 12px;
    }
    </style>
""", unsafe_allow_html=True)

st.title("⚽ FC 27 Squad Advisor")
st.caption("Recomendaciones meta basadas en FUT.GG y FUTBIN ajustadas a tus monedas.")

# --- OBTENER API KEY (Desde Streamlit Secrets, variable de entorno o input) ---
api_key = ""
if "GEMINI_API_KEY" in st.secrets:
    api_key = st.secrets["GEMINI_API_KEY"]
elif os.environ.get("GEMINI_API_KEY"):
    api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    with st.expander("🔑 Configurar Gemini API Key", expanded=True):
        api_key = st.text_input("Pega tu API Key aquí:", type="password")

# --- 1. PRESUPUESTO Y PLATAFORMA (Arriba para acceso rápido en móvil) ---
st.subheader("💰 1. Tu Presupuesto")

c1, c2 = st.columns([2, 1])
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
        "Mercado",
        ["PS5 / Xbox", "PC"],
        index=0
    )

st.info(f"Presupuesto activo: **{monedas:,} monedas** ({plataforma})")

vender_actuales = st.toggle(
    "Incluir monedas de venta de mis titulares transferibles (menos 5% EA Tax)",
    value=True
)

# --- 2. TU PLANTILLA ---
st.subheader("📸 2. Tu Equipo")
uploaded_file = st.file_uploader(
    "Sube captura de la Companion App o PS5",
    type=["png", "jpg", "jpeg", "webp"]
)

if uploaded_file is not None:
    imagen = Image.open(uploaded_file)
    st.image(imagen, caption="Plantilla lista para analizar", use_container_width=True)
else:
    imagen = None

with st.expander("✍️ Agregar detalles, intransferibles o qué quieres mejorar", expanded=True):
    texto_plantilla = st.text_area(
        "Jugadores intransferibles / formación (opcional si subiste foto):",
        placeholder="Ej: 4-2-1-3. Courtois y Saliba son intransferibles...",
        height=85
    )
    prioridad = st.text_input(
        "¿Qué posición quieres mejorar o qué estilo buscas?",
        placeholder="Ej: Un MCD rápido con Intercept+ o mejorar mi delantero"
    )

# --- 3. ANÁLISIS ---
if st.button("🚀 Buscar Mejoras en FUTBIN / FUT.GG", type="primary", use_container_width=True):
    if not api_key:
        st.error("⚠️ Falta tu Gemini API Key.")
    elif not imagen and not texto_plantilla.strip():
        st.warning("⚠️ Sube una captura de tu equipo o escribe tus jugadores.")
    else:
        with st.spinner("Revisando precios actuales, PlayStyles+ y meta de FC 27..."):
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
