# MarketingFlow AI

**Universal Marketing Data Intelligence, Predictive Forecasting & Automation Platform**  
*Upload. Understand. Predict. Decide. Automate.*

MarketingFlow AI is an end-to-end marketing intelligence and workflow automation platform built for digital marketing agencies, consultants, performance marketers, and marketing teams. It ingests heterogeneous marketing datasets (CSV, XLSX, XLS, JSON), automatically understands schemas and data quality, computes evidence-backed analytics, forecasts future performance using chronological statistical backtesting, segments customers, scores leads, simulates what-if scenarios, runs configurable automation rules, and exports executive PDF/Excel reports—all isolated per client workspace.

---

## Key Capabilities

1. **Multi-Client Workspaces**: Separate datasets, analyses, forecasts, automation rules, saved scenarios, and reports per client.
2. **Universal Data Lab**: Upload CSV, XLSX, XLS, or JSON; auto-detect column types and marketing metrics (`advertising_cost -> spend`, etc.); classify dataset categories; generate Data Quality Reports; apply non-destructive cleaning while keeping original files intact.
3. **Marketing Analytics Engine**: Computes only supported KPIs (CTR, CPC, CPL, CAC, ROAS, ROI, AOV, Conversion Rate, Email Open/CTR, Social Engagement Rate) and clearly explains any missing source columns. Includes trends, funnels, period-over-period comparisons, correlations, anomalies, and general profiling for unfamiliar datasets.
4. **Centralized AI Assistant & Google AI Studio Key Management**: Shared backend AI service (`backend/app/ai/`) powers context-aware AI assistance across **AI Marketing Analyst**, **Forecasting Center**, **Campaign Intelligence**, **Automation Studio**, **Lead Rescue**, and **Personalized Customer Communications**. Google AI Studio API keys can be tested, replaced, and cleared directly from **Settings** and are stored in a Fernet-encrypted backend secret store (never plaintext SQLite, localStorage, or frontend code). Everything also works offline via the Python analytical engine.
5. **Predictive Forecasting Center**: Chronological train/test split evaluating Naive Baseline, Moving Average, Simple Exponential Smoothing, Holt Linear Trend, Holt-Winters Seasonal, and Linear Regression with MAE, RMSE, MAPE, prediction intervals, and strict safeguards (missing dates, short history, constant series).
6. **Customer Segmentation & Predictive Lead Intelligence**: RFM analysis, K-Means clustering, attribute grouping, CSV export, explainable rule-based + optional Logistic Regression lead scoring, and **Lead Rescue** for overdue/high-intent opportunities.
7. **Automation Studio**: Backend `TRIGGER -> CONDITION -> ACTION -> EXECUTION LOG` engine with dry-run testing, human approval gates for outreach drafts/alerts, and task queue management.
8. **Scenario Simulator & Report Generator**: Side-by-side what-if simulator (clearly labeled as assumption-based) and PDF / Excel report exports.
9. **Synthetic Demo Mode**: One-click demo workspace containing 8 clearly labeled synthetic datasets across all major marketing categories (including customer communication & consent records).
10. **Personalized Customer Communication Automation**: Import customer contacts from Universal Data Lab with automatic email/phone validation, duplicate detection, and strict channel consent/suppression checks. Generate AI-personalized emails across 14 campaign types with quality scoring, send via SMTP/Resend/SendGrid/SES (or Simulation Mode when unconfigured), support India DLT/Twilio SMS and official WhatsApp Cloud API templates, manage scheduled queues, handle one-click unsubscribe links, and track delivery/open/click analytics.

---

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons
- **Backend**: Python, FastAPI, Pydantic, Pandas, NumPy, Scikit-learn, Statsmodels, ReportLab, OpenPyXL, xlrd
- **Database**: SQLite + SQLAlchemy + Alembic

---

## Setup & Installation

### 1. Environment Configuration
Copy `.env.example` to `.env` at the repository root and adjust values if needed:
```powershell
Copy-Item .env.example .env
```
By default, `AI_PROVIDER=none` runs everything offline without requiring any paid API key.

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv --system-site-packages
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. The Vite dev server proxies `/api/*` requests to `http://127.0.0.1:8000`.

---

## Running Tests
```powershell
cd backend
.\.venv\Scripts\pytest -v tests\test_all.py
```

---

## Documentation
- [Architecture & Data Flow](docs/ARCHITECTURE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Analytics, Forecasting Methods & Limitations](docs/METHODS_AND_LIMITATIONS.md)
- [Gmail SMTP Setup Guide (Google App Passwords)](docs/GMAIL_SMTP_SETUP.md)
- [Gmail OAuth 2.0 Dual Sender Setup Guide](docs/GMAIL_OAUTH_SETUP.md)
