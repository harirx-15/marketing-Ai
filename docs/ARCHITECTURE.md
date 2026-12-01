# MarketingFlow AI — Architecture & Data Flow

## System Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                   React + TypeScript + Vite UI                     │
│  Workspaces · Data Lab · Analytics · AI Analyst · Forecasting      │
│  Segmentation · Leads · Campaigns · Automation · Simulator · PDF   │
└───────────────────────────────┬────────────────────────────────────┘
                                │ REST JSON / File Upload (/api/*)
┌───────────────────────────────▼────────────────────────────────────┐
│                       FastAPI Backend                              │
│  ├── services/       (Parsers, Column Mapper, Classifier, Cleaner) │
│  ├── analytics/      (Universal KPI & Insight Engines)             │
│  ├── forecasting/    (Chronological Backtester & Interval Engine)  │
│  ├── segmentation/   (RFM & K-Means Engines)                       │
│  ├── lead_intelligence/ (Rule-based + Logistic Scoring & Rescue)   │
│  ├── automation/     (Trigger -> Condition -> Action Rule Engine)  │
│  ├── reporting/      (ReportLab PDF & OpenPyXL Excel Generators)   │
│  └── ai/             (Safe Context Builder & Provider Adapter)     │
└───────────────┬───────────────────────────────┬────────────────────┘
                │                               │
┌───────────────▼───────────┐     ┌─────────────▼────────────────────┐
│  SQLite + SQLAlchemy      │     │  Controlled Local File Storage   │
│  (Metadata, Logs, Models) │     │  storage/uploads/ (Originals)    │
│                           │     │  storage/cleaned/ (Safe Copies)  │
└───────────────────────────┘     └──────────────────────────────────┘
```

## End-to-End Data Flow

1. **Workspace Selection**: Every dataset, forecast, workflow, scenario, and report carries a foreign key `workspace_id` so agency clients remain isolated.
2. **Ingestion & Profiling (`Universal Data Lab`)**:
   - Files are validated by extension (`.csv`, `.xlsx`, `.xls`, `.json`) and max size, assigned sanitized internal filenames (`ws_{id}_{stem}_{uuid}.{ext}`), and stored in `storage/uploads/`.
   - Column roles (`date`, `numeric`, `categorical`, `identifier`, `boolean`, `text`), canonical marketing metrics, dataset category, and Data Quality metrics are computed and persisted in SQLite.
   - Safe cleaning reads the immutable original file and writes a separate CSV into `storage/cleaned/`.
3. **Analytics & Intelligence**:
   - Analytics reads the active dataset (cleaned if available), maps canonical metrics, applies user filters, and computes only metrics whose required columns exist.
4. **AI Analyst Context Flow**:
   - Python computes verified KPIs, top/bottom campaigns, anomalies, and optional 30-day forecast summaries.
   - Columns matching PII keywords (`email`, `phone`, `name`, `address`, `ssn`) are excluded from external AI prompts by default.
5. **Automation & Approval Gates**:
   - Workflows evaluate dataset records or KPIs against configurable conditions and write `WorkflowExecution` logs plus `TaskItem` records.
   - Outreach drafts and approval-gated actions enter `pending_approval` status and are never sent automatically.
