# ICT Reversal AI Detector — Windows Streamlit

A screenshot-first, strict-evidence ICT reversal review tool for TradingView M15 charts.

## What it does

- Accepts PNG/JPG/JPEG/WEBP TradingView screenshots.
- Runs basic image quality checks using OpenCV.
- Sends the screenshot to an OpenAI vision-capable model for structured interpretation.
- Reviews eight ICT reversal profiles:
  1. HTF PD Array reversal
  2. Liquidity Raid reversal
  3. Judas Swing
  4. Turtle Soup
  5. SMT divergence
  6. FVG / IFVG reversal
  7. Order Block reversal
  8. Market Maker Buy / Sell Model
- Uses a strict checklist: liquidity raid, displacement, MSS, FVG/IFVG/OB, and HTF sponsorship.
- Defaults to WAIT / NO TRADE when evidence is missing or not visible.
- Displays an annotated screenshot and allows JSON report export.

## Important limitations

This is an AI-assisted visual reviewer, not a deterministic market-data engine or an execution system.

- A single screenshot cannot reliably provide exact OHLC values, precise price levels, or unseen higher-timeframe context.
- SMT requires a second correlated instrument; it will be marked unverifiable if not shown.
- Judas Swing requires reliable session/time context.
- HTF sponsorship cannot be confirmed from an M15-only screenshot unless the relevant HTF evidence is also visible or accurately supplied.
- The overlay summarizes findings; it does not fabricate chart coordinates or draw invented entry/stop/target levels.
- AI can misread chart images. Verify all findings manually in TradingView.

## Windows setup

1. Extract the ZIP into a normal folder, for example `C:\ICT-Reversal-AI`.
2. Install Python 3.10 or newer from https://www.python.org/downloads/ . During setup, enable **Add Python to PATH**.
3. Double-click `run_windows.bat`.
4. On first run, `.env.example` is copied to `.env` and opened in Notepad.
5. Paste your OpenAI API key after `OPENAI_API_KEY=` and save the file.
6. Run `run_windows.bat` again. Streamlit will start and show a local URL, usually `http://localhost:8501`.

Alternatively, from PowerShell in the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python -m streamlit run app.py
```

## Screenshot tips

- Select the 15-minute timeframe in TradingView.
- Capture enough candles to show the relevant swing structure and liquidity pools.
- Keep candles large enough to read.
- Avoid covering price action with menus, indicators, or drawing panels.
- Include symbol and session/time labels when available.
- For HTF sponsorship, provide a separate Daily/H4 screenshot in a future multi-image workflow; do not assume the M15 screenshot proves it.

## API key security

- Keep your key in `.env`.
- Do not upload `.env` to GitHub or share it with anyone.
- If a key is exposed, revoke it in your OpenAI account and create a new one.
- API usage may incur charges. This app does not include an API usage cap.

## Troubleshooting

- `OPENAI_API_KEY is missing`: edit `.env`, save, and restart Streamlit.
- `model not found` or access error: set `OPENAI_MODEL` to a vision-capable model available to your API account.
- `No module named ...`: run `python -m pip install -r requirements.txt`.
- Port already in use: run `python -m streamlit run app.py --server.port 8502`.

## Safety

The report is educational decision support, not financial advice. It does not place trades, connect to a broker, or guarantee profitable signals. Never trade solely from an AI screenshot interpretation.
