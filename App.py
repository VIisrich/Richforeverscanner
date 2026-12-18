import os
import re
import io
import base64
from datetime import date

import streamlit as st
from PIL import Image
from openai import OpenAI

# ==============================================================================
# CONFIG
# ==============================================================================
st.set_page_config(
    page_title="RichforeverAI - RichforeverScanner",
    page_icon="logo.png",
    layout="centered",
    initial_sidebar_state="expanded",
)

SL_POINTS = 150          # fixed stop loss (points)
MAX_TP_POINTS = 900      # maximum take profit distance (points)
MODEL = "anthropic/claude-sonnet-5.5"   # testing model; swap to "openai/gpt-6.2-sol" to compare
TIMEFRAMES = ["Weekly", "Daily", "4H", "1H", "15M", "5M", "1M"]

# ==============================================================================
# STYLE
# ==============================================================================
def get_base64_image(path: str) -> str:
    if os.path.exists(path):
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return ""

CSS = """
<link rel="apple-touch-icon" href="__ICON__">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="RichforeverAI">
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background: radial-gradient(circle at 15% 0%, #1a1030 0%, #0b0c14 45%, #08090f 100%); color: #eef0f6; }
.rf-hero { text-align:center; padding:1.4rem 1rem 1.6rem 1rem; margin-bottom:1.2rem; border-radius:18px;
  background: linear-gradient(135deg, rgba(255,51,51,0.14), rgba(122,60,255,0.14)); border:1px solid rgba(255,255,255,0.07); }
.rf-hero h1 { font-size:2.1rem; font-weight:800; margin:0;
  background: linear-gradient(90deg, #ff5b5b, #ff9d5c 45%, #a06bff); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.rf-hero p { margin:0.35rem 0 0 0; color:#9a9fb5; font-size:0.92rem; }
h2, h3 { color:#f3f4fa !important; font-weight:700 !important; }
.stButton>button { width:100%; background:linear-gradient(135deg,#ff3b3b,#ff6a3d); color:white; font-weight:700; border:none;
  border-radius:10px; padding:0.65rem 0; box-shadow:0 4px 14px rgba(255,59,59,0.25); }
.rf-card { background:rgba(255,255,255,0.035); border:1px solid rgba(255,255,255,0.08); border-radius:14px; padding:1.1rem 1.2rem; margin-bottom:0.9rem; }
.rf-card h4 { margin:0 0 0.4rem 0; font-size:1rem; color:#ff9d5c; }
.rf-card p { margin:0; color:#c4c8da; font-size:0.92rem; line-height:1.5; }
.rf-disclaimer-card { background:rgba(255,59,59,0.05); border:1px solid rgba(255,59,59,0.2); border-radius:14px; padding:1rem 1.1rem;
  margin-bottom:0.9rem; font-size:0.85rem; color:#d1d5db; line-height:1.5; }
.rf-disclaimer-card b { color:#ff6a6a; }
section[data-testid="stSidebar"] { background:linear-gradient(180deg,#12101c 0%,#0b0c14 100%); border-right:1px solid rgba(255,255,255,0.06); }
.rf-sidebar-brand { text-align:center; padding:0.6rem 0 1rem 0; }
.rf-sidebar-brand span { font-weight:800; font-size:1.15rem; background:linear-gradient(90deg,#ff5b5b,#a06bff); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.rf-pill { display:inline-block; width:100%; text-align:center; padding:0.45rem 0; border-radius:999px; font-weight:700; font-size:0.82rem; margin-bottom:0.6rem; }
.rf-pill-online { background:rgba(46,204,113,0.14); color:#4fe08a; border:1px solid rgba(46,204,113,0.35); }
.rf-bias-pill { display:inline-block; padding:0.4rem 1rem; border-radius:10px; font-weight:800; font-size:0.9rem; margin-bottom:0.8rem; }
.rf-bias-bullish { background:rgba(46,204,113,0.15); color:#4fe08a; border:1px solid rgba(46,204,113,0.45); }
.rf-bias-bearish { background:rgba(255,59,59,0.15); color:#ff6a6a; border:1px solid rgba(255,59,59,0.45); }
.rf-verdict-banner { display:flex; align-items:center; justify-content:center; gap:0.65rem; padding:1rem 1.2rem; border-radius:12px;
  margin:0.5rem 0 1.3rem 0; font-size:1.4rem; font-weight:800; text-align:center; }
.rf-verdict-sub { display:block; font-size:0.75rem; font-weight:600; opacity:0.75; margin-top:0.15rem; }
.rf-levels-row { display:flex; gap:0.8rem; margin:-0.4rem 0 1rem 0; }
.rf-level-card { flex:1; border-radius:12px; padding:0.75rem 0.9rem; text-align:center; }
.rf-level-label { font-size:0.72rem; font-weight:700; letter-spacing:0.8px; opacity:0.85; margin-bottom:0.3rem; }
.rf-level-value { font-family:'JetBrains Mono', monospace; font-size:1.15rem; font-weight:700; }
.rf-level-sub { font-size:0.7rem; opacity:0.7; margin-top:0.15rem; }
.rf-level-en { background:rgba(160,107,255,0.12); border:1px solid rgba(160,107,255,0.4); color:#c4a4ff; }
.rf-level-sl { background:rgba(255,59,59,0.12); border:1px solid rgba(255,59,59,0.4); color:#ff6a6a; }
.rf-level-tp { background:rgba(46,204,113,0.12); border:1px solid rgba(46,204,113,0.4); color:#4fe08a; }
</style>
"""
st.markdown(CSS.replace("__ICON__", get_base64_image("logo.png")), unsafe_allow_html=True)

# ==============================================================================
# OPENROUTER
# ==============================================================================
def get_api_key() -> str:
    try:
        return st.secrets.get("OPENROUTER_API_KEY", os.getenv("OPENROUTER_API_KEY", ""))
    except Exception:
        return os.getenv("OPENROUTER_API_KEY", "")

def get_client() -> OpenAI:
    key = get_api_key()
    if not key:
        raise RuntimeError("OpenRouter API key not configured. Add OPENROUTER_API_KEY to your Streamlit secrets.")
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)

def load_and_optimize_image(uploaded_file) -> Image.Image:
    img = Image.open(uploaded_file)
    img.thumbnail((1400, 1400))  # larger than before so price labels stay readable
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        return bg
    return img.convert("RGB") if img.mode != "RGB" else img

def to_data_uri(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def analyze_text_model(prompt: str) -> str:
    client = get_client()
    try:
        r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}], temperature=0.0)
        if r and r.choices and r.choices[0].message.content:
            return r.choices[0].message.content
    except Exception as e:
        raise Exception(f"RichforeverAI text error: {e}")
    return "Failed to fetch market overview."

def analyze_charts(images: list, prompt: str) -> str:
    """images: list of (filename, PIL image); model auto-detects symbol and timeframe"""
    client = get_client()
    content = [{"type": "text", "text": prompt}]
    for i, (name, img) in enumerate(images, start=1):
        content.append({"type": "text", "text": f"--- Chart #{i} (filename: {name}) — auto-detect the symbol and timeframe from the image header/axis ---"})
        content.append({"type": "image_url", "image_url": {"url": to_data_uri(img)}})
    try:
        st.toast("Processing charts via RichforeverAI Engine...", icon="⚡")
        r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": content}], temperature=0.0)
        if r and r.choices and r.choices[0].message.content:
            return r.choices[0].message.content
    except Exception as e:
        raise Exception(f"RichforeverAI scanner error: {e}")
    raise Exception("RichforeverAI scanner returned empty response.")

# ==============================================================================
# STRATEGY PROMPT
# ==============================================================================
STRATEGY_PROMPT = f"""You are an expert ICT-style liquidity analyst built for ANY market instrument (indices like NAS100/US30, metals like XAUUSD, forex, crypto, etc.). The screenshots are NOT pre-labeled: first AUTOMATICALLY detect the trading instrument/symbol and the timeframe (e.g., Weekly, Daily, 4H, 1H, 15M, 5M, 1M) from each image's top-left chart header and time axis, then sort them mentally top-down before analyzing. Analyze the charts using EXACTLY this top-down process and definitions.

DEFINITIONS
- "Unprotected" high/low = an untouched/unswept swing high or low that is NOT itself the sweep of a major resistance/support level. Unswept highs/lows are external liquidity and a draw on price. (Everything said about lows applies equally to highs.)
- "Protected" high/low = a swing that was created by sweeping a significant level (it holds the structure).
- "LRL" = Low Resistance Liquidity: liquidity (unswept highs/lows, unfilled gaps) that price can reach with little opposing structure in the way, so it is the easiest and most likely draw. Prefer targets that are LRL-linked.
- "FVG (Fair Value Gap)" = a 3-candle imbalance where Candle 1's wick and Candle 3's wick do not overlap (bullish: C1 high < C3 low; bearish: C1 low > C3 high), leaving a gap across a strong middle move. Do not call normal price legs, wicks alone, or consolidation ranges FVGs.
- "High Resistance / Exhaustion" = when price repeatedly sweeps lows (or highs) on 1H/15M/5M without expanding far past them. That means liquidity on that side is already taken/drained, raising the odds of a reversal toward the opposite unswept high/low.
- An unswept high/low sitting inside a FILLED FVG is a strong draw on liquidity. Not every FVG matters; weigh it by where the liquidity is.

TOP-DOWN PROCESS
1. WEEKLY (context only, minor weight): trend direction and any nearby external liquidity.
2. DAILY (main bias source): find unswept lows/highs, especially inside filled
