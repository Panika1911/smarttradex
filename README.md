# SmartTradeX — AI-Driven Trading Intelligence and Paper Trading Platform

**Trade Smarter. Understand More. Risk Better.**
Final-year CSE major project (2026-27), Ghousia College of Engineering, Ramanagaram.
Team: Mohammed Maaz Fazil (1GC22CS061), Panika N (1GC23CS112), Amna Noorain (1GC23CS010) · Guide: Mrs. Mumtaj K.P

> Academic prototype. Paper trading with virtual money only. AI output is analysis, **not financial advice**.

---

## 1. What it does

| Module (report Ch. 5–6) | Where in the code |
|---|---|
| Authentication (bcrypt + JWT) | `backend/app/core/security.py`, `backend/app/api/routes_core.py` |
| Market data + provider chain (Yahoo → Mock → Demo dataset) | `backend/app/providers/providers.py` (Listing 6.2) |
| Technical analysis (SMA, EMA, RSI, MACD, Bollinger, VWAP, ATR) | `backend/app/services/technical.py` |
| AI prediction — Random Forest + logistic-regression baseline, chronological 70/15/15 split, model registry | `backend/app/ml/trend_model.py` (Listing 6.1) |
| Paper trading engine (atomic, validated orders) | `backend/app/services/trading.py` (Listing 6.3) |
| News sentiment (VADER + finance lexicon) | `backend/app/sentiment/vader_engine.py` |
| Smart Risk Score + stop-loss calculator | `backend/app/risk/engine.py` |
| Anomaly detection (Isolation Forest + Z-score) | `backend/app/fraud/detector.py` (Listing 6.4) |
| AI explanation layer | `backend/app/services/analysis.py` |
| AI assistant (retrieval-grounded, safety filter) | `backend/app/services/assistant.py` |
| Alerts, watchlists, screener | `backend/app/services/alerts.py`, `api/routes_user.py`, `services/market.py` |
| Database schema (users, portfolios, holdings, orders, …) | `backend/app/models.py` |
| Test cases T01–T12 (Table 7.1) | `backend/tests/test_report_cases.py` |
| Web app (Next.js + React + TypeScript + Tailwind) | `apps/web` (Listing 6.5: `components/order-ticket.tsx`) |

Web pages: Landing, Login/Register, Dashboard, Markets, Stock detail (Overview · Chart · Technical · Fundamentals · AI Analysis · News · Risk · Paper Trade), Watchlist, Screener, Paper Trading, Portfolio, AI Insights (model metrics), News, Risk, Anomalies, Alerts, AI Assistant, Settings.

## 2. Requirements

* **Python 3.10+** (3.11 recommended) — https://www.python.org/downloads/ (tick “Add Python to PATH”)
* **Node.js 18+** (20 LTS recommended) — https://nodejs.org
* Internet is needed only for installing packages and for live Yahoo Finance data. Without internet the app uses the bundled **DEMO** dataset automatically.

## 3. Run it (Windows — easiest)

1. Unzip the project.
2. Double-click **`start-backend.bat`** → wait until you see `Uvicorn running on http://127.0.0.1:8000`.
   (First run installs packages, creates the database and trains the AI model — a few minutes.)
3. Double-click **`start-frontend.bat`** → wait for `Ready`.
4. Open **http://localhost:3000** and log in with the demo account
   **demo@smarttradex.app / Demo@1234** (or register a new account — every account gets ₹10,00,000 virtual capital).
5. API documentation (Swagger): **http://localhost:8000/docs**

macOS / Linux: run `./start-backend.sh` and `./start-frontend.sh` in two terminals.

### Manual commands
```bash
# backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
python seed.py                    # demo data + database + model training + demo account
uvicorn main:app --reload         # http://localhost:8000/docs

# frontend (new terminal)
cd apps/web
npm install
copy .env.example .env.local
npm run dev                       # http://localhost:3000
```

### With Docker + PostgreSQL
```bash
docker compose up --build         # web: http://localhost:3000   api: http://localhost:8000/docs
```

## 4. Data modes

* `DATA_MODE=API` (default in `.env`): live NSE prices from Yahoo Finance through `yfinance`; if Yahoo is unreachable, the provider chain falls back to the demo dataset. Every price shows a badge: **LIVE**, **DEMO** or **SIMULATED**.
* `DATA_MODE=DEMO`: always uses the bundled dataset in `backend/data/historical/` (synthetic series, clearly labelled DEMO — not real prices). You can also switch mode on the Settings page.

The demo headlines in `backend/data/news_demo.json` are illustrative templates for showing the sentiment engine offline; they are not real news. In API mode, live Yahoo Finance headlines are added on the stock page.

## 5. Database

Default: a local SQLite file (`backend/smarttradex.db`) so the project runs with zero setup.
For **PostgreSQL** (as in the report), set in `backend/.env`:
```
DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@localhost:5432/smarttradex
```
Tables are created automatically on start-up.

## 6. Training and evaluating the model (Chapter 7 results)

```bash
cd backend
python seed.py --retrain
```
This trains on Yahoo Finance daily data when online (otherwise the demo dataset), prints accuracy / macro-F1 for the baseline, logistic regression and Random Forest, and saves everything to `models/trend_model.json`. The **AI Insights** page shows the same numbers (Table 7.2, trading metrics, feature importance, class distribution). Use the numbers from **your own run on real data** in the report — results on the synthetic demo dataset are close to chance by design.

## 7. Tests (Table 7.1)
```bash
cd backend
pytest -q          # 12 tests: SMA, chronological split, registration, JWT, provider fallback,
                   # insufficient funds, oversell, average price/P&L, concurrent orders,
                   # input security, assistant safety, anomaly detection
```

## 8. Optional LLM for the assistant
The assistant works fully offline with the rule-based local provider. To use an OpenAI-compatible model, set `LLM_API_KEY` (and optionally `LLM_BASE_URL`, `LLM_MODEL`) in `backend/.env`. Answers are still grounded on the retrieved platform data and filtered for directive advice.

## 9. Project structure
```
smarttradex/
├── apps/web/                Next.js + React + TypeScript + Tailwind client
│   ├── app/                 pages (/dashboard, /stocks/[symbol], /paper-trading, ...)
│   ├── components/          charts, order ticket, shell, UI kit
│   └── lib/api.ts           typed API client
├── backend/
│   ├── main.py              FastAPI app (uvicorn main:app)
│   ├── seed.py              demo data, DB, model training, demo account
│   ├── app/api/             REST routes
│   ├── app/services/        market data, technical, trading, analysis, assistant, alerts
│   ├── app/providers/       provider abstraction (Yahoo / Mock / Historical)
│   ├── app/ml/              trend model + registry
│   ├── app/sentiment/       VADER sentiment
│   ├── app/risk/            Smart Risk Score, stop-loss
│   ├── app/fraud/           anomaly detection
│   ├── data/                demo dataset + demo headlines
│   └── tests/               pytest test cases
├── docker-compose.yml
└── start-*.bat / start-*.sh
```

## 10. Not included in this version
* The React Native / Expo mobile client mentioned in the report (the web app is fully responsive on mobile browsers).
* Backtesting engine, FinBERT and LSTM models (listed under Future Enhancement).
