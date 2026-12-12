import os
import urllib.parse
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
    
    /* Evita auto-zoom en iPhone y Android */
    input, textarea, select, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
        font-size: 16px !important;
        color: #FFFFFF !important;
        background-color: rgba(15, 23, 42, 0.85) !important;
    }

    /* Estilo para etiquetas seleccionadas en multiselect (PlayStyles y Posiciones) */
    span[data-baseweb="tag"] {
        background-color: rgba(16, 185, 129, 0.25) !important;
        border: 1px solid rgba(52, 211, 153, 0.5) !important;
        color: #ECFDF5 !important;
        border-radius: 8px !important;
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

# --- 3. POSICIONES Y PLAYSTYLES DESEADOS ---
st.subheader("🎯 3. Posiciones y PlayStyles Buscados")

POSICIONES_LISTA = [
    "Portero (POR / GK)",
    "Defensa Central (DFC / CB)",
    "Laterales (LD / LI / RB / LB)",
    "Mediocentro Defensivo (MCD / CDM)",
    "Mediocentro (MC / CM)",
    "Mediocentro Ofensivo (MCO / CAM)",
    "Extremos / Volantes (ED / EI / MD / MI)",
    "Delanteros (DC / SD / ST / CF)"
]

PLAYSTYLES_LISTA = [
    # Tiro
    "Finesse Shot (Tiro de Calidad)",
    "Power Shot (Tiro Potente)",
    "Trivela",
    "Low Driven Shot (Tiro Raso)",
    "Dead Ball (Balón Parado)",
    "Chip Shot (Vaselina)",
    # Pase
    "Incisive Pass (Pase Incisivo)",
    "Pinged Pass (Pase con Empeine)",
    "Tiki Taka",
    "Long Ball Pass (Pase Largo)",
    "Whipped Pass (Centro con Rosca)",
    # Regate y Ritmo
    "Quick Step (Paso Rápido)",
    "Rapid (Veloz)",
    "Technical (Técnico)",
    "First Touch (Primer Toque)",
    "Trickster (Clase)",
    "Press Proven (Anti-Presión)",
    # Defensa y Físico
    "Intercept (Interceptor)",
    "Anticipate (Anticipación)",
    "Jockey (Encimador)",
    "Bruiser (Leñador / Físico)",
    "Block (Bloqueo)",
    "Slide Tackle (Entrada)",
    "Aerial (Juego Aéreo)",
    "Relentless (Implacable)",
    # Portero
    "Far Reach (Estirada)",
    "Footwork (Juego de Pies)",
    "Rush Out (Salida Rápida)",
    "Deflector (Despeje)"
]

posiciones_elegidas = st.multiselect(
    "📌 ¿Qué posiciones necesitas reforzar? (opcional, si lo dejas vacío detecta las más débiles)",
    options=POSICIONES_LISTA,
    placeholder="Selecciona una o varias posiciones..."
)

c_ps1, c_ps2 = st.columns(2)
with c_ps1:
    playstyles_plus = st.multiselect(
        "🌟 PlayStyle+ (Dorado)",
        options=PLAYSTYLES_LISTA,
        placeholder="Ej. Intercept+, Finesse+..."
    )
with c_ps2:
    playstyles_plata = st.multiselect(
        "⚪ PlayStyles Plata (Base)",
        options=PLAYSTYLES_LISTA,
        placeholder="Ej. Relentless, Tiki Taka..."
    )

with st.expander("✍️ Notas extra (intransferibles, formación o liga)", expanded=False):
    texto_plantilla = st.text_area(
        "Jugadores intransferibles / formación:",
        placeholder="Ej: 4-2-1-3. Courtois y Saliba son intransferibles...",
        height=75
    )
    prioridad = st.text_input(
        "Otras preferencias (química, nacionalidad, 5★ pierna mala...):",
        placeholder="Ej: Que dé química con LaLiga o Premier League"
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

# --- 4. BOTÓN DE ANÁLISIS ---
st.write("")
if st.button("🚀 Analizar Equipo en FUTBIN / FUT.GG"):
    if not api_key:
        st.error("⚠️ Falta configurar tu Gemini API Key.")
    elif not tavily_key:
        st.error("⚠️ Falta configurar tu Tavily API Key gratuita (tavily.com).")
    elif not imagen and not texto_plantilla.strip() and not posiciones_elegidas:
        st.warning("⚠️ Sube una captura de tu plantilla, escribe tus jugadores o selecciona al menos una posición a reforzar.")
    else:
        try:
            client = genai.Client(api_key=api_key)
            tavily = TavilyClient(api_key=tavily_key)
            fecha_hoy = datetime.now().strftime("%d %B %Y")
            mercado_tag = "PS5 Xbox console price" if "PS5" in plataforma else "PC price"

            pos_texto = ", ".join(posiciones_elegidas) if posiciones_elegidas else "Detectar automáticamente los 2 o 3 puestos más débiles de la plantilla"
            ps_plus_texto = ", ".join(playstyles_plus) if playstyles_plus else "Los más meta según la posición"
            ps_plata_texto = ", ".join(playstyles_plata) if playstyles_plata else "Cualquiera que complemente bien"

            # PASO 1: Detectar plantilla y armar búsquedas específicas con Posiciones y PlayStyles
            with st.spinner("1/3 Analizando tu plantilla, posiciones y PlayStyles..."):
                prompt_diagnostico = f"""
                Eres un experto de EA Sports FC 27 Ultimate Team ({fecha_hoy}).
                Analiza la plantilla del usuario (imagen y/o texto) y sus filtros seleccionados:
                - Posiciones solicitadas a reforzar: {pos_texto}
                - PlayStyle+ (Dorado) deseado: {ps_plus_texto}
                - PlayStyles Plata (Base) deseados: {ps_plata_texto}
                - Presupuesto: {monedas:,} monedas ({mercado_tag})
                - Notas: {texto_plantilla} | {prioridad}

                Responde con este formato exacto:
                1. Plantilla actual detectada y formación (si hay imagen o texto).
                2. Puestos exactos a reforzar (respetando obligatoriamente las posiciones elegidas por el usuario si seleccionó alguna).
                3. Escribe exactamente 3 consultas específicas en inglés para buscar cartas meta vigentes en diciembre 2026 dentro de {monedas:,} monedas ({mercado_tag}) que tengan esas posiciones y PlayStyles:
                Formato obligatorio (una por línea empezando con QUERY:):
                QUERY: FC 27 best [posicion en ingles] [playstyle clave en ingles] under {monedas} coins {mercado_tag} futbin
                QUERY: FC 27 [posicion en ingles] meta players december 2026 fut.gg
                QUERY: FC 27 best [posicion/liga] cards {mercado_tag} futbin
                """
                cont_diag = [prompt_diagnostico]
                if imagen:
                    cont_diag.append(imagen)

                diagnostico = llamar_gemini(client, cont_diag, temp=0.2)

                queries = [
                    linea.replace("QUERY:", "").strip()
                    for linea in diagnostico.splitlines()
                    if linea.strip().startswith("QUERY:") and linea.replace("QUERY:", "").strip()
                ]
                if not queries:
                    queries = [
                        f"FC 27 best meta players {pos_texto} under {monedas} coins {mercado_tag} futbin",
                        f"FC 27 meta upgrades december 2026 fut.gg",
                        f"FC 27 best value meta cards {mercado_tag} futbin"
                    ]

            # PASO 2: Búsqueda avanzada en FUTBIN y FUT.GG
            with st.spinner("2/3 Buscando cartas con esos PlayStyles y precios en FUTBIN / FUT.GG..."):
                resultados_web = []
                fuentes_unicas = {}

                for q in queries[:3]:
                    res = tavily.search(
                        query=q,
                        search_depth="advanced",
                        days=7,
                        max_results=5,
                        include_domains=["futbin.com", "fut.gg", "fifauteam.com"]
                    )
                    if len(res.get("results", [])) < 2:
                        res = tavily.search(
                            query=q,
                            search_depth="advanced",
                            max_results=5,
                            include_domains=["futbin.com", "fut.gg", "fifauteam.com"]
                        )

                    for item in res.get("results", []):
                        titulo = item.get("title", "")
                        url = item.get("url", "")
                        contenido_web = item.get("content", "")[:700]
                        resultados_web.append(f"- [{titulo}]({url}): {contenido_web}")
                        if url:
                            fuentes_unicas[url] = titulo or url

                contexto_mercado = "\n".join(resultados_web) if resultados_web else "Sin resultados directos."

            # PASO 3: Recomendaciones finales
            with st.spinner("3/3 Cruzando PlayStyles+, química y presupuesto..."):
                prompt_final = f"""
                FECHA ACTUAL: {fecha_hoy}.
                Eres un asesor competitivo de EA Sports FC 27 Ultimate Team (nivel FUT Champions).

                DIAGNÓSTICO DE PLANTILLA:
                {diagnostico}

                DATOS EXTRAÍDOS DE FUTBIN / FUT.GG:
                {contexto_mercado}

                PARÁMETROS DEL USUARIO:
                - Plataforma: {plataforma} (usa SOLO precios de {plataforma}).
                - Presupuesto disponible: {monedas:,} monedas
                - ¿Sumar venta de titulares transferibles (-5% EA Tax)?: {"Sí" if vender_actuales else "No"}
                - Posiciones a reforzar: {pos_texto}
                - PlayStyle+ (Dorado) exigido/preferido: {ps_plus_texto}
                - PlayStyles Plata (Base) exigidos/preferidos: {ps_plata_texto}
                - Notas: {texto_plantilla}
                - Preferencias extra: {prioridad}

                INSTRUCCIONES:
                1. Prioriza cartas reales de EA FC 27 que coincidan con las posiciones ({pos_texto}) y que cuenten con los PlayStyle+ ({ps_plus_texto}) y PlayStyles Plata ({ps_plata_texto}) solicitados. Si una carta no tiene exactamente todos, indícalo con claridad y explica cuáles sí tiene.
                2. PROHIBIDO mencionar cartas de juegos pasados (FC 25/FC 26) o promos futuras que aún no salen en {fecha_hoy}.
                3. Para cada puesto seleccionado (o detectado), da 2 opciones claras dentro de {monedas:,} monedas:
                   - **Opción 1 (Mejor Calidad/Precio con los PlayStyles buscados)**
                   - **Opción 2 (Alternativa de Química / Estelar en presupuesto)**
                4. Para cada carta incluye:
                   - **Nombre, Versión exacta y Rango de Precio aprox.** en {plataforma}
                   - **PlayStyles+ (Dorado) y PlayStyles Plata destacados**
                   - **Stats clave:** (Ritmo, Reacciones, Compostura, Pierna Mala/Skills, Aceleración)
                   - **Química:** Cómo encaja con su equipo actual.
                5. Cierra con un **Resumen de Compra** exacto (qué comprar, gasto estimado y monedas sobrantes).
                6. AL FINAL DEL TODO, agrega una sección oculta exacta con los nombres limpios de los jugadores recomendados (uno por línea empezando con PLAYER:) para generar botones de verificación en vivo:
                PLAYER: Nombre Apellido
                """

                cont_final = [prompt_final]
                if imagen:
                    cont_final.append(imagen)

                respuesta_cruda = llamar_gemini(client, cont_final, temp=0.2)

                lineas_visibles = []
                jugadores_recomendados = []
                for linea in respuesta_cruda.splitlines():
                    if linea.strip().startswith("PLAYER:"):
                        nombre = linea.replace("PLAYER:", "").strip()
                        if nombre and nombre not in jugadores_recomendados:
                            jugadores_recomendados.append(nombre)
                    else:
                        lineas_visibles.append(linea)

                texto_mostrar = "\n".join(lineas_visibles).strip()

            st.success("✅ ¡Análisis completado!")
            st.caption("💡 Nota: Los precios en Ultimate Team fluctúan minuto a minuto; usa los enlaces directos abajo para ver el precio exacto al segundo.")
            st.markdown("---")
            st.markdown(texto_mostrar)

            if jugadores_recomendados:
                st.markdown("---")
                st.subheader("🔎 Verificar Precio Exacto en Vivo (1 clic)")
                for jug in jugadores_recomendados:
                    q_encoded = urllib.parse.quote(jug)
                    url_futbin = f"
