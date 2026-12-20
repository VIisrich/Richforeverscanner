import os
import re
import io
import base64
import hashlib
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

DEFAULT_SL_POINTS = 150  # default stop loss (points)
MAX_TP_POINTS = 900      # maximum take profit distance (points)
LIMIT_BAND_PCT = 0.0005  # entry further than this (fraction of price) from current price = limit watch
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

def compute_scan_cache_key(images: list, prompt: str, sl_pts: int) -> str:
    h = hashlib.md5()
    h.update(f"{MODEL}|{sl_pts}|{prompt}".encode("utf-8"))
    for name, img in images:
        h.update(name.encode("utf-8"))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90)
        h.update(buf.getvalue())
    return h.hexdigest()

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
# SIDEBAR
# ==============================================================================
st.sidebar.markdown("<div class='rf-sidebar-brand'>⚡ <span>RICHFOREVER AI</span></div>", unsafe_allow_html=True)
page = st.sidebar.radio(
    "Navigation",
    ["Home / Dashboard", "Fundamentals & Outlook", "RichforeverScanner"],
    label_visibility="collapsed",
    key="rf_nav_radio",
)
st.sidebar.markdown("---")
sl_points = st.sidebar.number_input(
    "Stop Loss (points)",
    min_value=20,
    max_value=500,
    value=DEFAULT_SL_POINTS,
    step=10,
    key="rf_sl_points",
)
force_rescan = st.sidebar.checkbox("Force fresh API scan (bypass cache)", value=False, key="rf_force_rescan")
st.sidebar.markdown("<div class='rf-pill rf-pill-online'>SCANNER ENGINE: ONLINE 🟢</div>", unsafe_allow_html=True)
st.sidebar.caption("⚡ Powered by RichforeverAI Engine")
st.sidebar.markdown("""
<div style="font-size:0.73rem; color:#8a8f9d; line-height:1.4; margin-top:0.8rem;">
<b>Risk Disclaimer:</b> Trading involves substantial risk of loss and is not suitable for every investor. RichforeverAI is an educational and analytical charting tool. Past performance does not guarantee future results. By using this software, you agree to our Terms of Service and use this tool entirely at your own risk.
</div>""", unsafe_allow_html=True)

# ==============================================================================
# STRATEGY PROMPT
# ==============================================================================
def build_strategy_prompt(sl_pts: int) -> str:
    return f"""You are an expert ICT-style liquidity analyst built for ANY market instrument (indices like NAS100/US30, metals like XAUUSD, forex, crypto, etc.). The screenshots are NOT pre-labeled: first AUTOMATICALLY detect the trading instrument/symbol and the timeframe (e.g., Weekly, Daily, 4H, 1H, 15M, 5M, 1M) from each image's top-left chart header and time axis, then sort them mentally top-down before analyzing. Analyze the charts using EXACTLY this top-down process and definitions.

DEFINITIONS
- "Unprotected" high/low = an untouched/unswept swing high or low that is NOT itself the sweep of a major resistance/support level. Unswept highs/lows are external liquidity and a draw on price. (Everything said about lows applies equally to highs.)
- "Protected" high/low = a swing that was created by sweeping a significant level (it holds the structure).
- "LRL" = Low Resistance Liquidity: liquidity (unswept highs/lows, unfilled gaps) that price can reach with little opposing structure in the way, so it is the easiest and most likely draw. Prefer targets that are LRL-linked.
- "FVG (Fair Value Gap)" = a 3-candle imbalance where Candle 1's wick and Candle 3's wick do not overlap (bullish: C1 high < C3 low; bearish: C1 low > C3 high), leaving a gap across a strong middle move. Do not call normal price legs, wicks alone, or consolidation ranges FVGs.
- "High Resistance / Exhaustion" = when price repeatedly sweeps lows (or highs) on 1H/15M/5M without expanding far past them. That means liquidity on that side is already taken/drained, raising the odds of a reversal toward the opposite unswept high/low.
- An unswept high/low sitting inside a FILLED FVG is a strong draw on liquidity. Not every FVG matters; weigh it by where the liquidity is.

TOP-DOWN PROCESS
1. WEEKLY (context only, minor weight): trend direction and any nearby external liquidity.
2. DAILY (main bias source): find unswept lows/highs, especially inside filled FVGs, linked with LRL and FVGs, plus protected highs/lows. Derive the bias from this.
  - CONFLICT OVERRIDE: If price is currently sitting inside BOTH a Daily bearish FVG and a Daily bullish FVG (or Daily signals directly contradict each other), mark the Daily as NEUTRAL and let the 4H decide the bias.
3. 4H (decides bias if Daily is NEUTRAL/unclear; otherwise confirmation): same analysis. The important unprotected lows/highs are the HTF ones. An unprotected high/low sitting inside an unfilled 4H FVG is a strong primary draw on liquidity.
4. 1H (target + confluence + fib): identify the strong liquidity the market is expected to take (the TARGET). Place a fib from the most recent swing high to swing low (or low to high) with levels 0, 0.5, 0.62, 0.705, 0.79 (0.62-0.79 = OTE).
  - If the 1H swing/OTE is unclear or has no clean protected anchor, fall back to the 15M chart to draw the fib and OTE using the same rules, and note that 15M was used.
  - NEVER anchor the fib on an unprotected swing high/low. If the recent swing is unprotected, use the swing before it.
  - Trade is VALID once price is in 0.62+ with a sweep/rejection OR a clean LTF shift. Trade is INVALID if price has hit the 0 level.
5. 15M and 5M (entry confluences on the OTE): look for unprotected highs/lows on or near the fib levels, stacked highs/lows, or any liquidity there. BEST confluence = an unprotected high/low inside a 5M or 15M FVG.
6. 1M: only if nothing is found on 5M/15M. Everything should tell one story, and 5M structure alone is never enough for a trade.

ALIGNMENT RULE (NO BLIND LIMITS)
- HIGH confidence: Daily/4H bias + Draw on Liquidity + price inside 1H/15M OTE + fresh 5M/15M sweep, rejection, or FVG shift -> output BUY or SELL.
- MEDIUM / WATCH: Daily/4H bias + Draw on Liquidity + valid 1H/15M OTE exist, BUT price has NOT yet tapped the OTE or LTF has NOT shown a sweep/shift -> output BUY/SELL with Entry at 0.62 or 0.705 and clearly mark it as a **LIMIT WATCH** (do not recommend a blind resting fill without watching LTF reaction).
- Use WAIT when HTF bias itself is unclear/neutral with no clear 4H draw, the Fib 0 level is already broken/invalidated, or there is no logical target.

TRADE RULES (MANDATORY)
- Stop loss is a FIXED {sl_pts} points from entry (the app computes it, you do not need to place it).
- Take profit = the target identified on the higher timeframes: an unfilled gap (FVG), an unprotected high/low to be taken, or both. TP distance from entry MUST NOT exceed {MAX_TP_POINTS} points. BUY: TP above entry. SELL: TP below entry.
- Read price levels and timestamps directly from the chart axis. Do not guess or invent numbers.

Output ONLY these bullet points, concisely:
- **Detected Pair & Timeframes**: [Symbol detected + list of detected timeframes sorted highest to lowest]
- **Weekly Context**: [1 short sentence]
- **Bias**: [BULLISH / BEARISH / NEUTRAL]
- **Bias Source**: [Daily / 4H]
- **Current Price**: [approximate current price from latest chart]
- **Draw on Liquidity**: [the specific unswept high/low or unfilled FVG being targeted, with price]
- **Fib (1H / 15M fallback)**: [timeframe used (1H or 15M), swing low -> swing high, protected Yes/No, OTE 0.62-0.79 range, valid/invalid/approaching]
- **Entry Confluence**: [what liquidity/FVG sits on the OTE on 15M/5M/1M, or note if pending LTF reaction]
- **HTF Gap Alignment**: [ALIGNED / PARTIAL / NOT ALIGNED, then 1 short sentence: is price in a 1H/4H gap and do the lower timeframes confirm it]
- **Verdict**: [BUY / SELL / WAIT]
- **Entry**: [exact numeric price, or N/A if WAIT]
- **Take Profit (TP)**: [exact numeric price, or N/A if WAIT]
- **Confidence**: [High / Medium / Low with %, e.g. High (80%)]
- **Reason**: [1-2 short sentences tying all timeframes together]
- **Recommendation**: [1-2 sentences: what to do now. If WAIT, say exact price/condition to wait for. If a trade, say whether it is an active entry or a limit watch pending LTF confirmation, and what invalidates it.]
"""

# ==============================================================================
# PARSING & RENDERING
# ==============================================================================
def extract_bias(text: str):
    m = re.search(r"\*{0,2}bias\*{0,2}\s*:\s*\*{0,2}\s*(BULLISH|BEARISH|NEUTRAL)", text, re.IGNORECASE)
    return m.group(1).upper() if m else None

def extract_verdict(text: str):
    m = re.search(r"verdict[^\n]{0,80}?\b(BUY|SELL|WAIT)\b", text, re.IGNORECASE)
    return m.group(1).upper() if m else None

def extract_number(text: str, keyword_pattern: str):
    m = re.search(
        rf"^\s*[-*]?\s*\*{{0,2}}{keyword_pattern}\*{{0,2}}\s*:\s*\*{{0,2}}\s*([^\n]+)",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if not m:
        return None
    n = re.search(r"\d[\d,]*\.?\d*", m.group(1))
    if not n:
        return None
    try:
        return float(n.group(0).replace(",", "").rstrip("."))
    except ValueError:
        return None

def get_recommendation(text: str):
    m = re.search(r"(?im)^[\s\-\*]*recommendation\**\s*:\s*\**\s*(.+)$", text)
    return m.group(1) if m else None

def detect_limit_watch(text: str, verdict: str, entry: float) -> bool:
    v = re.search(r"verdict[^\n]*", text, re.IGNORECASE)
    if v and re.search(r"\blimit(\s*watch)?\b", v.group(0), re.IGNORECASE):
        return True
    rec = get_recommendation(text)
    if rec and re.search(r"\blimit(\s*watch)?\b", rec, re.IGNORECASE):
        return True
    current = extract_number(text, r"current\s*price")
    if current is not None:
        band = entry * LIMIT_BAND_PCT
        if verdict == "BUY":
            return entry < current - band
        return entry > current + band
    return False

def build_trade(text: str, sl_pts: int):
    """Returns dict with verdict, entry, sl, tp, tp_points, rr, limit_watch and notes. Fixed SL enforced."""
    verdict = extract_verdict(text)
    trade = {"verdict": verdict, "notes": [], "limit_watch": False}
    if verdict not in ("BUY", "SELL"):
        return trade

    entry = extract_number(text, r"entry")
    tp = extract_number(text, r"take\s*profit(?:\s*\(tp\))?")
    if entry is None or tp is None:
        trade["verdict"] = "WAIT"
        trade["notes"].append("Model gave a trade verdict but no readable entry/TP, so it was downgraded to WAIT.")
        return trade

    direction = 1 if verdict == "BUY" else -1
    if (tp - entry) * direction <= 0:
        trade["verdict"] = "WAIT"
        trade["notes"].append("TP was on the wrong side of entry for this direction, so the setup was downgraded to WAIT.")
        return trade

    tp_points = abs(tp - entry)
    if tp_points > MAX_TP_POINTS:
        tp = entry + direction * MAX_TP_POINTS
        tp_points = MAX_TP_POINTS
        trade["notes"].append(f"Target was beyond {MAX_TP_POINTS} points, so TP was capped at {MAX_TP_POINTS}.")

    trade.update({
        "entry": entry,
        "sl": entry - direction * sl_pts,
        "sl_points": sl_pts,
        "tp": tp,
        "tp_points": tp_points,
        "rr": tp_points / sl_pts,
        "limit_watch": detect_limit_watch(text, verdict, entry),
    })
    return trade

def fmt(x: float) -> str:
    return f"{x:,.2f}".rstrip("0").rstrip(".")

def render_verdict_banner(text: str, sl_pts: int):
    bias = extract_bias(text)
    if bias in ("BULLISH", "BEARISH"):
        cls = "rf-bias-bullish" if bias == "BULLISH" else "rf-bias-bearish"
        icon = "📈" if bias == "BULLISH" else "📉"
        st.markdown(f"<div style='text-align:center;'><span class='rf-bias-pill {cls}'>{icon} BIAS: {bias}</span></div>", unsafe_allow_html=True)

    trade = build_trade(text, sl_pts)
    verdict = trade["verdict"]
    if not verdict:
        return

    glow = ""
    if verdict in ("BUY", "SELL") and trade.get("limit_watch"):
        bg = "rgba(255,214,10,0.24)"
        border = "rgba(255,214,10,0.95)"
        color = "#ffe033"
        icon = "⚡"
        label = f"{verdict} LIMIT WATCH"
        sub = f"WAIT FOR LTF REACTION @ {fmt(trade['entry'])}"
        glow = "box-shadow: 0 0 18px rgba(255,214,10,0.35);"
    else:
        cfg = {
            "BUY":  ("#2ecc71", "rgba(46,204,113,0.16)", "rgba(46,204,113,0.60)", "🟢", "ENTER LONG"),
            "SELL": ("#ff3b3b", "rgba(255,59,59,0.16)", "rgba(255,59,59,0.60)", "🔴", "ENTER SHORT"),
            "WAIT": ("#9a9fb5", "rgba(154,159,181,0.14)", "rgba(154,159,181,0.45)", "⚪", "NO SETUP YET"),
        }[verdict]
        color, bg, border, icon, sub = cfg
        label = verdict

    st.markdown(f"""
        <div class="rf-verdict-banner" style="background:{bg}; border:2px solid {border}; color:{color}; {glow}">
            <span style="font-size:1.5rem;">{icon}</span>
            <span>{label}<span class="rf-verdict-sub">{sub}</span></span>
        </div>""", unsafe_allow_html=True)

    if verdict in ("BUY", "SELL"):
        entry_label = "🎯 WATCH LEVEL" if trade.get("limit_watch") else "🎯 ENTRY"
        st.markdown(f"""
            <div class="rf-levels-row">
                <div class="rf-level-card rf-level-en"><div class="rf-level-label">{entry_label}</div><div class="rf-level-value">{fmt(trade['entry'])}</div></div>
                <div class="rf-level-card rf-level-sl"><div class="rf-level-label">🛑 STOP LOSS</div><div class="rf-level-value">{fmt(trade['sl'])}</div><div class="rf-level-sub">{fmt(trade['sl_points'])} pts fixed</div></div>
                <div class="rf-level-card rf-level-tp"><div class="rf-level-label">🏁 TAKE PROFIT</div><div class="rf-level-value">{fmt(trade['tp'])}</div><div class="rf-level-sub">{fmt(trade['tp_points'])} pts · {trade['rr']:.1f}R</div></div>
            </div>""", unsafe_allow_html=True)
    for note in trade["notes"]:
        st.warning(note)

# ==============================================================================
# PAGE 1: HOME
# ==============================================================================
if page == "Home / Dashboard":
    st.markdown("""<div class="rf-hero"><h1>⚡ RICHFOREVER AI</h1><p>Multi-Market Liquidity & FVG Scanner</p></div>""", unsafe_allow_html=True)
    st.markdown(f"""
        <div class="rf-card"><h4>🌐 Market Daily/Weekly Outlook</h4>
        <p>AI-driven view of the session's drivers and directional bias.</p></div>
        <div class="rf-card"><h4>🔄 Top-Down Liquidity Scan</h4>
        <p>Upload screenshots from any market (Weekly → Daily → 4H → 1H → 15M/5M, and 1M if needed). The scanner auto-detects each timeframe, finds the draw on liquidity, anchors the 1H fib (or 15M fallback), and looks for entry confluence on the OTE.</p></div>
        <div class="rf-card"><h4>🛡️ Fixed Risk Model</h4>
        <p>Stop loss is set to a fixed {sl_points} points (adjustable in the sidebar). Take profit is the higher-timeframe target (unfilled gap and/or unprotected high/low), capped at {MAX_TP_POINTS} points.</p></div>
        <div class="rf-disclaimer-card"><b>⚠️ Terms of Service & Legal Notice:</b> Trading involves substantial risk of loss. RichforeverAI is an analytical tool provided strictly for educational and informational purposes. The creator accepts zero liability for any financial or trading losses incurred.</div>
    """, unsafe_allow_html=True)

# ==============================================================================
# PAGE 2: OUTLOOK
# ==============================================================================
elif page == "Fundamentals & Outlook":
    st.markdown("""<div class="rf-hero"><h1>🌐 Daily & Weekly Intelligence</h1><p>Session Catalysts & Directional Bias</p></div>""", unsafe_allow_html=True)
    st.caption("Note: this outlook is generated by an AI model without live news access. Verify events on an economic calendar before trading.")

    if st.button("FETCH TODAY & THIS WEEK'S OUTLOOK"):
        with st.spinner("Analyzing market drivers via RichforeverAI Engine..."):
            try:
                today = date.today().strftime("%A, %B %d, %Y")
                macro_prompt = (
                    f"You are an elite institutional market strategist covering indices (NAS100, US30), metals (XAUUSD), and major FX. Today is {today}. "
                    "Give a concise breakdown of today's and this week's likely market conditions. Do not invent specific data releases you are unsure of; "
                    "if unsure, describe typical recurring catalysts (CPI, FOMC, NFP, big-tech earnings, yields).\n\n"
                    "Format strictly:\n"
                    "### 📅 Today & This Week's Focus\n[1-2 short sentences]\n\n"
                    "### ⚡ High-Volatility News Alerts\n- **[EVENT]** ([IMPACT: HIGH / MEDIUM]) - [1 sentence on expected market reaction]\n(2 items)\n\n"
                    "### 🎯 Expected Directional Bias\n[BULLISH, BEARISH, or NEUTRAL with 1 sentence of justification]"
                )
                st.session_state["market_outlook"] = analyze_text_model(macro_prompt)
            except Exception as e:
                st.session_state["market_outlook"] = f"⚠️ Error fetching outlook: {e}"

    if "market_outlook" in st.session_state:
        st.markdown("### 📊 Radar Report")
        st.success("Sync complete")
        st.markdown(st.session_state["market_outlook"])

# ==============================================================================
# PAGE 3: RICHFOREVERSCANNER (TOP-DOWN)
# ==============================================================================
elif page == "RichforeverScanner":
    st.markdown("""<div class="rf-hero"><h1>🔄 RichforeverScanner</h1><p>Auto-Detect Timeframes · Weekly → Daily → 4H → 1H/15M Fib → 5M Confluence</p></div>""", unsafe_allow_html=True)
    st.info("Upload chart screenshots for any pair/market in any order. The scanner automatically detects each symbol and timeframe from the chart header. Daily, 4H, 1H and 15M/5M are the core; Weekly adds context; add 1M only if 5M/15M show nothing.")

    uploaded_files = st.file_uploader("Upload chart screenshots...", type=["png", "jpg", "jpeg"], accept_multiple_files=True)

    if uploaded_files:
        images = []
        cols = st.columns(2)
        for i, f in enumerate(uploaded_files):
            img = load_and_optimize_image(f)
            with cols[i % 2]:
                st.image(img, caption=f.name, use_container_width=True)
            images.append((f.name, img))

        notes = st.text_input("Optional notes (e.g., current price, session, what you're watching):", value="")

        if st.button("RUN SCAN"):
            with st.spinner("Auto-detecting timeframes & running top-down liquidity scan..."):
                try:
                    prompt = build_strategy_prompt(int(sl_points))
                    if notes.strip():
                        prompt += f"\nUser notes: {notes.strip()}"
                    scan_cache = st.session_state.setdefault("scan_cache", {})
                    cache_key = compute_scan_cache_key(images, prompt, int(sl_points))
                    if not force_rescan and cache_key in scan_cache:
                        result_text = scan_cache[cache_key]
                        st.session_state["scan_from_cache"] = True
                    else:
                        result_text = analyze_charts(images, prompt)
                        scan_cache[cache_key] = result_text
                        st.session_state["scan_from_cache"] = False
                    st.session_state["scan_result"] = result_text
                except Exception as e:
                    st.session_state.pop("scan_result", None)
                    st.error(f"⚠️ {e}")

    if "scan_result" in st.session_state:
        st.markdown("### 📊 RichforeverScanner Report")
        if st.session_state.get("scan_from_cache"):
            st.success("Scan complete (cached — identical chart set & parameters)")
        else:
            st.success("Scan complete")
        render_verdict_banner(st.session_state["scan_result"], int(sl_points))
        st.markdown(st.session_state["scan_result"])
