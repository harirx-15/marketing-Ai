# MarketingFlow AI — API Reference

Base URL: `/api`

## Health
- `GET /api/health` — Returns API status.

## Workspaces
- `GET /api/workspaces` — List all workspaces with dataset counts.
- `POST /api/workspaces` — Create workspace (`name`, `industry`, `description`, `currency`).
- `GET /api/workspaces/{workspace_id}` — Fetch single workspace.
- `PATCH /api/workspaces/{workspace_id}` — Rename or update workspace settings.
- `DELETE /api/workspaces/{workspace_id}` — Delete workspace and clean up stored dataset files.

## Universal Data Lab (Datasets)
- `GET /api/datasets/meta/options` — List supported categories and canonical marketing metrics.
- `GET /api/datasets?workspace_id={id}` — List datasets in a workspace.
- `POST /api/datasets/upload` — Multipart upload (`workspace_id`, optional `name`, `file`).
- `GET /api/datasets/{dataset_id}?use_cleaned=true` — Full schema, quality report, cleaning log, and 50-row preview.
- `PUT /api/datasets/{dataset_id}/mapping` — Override category, update column mappings, and confirm dataset.
- `POST /api/datasets/{dataset_id}/clean` — Apply non-destructive cleaning operations.
- `DELETE /api/datasets/{dataset_id}` — Delete dataset and associated storage files.

## Marketing Analytics & Campaigns
- `POST /api/analytics/{dataset_id}` — Compute universal KPIs, trends, funnel, correlations, anomalies, and insights with optional `date_from`, `date_to`, and categorical `filters`.
- `GET /api/campaigns/{dataset_id}` — Campaign efficiency comparison, top/underperforming detection, and budget recommendations.

## AI Marketing Data Analyst
- `POST /api/ai/ask` — Ask a natural-language question grounded in dataset statistics.
- `GET /api/ai/{dataset_id}/history` — Retrieve saved AI Q&A history for a dataset.

## Predictive Forecasting
- `GET /api/forecasting/{dataset_id}/eligibility` — Inspect date columns, frequency, and forecastable numeric metrics.
- `POST /api/forecasting/run` — Run chronological backtest & forecast (`dataset_id`, `target_metric`, `date_column`, `horizon_days`).
- `GET /api/forecasting/{dataset_id}/history` — List past forecast runs for the dataset.

## Customer Segmentation & Lead Intelligence
- `GET /api/segmentation/{dataset_id}/options` — Detect eligible segmentation methods (`rfm`, `kmeans`, `behavioral`).
- `POST /api/segmentation/run` — Execute segmentation and persist segment summaries.
- `GET /api/segmentation/{dataset_id}/export` — Export segment-labeled records as CSV.
- `POST /api/leads/analyze` — Score leads, classify Hot/Warm/Cold, and detect Lead Rescue opportunities.
- `POST /api/leads/draft-message` — Generate a reviewable email/message draft for a lead.

## Automation Studio
- `GET /api/automation/workflows?workspace_id={id}` — List workflows.
- `POST /api/automation/workflows` — Create workflow rule.
- `PATCH /api/automation/workflows/{id}` — Update or toggle workflow.
- `DELETE /api/automation/workflows/{id}` — Delete workflow.
- `POST /api/automation/workflows/{id}/run` — Test (`dry_run: true`) or execute workflow.
- `GET /api/automation/executions?workspace_id={id}` — View execution logs.
- `GET /api/automation/tasks?workspace_id={id}` — View generated tasks & approval queue.
- `PATCH /api/automation/tasks/{id}` — Approve, reject, or complete a task.

## Scenario Simulator & Reports
- `POST /api/simulator/calculate` — Compare baseline vs adjusted scenarios and optionally save.
- `GET /api/simulator/saved?workspace_id={id}` — List saved scenarios.
- `DELETE /api/simulator/saved/{id}` — Delete saved scenario.
- `GET /api/reports?workspace_id={id}` — List generated reports.
- `POST /api/reports` — Generate report from analyzed workspace data.
- `GET /api/reports/{id}/export/pdf` — Download PDF report.
- `GET /api/reports/{id}/export/excel` — Download multi-sheet Excel workbook.

## Settings & Demo Mode
- `GET /api/settings/ai` — Read backend AI configuration status (never returns raw API key).
- `PUT /api/settings/ai` — Update backend AI configuration.
- `GET /api/demo/catalog` — List available synthetic demo datasets.
- `POST /api/demo/bootstrap` — Create/load Demo Workspace with all 7 synthetic datasets and sample workflows.
- `POST /api/demo/load-sample/{sample_key}?workspace_id={id}` — Load a single synthetic dataset into any workspace.
