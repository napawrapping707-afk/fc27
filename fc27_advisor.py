import os
import urllib.parse
from datetime import datetime
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from tavily import TavilyClient
from datos_fc27 import POSICIONES_LISTA, PLAYSTYLES_LISTA

st.set_page_config(
    page_title="FC 27 Squad Advisor",
    page_icon="⚽",
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.markdown("""
    <style>
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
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
    h1, h2, h3, p, label, .stMarkdown { color: #F1F5F9 !important; }
    input, textarea, select, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
        font-size: 16px !important;
        color: #FFFFFF !important;
        background-color: rgba(15, 23, 42, 0.85) !important;
    }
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
        color: #090D16 !important;
        background: linear-gradient(135deg, #34D399 0%, #10B981 100%) !important;
        border: none !important;
        border-radius: 14px !important;
        box-shadow: 0 4px 15px rgba(16, 185, 129, 0.35);
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {background: transparent !important;}
    </style>
""", unsafe_allow_html=True)

st.title("⚽ FC 27 Squad Advisor")
st.caption("Fichajes meta en tiempo real desde FUT.GG y FUTBIN ajustados a tus monedas.")

api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
tavily_key = st.secrets.get("TAVILY_API_KEY", os.environ.get("TAVILY_API_KEY", ""))

if not api_key or not tavily_key:
    with st.expander("🔑 Configurar API Keys (Gemini + Tavily)", expanded=True):
        if not api_key:
            api_key = st.text_input("Gemini API Key (AIzaSy...):", type="password")
        if not tavily_key:
            tavily_key = st.text_input("Tavily API Key gratis (tvly-...):", type="password")

st.subheader("💰 1. Presupuesto y Mercado")
c1, c2 = st.columns([3, 2])
with c1:
    monedas = st.number_input("Monedas disponibles", min_value=0, max_value=50_000_000, value=250000, step=10000, format="%d")
with c2:
    plataforma = st.selectbox("Plataforma", ["PS5 / Xbox", "PC"], index=0)

st.info(f"Presupuesto activo: **{monedas:,} monedas** · Mercado **{plataforma}**")
vender_actuales = st.toggle("Sumar monedas de venta de mis titulares transferibles (-5% EA Tax)", value=True)

st.subheader("📸 2. Tu Plantilla")
uploaded_file = st.file_uploader("Sube captura de Companion App, Web App o consola", type=["png", "jpg", "jpeg", "webp"])
imagen = Image.open(uploaded_file) if uploaded_file is not None else None
if imagen:
    st.image(imagen, caption="Plantilla cargada", use_container_width=True)

st.subheader("🎯 3. Posiciones y PlayStyles Buscados")
posiciones_elegidas = st.multiselect(
    "📌 ¿Qué posiciones necesitas reforzar? (vacío = detecta las más débiles)",
    options=POSICIONES_LISTA,
    placeholder="Selecciona una o varias posiciones..."
)

c_ps1, c_ps2 = st.columns(2)
with c_ps1:
    playstyles_plus = st.multiselect("🌟 PlayStyle+ (Dorado)", options=PLAYSTYLES_LISTA, placeholder="Ej. Intercept+, Finesse+...")
with c_ps2:
    playstyles_plata = st.multiselect("⚪ PlayStyles Plata (Base)", options=PLAYSTYLES_LISTA, placeholder="Ej. Relentless, Tiki Taka...")

with st.expander("✍️ Notas extra (intransferibles, formación o liga)", expanded=False):
    texto_plantilla = st.text_area("Jugadores intransferibles / formación:", placeholder="Ej: 4-2-1-3. Courtois y Saliba intransferibles...", height=75)
    prioridad = st.text_input("Otras preferencias (química, nacionalidad, 5★ pierna mala...):", placeholder="Ej: Que dé química con LaLiga")

def llamar_gemini(client, contenidos, temp=0.2):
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

st.write("")
if st.button("🚀 Analizar Equipo en FUTBIN / FUT.GG"):
    if not api_key or not tavily_key:
        st.error("⚠️ Faltan configurar tus API Keys (Gemini y Tavily).")
    elif not imagen and not texto_plantilla.strip() and not posiciones_elegidas:
        st.warning("⚠️ Sube una captura, escribe tus jugadores o elige al menos una posición.")
    else:
        try:
            client = genai.Client(api_key=api_key)
            tavily = TavilyClient(api_key=tavily_key)
            fecha_hoy = datetime.now().strftime("%d %B %Y")
            mercado_tag = "PS5 Xbox console price" if "PS5" in plataforma else "PC price"

            pos_texto = ", ".join(posiciones_elegidas) if posiciones_elegidas else "Detectar los 2 o 3 puestos más débiles"
            ps_plus_texto = ", ".join(playstyles_plus) if playstyles_plus else "Los más meta según la posición"
            ps_plata_texto = ", ".join(playstyles_plata) if playstyles_plata else "Cualquiera que complemente bien"

            with st.spinner("1/3 Analizando tu plantilla, posiciones y PlayStyles..."):
                prompt_diag = (
                    f"Experto de EA Sports FC 27 Ultimate Team ({fecha_hoy}).\n"
                    f"Posiciones a reforzar: {pos_texto} | PlayStyle+: {ps_plus_texto} | PlayStyles Plata: {ps_plata_texto}\n"
                    f"Presupuesto: {monedas:,} monedas ({mercado_tag}) | Notas: {texto_plantilla} | {prioridad}\n"
                    "1. Lista plantilla actual y formación.\n"
                    "2. Puestos exactos a reforzar (respetando obligatoriamente las posiciones elegidas si hay).\n"
                    "3. Escribe 3 búsquedas en inglés (una por línea empezando con QUERY:):\n"
                    f"QUERY: FC 27 best [posicion] [playstyle] under {monedas} coins {mercado_tag} futbin\n"
                    "QUERY: FC 27 [posicion] meta players december 2026 fut.gg\n"
                    f"QUERY: FC 27 best [posicion/liga] cards {mercado_tag} futbin\n"
                )
                cont_diag = [prompt_diag, imagen] if imagen else [prompt_diag]
                diagnostico = llamar_gemini(client, cont_diag, temp=0.2)

                queries = [l.replace("QUERY:", "").strip() for l in diagnostico.splitlines() if l.strip().startswith("QUERY:")]
                if not queries:
                    queries = [f"FC 27 best meta players under {monedas} coins {mercado_tag} futbin", "FC 27 meta upgrades december 2026 fut.gg"]

            with st.spinner("2/3 Buscando cartas y precios en FUTBIN / FUT.GG..."):
                resultados_web, fuentes_unicas = [], {}
                for q in queries[:3]:
                    res = tavily.search(query=q, search_depth="advanced", days=7, max_results=5, include_domains=["futbin.com", "fut.gg", "fifauteam.com"])
                    if len(res.get("results", [])) < 2:
                        res = tavily.search(query=q, search_depth="advanced", max_results=5, include_domains=["futbin.com", "fut.gg", "fifauteam.com"])
                    for item in res.get("results", []):
                        url = item.get("url", "")
                        resultados_web.append(f"- [{item.get('title', '')}]({url}): {item.get('content', '')[:700]}")
                        if url:
                            fuentes_unicas[url] = item.get("title", "") or url
                contexto_mercado = "\n".join(resultados_web) if resultados_web else "Sin resultados directos."

            with st.spinner("3/3 Cruzando PlayStyles+, química y presupuesto..."):
                prompt_final = (
                    f"FECHA ACTUAL: {fecha_hoy}. Asesor competitivo EA Sports FC 27 Ultimate Team.\n"
                    f"DIAGNÓSTICO:\n{diagnostico}\n\nDATOS FUTBIN/FUT.GG:\n{contexto_mercado}\n\n"
                    f"Plataforma: {plataforma} (SOLO precios de {plataforma}) | Presupuesto: {monedas:,} monedas | "
                    f"Venta titulares (-5%): {'Sí' if vender_actuales else 'No'}\n"
                    f"Posiciones: {pos_texto} | PlayStyle+: {ps_plus_texto} | PlayStyles Plata: {ps_plata_texto}\n"
                    f"Notas: {texto_plantilla} | Extra: {prioridad}\n\n"
                    "INSTRUCCIONES:\n"
                    f"1. Prioriza cartas reales de EA FC 27 en ({pos_texto}) con los PlayStyle+ ({ps_plus_texto}) y Plata ({ps_plata_texto}) pedidos.\n"
                    f"2. PROHIBIDO cartas de FC 25/26 o promos futuras no lanzadas en {fecha_hoy}.\n"
                    f"3. Da 2 opciones por puesto dentro de {monedas:,} monedas (Opción 1 Calidad/Precio y Opción 2 Alternativa/Estelar), indicando: Carta, Versión, Rango de Precio, PlayStyles+ y Plata, Stats clave y Química.\n"
                    "4. Cierra con Resumen de Compra exacto (gasto estimado y sobrante).\n"
                    "5. AL FINAL, lista los nombres limpios (uno por línea empezando con PLAYER:):\nPLAYER: Nombre Apellido\n"
                )
                cont_final = [prompt_final, imagen] if imagen else [prompt_final]
                respuesta_cruda = llamar_gemini(client, cont_final, temp=0.2)

                lineas_visibles, jugadores_rec = [], []
                for linea in respuesta_cruda.splitlines():
                    if linea.strip().startswith("PLAYER:"):
                        nombre = linea.replace("PLAYER:", "").strip()
                        if nombre and nombre not in jugadores_rec:
                            jugadores_rec.append(nombre)
                    else:
                        lineas_visibles.append(linea)

            st.success("✅ ¡Análisis completado!")
            st.caption("💡 Verifica el precio exacto al segundo con los botones directos de abajo.")
            st.markdown("---")
            st.markdown("\n".join(lineas_visibles).strip())

            if jugadores_rec:
                st.markdown("---")
                st.subheader("🔎 Verificar Precio Exacto en Vivo (1 clic)")
                for jug in jugadores_rec:
                    q_enc = urllib.parse.quote(jug)
                    st.markdown(f"**{jug}** → [Ver en FUTBIN](https://www.futbin.com/27/players?page=1&search={q_enc}) · [Ver en FUT.GG](https://www.fut.gg/players/?name={q_enc})")

            if fuentes_unicas:
                with st.expander("🔗 Fuentes web consultadas"):
                    for u, t in fuentes_unicas.items():
                        st.markdown(f"- [{t}]({u})")
        except Exception as e:
            st.error(f"Ocurrió un error al analizar: {e}")
