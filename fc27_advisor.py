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
    "Finesse Shot (Tiro de Calidad)",
    "Power Shot (Tiro Potente)",
    "Trivela",
    "Low Driven Shot (Tiro Raso)",
    "Dead Ball (Balón Parado)",
    "Chip Shot (Vaselina)",
    "Incisive Pass (Pase Incisivo)",
    "Pinged Pass (Pase con Empeine)",
