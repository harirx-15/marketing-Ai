from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


# --- Workspaces ---
class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    industry: str = Field(default="General", max_length=100)
    description: str = Field(default="", max_length=1000)
    currency: str = Field(default="INR", max_length=10)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    industry: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    currency: str | None = Field(default=None, max_length=10)


class WorkspaceOut(BaseModel):
    id: int
    name: str
    industry: str
    description: str
    currency: str
    is_demo: bool
    dataset_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Datasets & Data Lab ---
class DatasetColumnOut(BaseModel):
    id: int
    column_name: str
    original_dtype: str
    inferred_role: str
    detected_metric: str | None
    mapped_metric: str | None
    mapping_confidence: float
    null_count: int
    unique_count: int
    sample_values: list[Any] = []


class DataQualityReportOut(BaseModel):
    id: int
    dataset_id: int
    total_rows: int
    total_columns: int
    missing_cells: int
    duplicate_rows: int
    invalid_dates_count: int
    outlier_columns: dict[str, Any] = {}
    dtype_distribution: dict[str, int] = {}
    completeness_pct: float
    warnings: list[str] = []
    inconsistent_formats: list[dict[str, Any]] = []
    created_at: datetime


class CleaningOperationOut(BaseModel):
    id: int
    operation_type: str
    parameters: dict[str, Any] = {}
    rows_affected: int
    summary: str
    created_at: datetime


class DatasetSummaryOut(BaseModel):
    id: int
    workspace_id: int
    name: str
    original_filename: str
    file_format: str
    file_size_bytes: int
    row_count: int
    column_count: int
    detected_category: str
    confirmed_category: str
    classification_confidence: float
    classification_rationale: str
    is_confirmed: bool
    is_demo: bool
    status: str
    has_cleaned_version: bool = False
    created_at: datetime
    updated_at: datetime


class DatasetDetailOut(DatasetSummaryOut):
    columns: list[DatasetColumnOut] = []
    quality_report: DataQualityReportOut | None = None
    cleaning_operations: list[CleaningOperationOut] = []
    preview_rows: list[dict[str, Any]] = []


class ColumnMappingUpdate(BaseModel):
    confirmed_category: str | None = None
    mappings: dict[str, str | None] = Field(default_factory=dict)
    confirm_dataset: bool = True


class CleaningActionRequest(BaseModel):
    operations: list[str] = Field(default_factory=list)
    numeric_fill_strategy: str = Field(default="median")  # median, zero, drop
    categorical_fill_value: str = Field(default="Unknown")
    trim_whitespace: bool = True
    standardize_dates: bool = True
    remove_duplicates: bool = True
    approve_save: bool = True


# --- Analytics ---
class AnalyticsRequest(BaseModel):
    date_from: str | None = None
    date_to: str | None = None
    filters: dict[str, str] = Field(default_factory=dict)
    use_cleaned: bool = True


# --- AI Analyst ---
class AIQuestionRequest(BaseModel):
    dataset_id: int
    question: str = Field(..., min_length=2, max_length=2000)
    include_forecast_context: bool = True


# --- Forecasting ---
class ForecastRequest(BaseModel):
    dataset_id: int
    target_metric: str
    date_column: str | None = None
    horizon_days: int = Field(default=30, ge=1, le=365)


# --- Segmentation ---
class SegmentationRequest(BaseModel):
    dataset_id: int
    method: str = Field(default="auto")  # auto, rfm, kmeans, behavioral, channel
    n_clusters: int = Field(default=4, ge=2, le=8)


# --- Lead Intelligence ---
class LeadScoreRequest(BaseModel):
    dataset_id: int
    hot_threshold: float = Field(default=75.0, ge=0, le=100)
    warm_threshold: float = Field(default=45.0, ge=0, le=100)


class LeadMessageDraftRequest(BaseModel):
    lead_id: int
    channel: str = Field(default="email")
    tone: str = Field(default="consultative")


# --- Automation Studio ---
class WorkflowCondition(BaseModel):
    field: str
    operator: str  # gt, gte, lt, lte, eq, contains, overdue_days_gt
    value: Any


class WorkflowAction(BaseModel):
    type: str  # create_task, generate_email_draft, create_alert, assign_priority, record_event, generate_recommendation, add_to_segment
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowCreate(BaseModel):
    workspace_id: int
    name: str = Field(..., min_length=1, max_length=160)
    description: str = ""
    trigger_type: str
    trigger_config: dict[str, Any] = Field(default_factory=dict)
    conditions: list[WorkflowCondition] = Field(default_factory=list)
    actions: list[WorkflowAction] = Field(default_factory=list)
    require_approval: bool = True
    is_enabled: bool = True


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    trigger_type: str | None = None
    trigger_config: dict[str, Any] | None = None
    conditions: list[WorkflowCondition] | None = None
    actions: list[WorkflowAction] | None = None
    require_approval: bool | None = None
    is_enabled: bool | None = None


class WorkflowRunRequest(BaseModel):
    dataset_id: int | None = None
    dry_run: bool = False


class TaskStatusUpdate(BaseModel):
    status: str  # approved, rejected, completed, open


# --- Scenario Simulator ---
class ScenarioInputs(BaseModel):
    monthly_spend: float = Field(default=100000.0, ge=0)
    cost_per_lead: float = Field(default=200.0, gt=0)
    conversion_rate_pct: float = Field(default=5.0, ge=0, le=100)
    average_order_value: float = Field(default=12000.0, ge=0)
    follow_up_capacity: int = Field(default=600, ge=0)
    channel_allocation: dict[str, float] = Field(
        default_factory=lambda: {"Search Ads": 40, "Meta Ads": 35, "Email & CRM": 15, "Content/SEO": 10}
    )


class ScenarioCalculateRequest(BaseModel):
    workspace_id: int | None = None
    name: str = Field(default="Untitled Scenario", max_length=160)
    notes: str = ""
    base_inputs: ScenarioInputs
    adjusted_inputs: ScenarioInputs
    save: bool = False


# --- Reports ---
class ReportCreateRequest(BaseModel):
    workspace_id: int
    dataset_id: int | None = None
    title: str = Field(default="Marketing Intelligence Report", max_length=200)
    report_type: str = Field(default="overall")
    reporting_period: str = Field(default="All available dates")


# --- Settings ---
class AISettingsUpdate(BaseModel):
    ai_provider: str = Field(default="none")
    ai_api_key: str | None = None
    ai_model: str = Field(default="")
    ai_base_url: str = Field(default="")
    ai_allow_pii: bool = False
