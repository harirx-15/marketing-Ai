# Analytics, Forecasting Methods & Limitations

## 1. Universal Compatibility Rule
MarketingFlow AI never assumes a fixed CSV template. Metrics are computed strictly when mapped columns exist:
- **CTR** requires `clicks` and `impressions` (`impressions > 0`).
- **CPC** requires `spend` and `clicks` (`clicks > 0`).
- **ROAS & ROI** require `revenue` and `spend` (`spend > 0`).
- **Conversion Rate** requires `conversions` (or boolean/categorical `conversion_status`) and a non-zero denominator (`clicks`, `sessions`, or `leads`).
- **Unfamiliar Datasets**: Receive general numeric profiling (sum, mean, median, min, max), categorical frequency distributions, correlations, and trend charts when a date column is present.

## 2. Forecasting Methodology & Safeguards
- **Chronological Split**: The last 20% of periods (bounded between 3 and 14 periods) are held out chronologically—no random shuffling—to eliminate future data leakage.
- **Candidate Models**:
  - Naive Baseline (last observed value)
  - Moving Average (up to 7-period trailing average)
  - Simple Exponential Smoothing (`statsmodels`)
  - Holt Damped Linear Trend (`statsmodels`)
  - Linear Regression on time index (`scikit-learn`)
  - Holt-Winters Additive Seasonal (`statsmodels`, evaluated only when training length >= 2 seasonal cycles)
- **Error Metrics**: MAE, RMSE, and MAPE (MAPE omits zero-actual periods to avoid division-by-zero distortion).
- **Safeguards**:
  - Missing date column -> forecasting disabled with explicit explanation.
  - Fewer than 7 unique periods -> forecasting blocked.
  - Missing interior calendar periods -> linearly interpolated and disclosed in `eligibility_notes`.
  - Constant values -> flat baseline returned without fabricating trend growth.

## 3. Lead Scoring & Machine Learning Transparency
- **Rule-Based Scoring (Default)**: Evaluates budget, pipeline stage, CRM score, source, and contact completeness, producing per-lead `score_reasons`.
- **Logistic Regression (`ml_logistic`)**: Activated only when a `conversion_status` column exists with at least 25 rows and at least 5 examples in both converted and non-converted classes. Evaluated with k-fold cross-validation.

## 4. Known Limitations
- **Local Single-Agency Persistence**: Workspaces isolate data via `workspace_id` in SQLite for local/agency desktop or single-tenant server use; enterprise multi-tenant SSO/RBAC authentication is not included in this release.
- **No Unapproved External Execution**: Automation Studio and Lead Rescue generate alerts, tasks, and outreach drafts for human review. External ad budget edits or email dispatches are intentionally gated and not executed automatically without configured external integrations.
- **Scenario Simulator**: Outputs reflect arithmetic propagation of user assumptions and are clearly distinguished from statistical forecasts.
