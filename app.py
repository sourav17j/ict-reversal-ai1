import os
import json
import base64
import io
from datetime import datetime

import streamlit as st
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from dotenv import load_dotenv
from openai import OpenAI
import plotly.graph_objects as go

load_dotenv()

st.set_page_config(page_title="ICT Reversal AI Detector", page_icon="📈", layout="wide")

st.title("📈 ICT Reversal AI Detector")
st.caption("Strict M15 screenshot analysis • Evidence-first • No-trade is a valid result")

with st.sidebar:
    st.header("Analysis settings")
    timeframe = st.selectbox("Chart timeframe", ["M15"], index=0)
    market = st.text_input("Market / symbol (optional)", placeholder="e.g. EURUSD, XAUUSD, NAS100")
    session = st.selectbox("Trading session (optional)", ["Unknown", "London", "New York", "Asia"])
    htf_context = st.text_area(
        "HTF sponsorship evidence (optional)",
        placeholder="Describe or upload separately in a future version: Daily/H4 FVG, OB, premium/discount..."
    )
    strictness = st.select_slider("Evidence threshold", options=["Very strict", "Strict"], value="Strict")
    st.info("This tool analyzes the visible screenshot. It cannot reliably recover exact OHLC prices or verify unseen HTF context.")

st.markdown("""
**Workflow:** upload a clean TradingView screenshot → inspect image quality → run evidence-based ICT analysis → review annotated evidence and invalidation.
""")

api_key = os.getenv("OPENAI_API_KEY", "").strip()
uploaded = st.file_uploader("Upload TradingView M15 screenshot", type=["png", "jpg", "jpeg", "webp"])

def image_quality(pil_img):
    arr = np.array(pil_img.convert("RGB"))
    h, w = arr.shape[:2]
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    edges = cv2.Canny(gray, 60, 160)
    edge_ratio = float(np.count_nonzero(edges) / edges.size)
    issues = []
    if w < 700 or h < 400:
        issues.append("Low image dimensions; upload a larger screenshot.")
    if lap_var < 18:
        issues.append("Image appears blurry or compressed.")
    if edge_ratio < 0.008:
        issues.append("Very little chart detail detected.")
    return {"width": w, "height": h, "sharpness": round(lap_var, 1), "edge_ratio": round(edge_ratio, 4), "issues": issues}, arr

def make_annotated(arr, findings):
    img = Image.fromarray(arr).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    try:
        font = ImageFont.truetype("arial.ttf", max(16, img.width // 65))
    except Exception:
        font = ImageFont.load_default()
    # Add a clear overlay panel, not fabricated price-level markings.
    panel_h = min(170, max(105, img.height // 4))
    draw.rectangle((0, 0, img.width, panel_h), fill=(8, 15, 28, 220))
    status = findings.get("decision", "UNDETERMINED")
    bias = findings.get("bias", "Unclear")
    draw.text((16, 12), f"ICT AI REVIEW  |  {status}", fill=(255, 220, 120, 255), font=font)
    draw.text((16, 42), f"Bias: {bias}", fill=(235, 245, 255, 255), font=font)
    rationale = str(findings.get("summary", "Evidence review"))[:130]
    draw.text((16, 72), rationale, fill=(210, 220, 235, 255), font=font)
    draw.text((16, 102), "Overlay summarizes AI findings; it does not mark unverified price levels.", fill=(170, 190, 210, 255), font=font)
    return img

def extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("The AI response did not contain valid JSON.")
    return json.loads(text[start:end+1])

def analyze_with_openai(pil_img, symbol, timeframe, session, htf_context, strictness):
    client = OpenAI(api_key=api_key)
    buf = io.BytesIO()
    pil_img.convert("RGB").save(buf, format="JPEG", quality=92)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    system_prompt = """
You are a conservative ICT chart-evidence analyst. Analyze ONLY what is visibly supported by the supplied TradingView screenshot.
Never invent candle OHLC values, exact prices, session times, liquidity levels, FVG boundaries, order blocks, or HTF sponsorship.
If a feature is obscured, too small, ambiguous, or not shown, mark it "Not verifiable".
A liquidity raid alone is NOT a reversal. A strict A+ reversal requires visible evidence of:
1) a meaningful liquidity pool and a sweep/raid,
2) displacement away from the raid,
3) a market structure shift / break in the opposite direction,
4) a valid visible FVG/IFVG or OB retracement area,
5) higher-timeframe sponsorship from a Daily/H4 PD array (only if actually supplied/visible).
If any essential condition is missing or unverifiable, decision MUST be "NO TRADE" or "WAIT - NOT CONFIRMED".
Assess all eight reversal profiles: HTF PD Array reversal, Liquidity Raid reversal, Judas Swing, Turtle Soup, SMT divergence, FVG/IFVG reversal, Order Block reversal, Market Maker Buy/Sell Model.
Do not claim a profile is present unless its required evidence is visible. SMT requires two correlated instruments, otherwise Not verifiable. Judas Swing requires reliable session/time context, otherwise Not verifiable. MM Buy/Sell Model must be described as a candidate only unless its full sequence is visible.
Return strict JSON only, using the schema requested by the user message. Keep reasoning concise and evidence-based.
"""

    user_prompt = f"""
Analyze this {timeframe} TradingView screenshot.
Symbol: {symbol or "Not provided"}
Session: {session}
HTF sponsorship notes supplied by user: {htf_context or "None"}
Evidence threshold: {strictness}

Return JSON with exactly these top-level keys:
decision (one of "A+ SETUP CANDIDATE", "WAIT - NOT CONFIRMED", "NO TRADE"),
bias (one of "Bullish", "Bearish", "Neutral / unclear"),
confidence (integer 0-100; confidence in visual interpretation, not probability of profit),
summary (string),
image_limitations (array of strings),
evidence (array of objects: item, status [Verified/Partial/Not verifiable/Absent], visual_reason),
eight_profiles (array of 8 objects: profile, status [Verified/Partial/Not verifiable/Absent], evidence, missing_conditions),
market_maker_models (object with buy_model and sell_model; each has status, evidence, missing_conditions),
strict_checklist (object with liquidity_raid, displacement, market_structure_shift, fvg_ifvg_or_ob, htf_sponsorship; each boolean or null),
trade_plan (object with entry_zone, stop_reference, target_1, target_2, invalidation; use "Not verifiable" instead of fabricated prices),
no_trade_reasons (array of strings),
next_confirmation (string).

Rules:
- Only use "A+ SETUP CANDIDATE" if every strict_checklist item is true and there are no critical image limitations.
- If any item is false or null, choose WAIT or NO TRADE.
- Do not generate a numeric entry, stop, or target from pixels. Describe only a visible structural reference.
- If chart has no readable candles / price action, return NO TRADE.
"""

    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        temperature=0.1,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "high"}}
            ]}
        ],
        max_tokens=3000
    )
    return extract_json(response.choices[0].message.content)

if uploaded:
    try:
        pil_img = Image.open(uploaded).convert("RGB")
        quality, arr = image_quality(pil_img)
        left, right = st.columns([1.4, 1])
        with left:
            st.subheader("Uploaded chart")
            st.image(pil_img, use_container_width=True)
        with right:
            st.subheader("Screenshot quality check")
            st.metric("Resolution", f'{quality["width"]} × {quality["height"]}')
            st.metric("Sharpness score", quality["sharpness"])
            st.metric("Edge detail", quality["edge_ratio"])
            if quality["issues"]:
                for issue in quality["issues"]:
                    st.warning(issue)
            else:
                st.success("Basic image-quality checks passed.")
        if not api_key:
            st.error("OPENAI_API_KEY is missing. Add it to your .env file and restart the app.")
        if st.button("🔍 Analyze ICT reversal", type="primary", disabled=not bool(api_key), use_container_width=True):
            with st.spinner("Reading chart evidence and checking strict ICT conditions..."):
                try:
                    result = analyze_with_openai(pil_img, market, timeframe, session, htf_context, strictness)
                    st.session_state["ict_result"] = result
                    st.session_state["ict_image"] = arr
                except Exception as e:
                    st.error(f"Analysis failed: {e}")
                    st.caption("Check your API key, model access, internet connection, and package installation.")
    except Exception as e:
        st.error(f"Could not read screenshot: {e}")

if "ict_result" in st.session_state:
    r = st.session_state["ict_result"]
    st.divider()
    st.header("AI analysis report")
    c1, c2, c3 = st.columns(3)
    c1.metric("Decision", r.get("decision", "Unknown"))
    c2.metric("Directional bias", r.get("bias", "Unknown"))
    c3.metric("Visual interpretation confidence", f'{r.get("confidence", 0)}%')
    st.info(r.get("summary", "No summary returned."))
    annotated = make_annotated(st.session_state["ict_image"], r)
    st.subheader("Annotated screenshot")
    st.image(annotated, use_container_width=True)
    st.download_button(
        "Download annotated screenshot",
        data=(lambda b: b.getvalue())((lambda b: (annotated.save(b, format="PNG"), b)[1])(io.BytesIO())),
        file_name="ict_reversal_annotated.png",
        mime="image/png"
    )

    st.subheader("Strict A+ checklist")
    checklist = r.get("strict_checklist", {})
    labels = {
        "liquidity_raid": "Liquidity raid",
        "displacement": "Displacement",
        "market_structure_shift": "Market structure shift",
        "fvg_ifvg_or_ob": "FVG / IFVG / Order Block",
        "htf_sponsorship": "Daily / H4 sponsorship"
    }
    for key, label in labels.items():
        val = checklist.get(key)
        if val is True:
            st.success(f"✓ {label}: verified")
        elif val is False:
            st.error(f"✗ {label}: not present")
        else:
            st.warning(f"? {label}: not verifiable")

    st.subheader("Eight ICT reversal profiles")
    profiles = r.get("eight_profiles", [])
    if profiles:
        for p in profiles:
            with st.expander(f'{p.get("profile", "Profile")} — {p.get("status", "Unknown")}'):
                st.write(p.get("evidence", ""))
                if p.get("missing_conditions"):
                    st.write("Missing conditions:", p["missing_conditions"])
    else:
        st.write("No profile details returned.")

    st.subheader("Market Maker models")
    mm = r.get("market_maker_models", {})
    m1, m2 = st.columns(2)
    with m1:
        st.markdown("**Market Maker Buy Model**")
        st.write(mm.get("buy_model", {}))
    with m2:
        st.markdown("**Market Maker Sell Model**")
        st.write(mm.get("sell_model", {}))

    st.subheader("Trade plan references")
    plan = r.get("trade_plan", {})
    for k, v in plan.items():
        st.write(f"**{k.replace('_', ' ').title()}:** {v}")

    if r.get("no_trade_reasons"):
        st.subheader("Why this may be a no-trade")
        for reason in r["no_trade_reasons"]:
            st.write(f"- {reason}")
    st.subheader("Next confirmation")
    st.write(r.get("next_confirmation", "Wait for clearer evidence."))

    with st.expander("Full structured analysis (JSON)"):
        st.json(r)
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "symbol": market,
        "timeframe": timeframe,
        "analysis": r
    }
    st.download_button(
        "Download analysis report (JSON)",
        data=json.dumps(report, indent=2),
        file_name="ict_reversal_report.json",
        mime="application/json"
    )

st.divider()
st.caption("Educational decision-support only. Not financial advice. Screenshot interpretation can be wrong; verify every observation on TradingView before acting. Never execute trades solely from this report.")
