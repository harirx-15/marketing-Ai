from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    industry: Mapped[str] = mapped_column(String(100), default="General")
    description: Mapped[str] = mapped_column(Text, default="")
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    datasets: Mapped[list["Dataset"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    workflows: Mapped[list["AutomationWorkflow"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    scenarios: Mapped[list["Scenario"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    reports: Mapped[list["Report"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (Index("ix_datasets_workspace", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    cleaned_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    detected_category: Mapped[str] = mapped_column(String(80), default="general_marketing")
    confirmed_category: Mapped[str] = mapped_column(String(80), default="general_marketing")
    classification_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    classification_rationale: Mapped[str] = mapped_column(Text, default="")
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(40), default="uploaded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace: Mapped["Workspace"] = relationship(back_populates="datasets")
    columns: Mapped[list["DatasetColumn"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    quality_reports: Mapped[list["DataQualityReport"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    cleaning_operations: Mapped[list["CleaningOperation"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    analyses: Mapped[list["AnalysisResult"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    forecasts: Mapped[list["ForecastRun"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    segments: Mapped[list["CustomerSegment"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    leads: Mapped[list["LeadRecord"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class DatasetColumn(Base):
    __tablename__ = "dataset_columns"
    __table_args__ = (Index("ix_dataset_columns_dataset", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    column_name: Mapped[str] = mapped_column(String(200), nullable=False)
    original_dtype: Mapped[str] = mapped_column(String(50), default="string")
    inferred_role: Mapped[str] = mapped_column(String(40), default="categorical")
    detected_metric: Mapped[str | None] = mapped_column(String(80), nullable=True)
    mapped_metric: Mapped[str | None] = mapped_column(String(80), nullable=True)
    mapping_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    null_count: Mapped[int] = mapped_column(Integer, default=0)
    unique_count: Mapped[int] = mapped_column(Integer, default=0)
    sample_values_json: Mapped[str] = mapped_column(Text, default="[]")

    dataset: Mapped["Dataset"] = relationship(back_populates="columns")


class DataQualityReport(Base):
    __tablename__ = "data_quality_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    total_columns: Mapped[int] = mapped_column(Integer, default=0)
    missing_cells: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0)
    invalid_dates_count: Mapped[int] = mapped_column(Integer, default=0)
    outlier_columns_json: Mapped[str] = mapped_column(Text, default="{}")
    dtype_distribution_json: Mapped[str] = mapped_column(Text, default="{}")
    completeness_pct: Mapped[float] = mapped_column(Float, default=100.0)
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    inconsistent_formats_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="quality_reports")


class CleaningOperation(Base):
    __tablename__ = "cleaning_operations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    operation_type: Mapped[str] = mapped_column(String(80), nullable=False)
    parameters_json: Mapped[str] = mapped_column(Text, default="{}")
    rows_affected: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="cleaning_operations")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    __table_args__ = (Index("ix_analysis_ws_ds", "workspace_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(60), default="full")
    filters_json: Mapped[str] = mapped_column(Text, default="{}")
    kpis_json: Mapped[str] = mapped_column(Text, default="{}")
    insights_json: Mapped[str] = mapped_column(Text, default="[]")
    charts_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="analyses")


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (Index("ix_forecast_ws_ds", "workspace_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    target_metric: Mapped[str] = mapped_column(String(120), nullable=False)
    date_column: Mapped[str] = mapped_column(String(120), nullable=False)
    frequency: Mapped[str] = mapped_column(String(20), default="D")
    horizon_days: Mapped[int] = mapped_column(Integer, default=30)
    best_model: Mapped[str] = mapped_column(String(80), default="naive")
    status: Mapped[str] = mapped_column(String(40), default="completed")
    eligibility_notes: Mapped[str] = mapped_column(Text, default="")
    explanation: Mapped[str] = mapped_column(Text, default="")
    recommendations_json: Mapped[str] = mapped_column(Text, default="[]")
    forecast_points_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="forecasts")
    metrics: Mapped[list["ForecastMetric"]] = relationship(back_populates="forecast_run", cascade="all, delete-orphan")


class ForecastMetric(Base):
    __tablename__ = "forecast_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    forecast_run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    mape: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_best: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")

    forecast_run: Mapped["ForecastRun"] = relationship(back_populates="metrics")


class CustomerSegment(Base):
    __tablename__ = "customer_segments"
    __table_args__ = (Index("ix_segments_ws_ds", "workspace_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    method: Mapped[str] = mapped_column(String(60), nullable=False)
    segment_name: Mapped[str] = mapped_column(String(120), nullable=False)
    segment_size: Mapped[int] = mapped_column(Integer, default=0)
    pct_of_total: Mapped[float] = mapped_column(Float, default=0.0)
    characteristics_json: Mapped[str] = mapped_column(Text, default="{}")
    interpretation: Mapped[str] = mapped_column(Text, default="")
    recommended_actions_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="segments")


class LeadRecord(Base):
    __tablename__ = "lead_records"
    __table_args__ = (Index("ix_leads_ws_ds", "workspace_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    external_lead_id: Mapped[str] = mapped_column(String(100), default="")
    lead_name: Mapped[str] = mapped_column(String(160), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    source: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(80), default="")
    industry: Mapped[str] = mapped_column(String(100), default="")
    location: Mapped[str] = mapped_column(String(100), default="")
    budget: Mapped[float | None] = mapped_column(Float, nullable=True)
    interest: Mapped[str] = mapped_column(String(120), default="")
    company_name: Mapped[str] = mapped_column(String(160), default="")
    last_interaction: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    rescue_status: Mapped[str] = mapped_column(String(30), default="pending")
    recommended_action: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    tier: Mapped[str] = mapped_column(String(20), default="Cold")
    conversion_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    scoring_method: Mapped[str] = mapped_column(String(40), default="rule_based")
    score_reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    follow_up_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    is_overdue: Mapped[bool] = mapped_column(Boolean, default=False)
    rescue_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    rescue_reason: Mapped[str] = mapped_column(Text, default="")
    raw_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="leads")


class AutomationWorkflow(Base):
    __tablename__ = "automation_workflows"
    __table_args__ = (Index("ix_workflows_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    trigger_type: Mapped[str] = mapped_column(String(80), nullable=False)
    trigger_config_json: Mapped[str] = mapped_column(Text, default="{}")
    conditions_json: Mapped[str] = mapped_column(Text, default="[]")
    actions_json: Mapped[str] = mapped_column(Text, default="[]")
    require_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace: Mapped["Workspace"] = relationship(back_populates="workflows")
    executions: Mapped[list["WorkflowExecution"]] = relationship(back_populates="workflow", cascade="all, delete-orphan")


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"
    __table_args__ = (Index("ix_wf_exec_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("automation_workflows.id", ondelete="CASCADE"), nullable=False)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="completed")
    matched_count: Mapped[int] = mapped_column(Integer, default=0)
    trigger_summary: Mapped[str] = mapped_column(Text, default="")
    actions_output_json: Mapped[str] = mapped_column(Text, default="[]")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    workflow: Mapped["AutomationWorkflow"] = relationship(back_populates="executions")


class TaskItem(Base):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    workflow_execution_id: Mapped[int | None] = mapped_column(ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    status: Mapped[str] = mapped_column(String(30), default="pending_approval")
    action_type: Mapped[str] = mapped_column(String(60), default="task")
    draft_content: Mapped[str] = mapped_column(Text, default="")
    target_ref: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    base_inputs_json: Mapped[str] = mapped_column(Text, default="{}")
    adjusted_inputs_json: Mapped[str] = mapped_column(Text, default="{}")
    base_outputs_json: Mapped[str] = mapped_column(Text, default="{}")
    adjusted_outputs_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    workspace: Mapped["Workspace"] = relationship(back_populates="scenarios")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    report_type: Mapped[str] = mapped_column(String(60), default="overall")
    reporting_period: Mapped[str] = mapped_column(String(120), default="All available dates")
    content_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    workspace: Mapped["Workspace"] = relationship(back_populates="reports")


class AIAnalysisHistory(Base):
    __tablename__ = "ai_analysis_history"
    __table_args__ = (Index("ix_ai_hist_ws_ds", "workspace_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    limitations_json: Mapped[str] = mapped_column(Text, default="[]")
    recommendations_json: Mapped[str] = mapped_column(Text, default="[]")
    provider_used: Mapped[str] = mapped_column(String(60), default="local_analytical_engine")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# ==============================================================================
# PERSONALIZED CUSTOMER COMMUNICATION AUTOMATION MODELS
# ==============================================================================

class CustomerContact(Base):
    __tablename__ = "customer_contacts"
    __table_args__ = (
        Index("ix_contacts_ws_email", "workspace_id", "normalized_email"),
        Index("ix_contacts_ws_phone", "workspace_id", "normalized_phone"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    source_dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    external_customer_id: Mapped[str] = mapped_column(String(120), default="")
    full_name: Mapped[str] = mapped_column(String(180), default="")
    first_name: Mapped[str] = mapped_column(String(100), default="")
    email: Mapped[str] = mapped_column(String(220), default="")
    normalized_email: Mapped[str] = mapped_column(String(220), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    normalized_phone: Mapped[str] = mapped_column(String(60), default="")
    company_name: Mapped[str] = mapped_column(String(180), default="")
    location: Mapped[str] = mapped_column(String(120), default="")
    product_interest: Mapped[str] = mapped_column(String(200), default="")
    purchase_history: Mapped[str] = mapped_column(Text, default="")
    customer_category: Mapped[str] = mapped_column(String(100), default="")
    lead_status: Mapped[str] = mapped_column(String(80), default="")
    preferences: Mapped[str] = mapped_column(Text, default="")
    previous_interactions: Mapped[str] = mapped_column(Text, default="")
    last_purchase_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    follow_up_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    behavior_summary: Mapped[str] = mapped_column(Text, default="")
    lead_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_valid_email: Mapped[bool] = mapped_column(Boolean, default=False)
    is_valid_phone: Mapped[bool] = mapped_column(Boolean, default=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate_reason: Mapped[str] = mapped_column(String(200), default="")
    custom_fields_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    consents: Mapped[list["ConsentRecord"]] = relationship(back_populates="contact", cascade="all, delete-orphan")


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    __table_args__ = (Index("ix_consent_ws_contact_ch", "workspace_id", "contact_id", "channel"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    contact_id: Mapped[int] = mapped_column(ForeignKey("customer_contacts.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)  # email, sms, whatsapp
    status: Mapped[str] = mapped_column(String(30), default="unknown")  # opted_in, opted_out, unknown
    consent_source: Mapped[str] = mapped_column(String(120), default="")
    consent_timestamp: Mapped[str | None] = mapped_column(String(60), nullable=True)
    jurisdiction: Mapped[str] = mapped_column(String(40), default="IN_DPDP_TRAI")
    dlt_consent_id: Mapped[str] = mapped_column(String(120), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    contact: Mapped["CustomerContact"] = relationship(back_populates="consents")


class SuppressionEntry(Base):
    __tablename__ = "suppression_list"
    __table_args__ = (Index("ix_suppression_ws_val", "workspace_id", "channel", "normalized_value"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), default="email")  # email, sms, whatsapp, all
    normalized_value: Mapped[str] = mapped_column(String(220), nullable=False)
    reason: Mapped[str] = mapped_column(String(80), default="unsubscribed")  # unsubscribed, bounced, do_not_contact, manual
    notes: Mapped[str] = mapped_column(Text, default="")
    source_campaign_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommunicationProviderConfig(Base):
    __tablename__ = "communication_provider_configs"
    __table_args__ = (Index("ix_comm_prov_ws_ch", "workspace_id", "channel"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)  # email, sms, whatsapp
    provider_name: Mapped[str] = mapped_column(String(60), default="simulation")
    sender_name: Mapped[str] = mapped_column(String(160), default="")
    sender_email: Mapped[str] = mapped_column(String(220), default="")
    sender_phone: Mapped[str] = mapped_column(String(60), default="")
    dlt_entity_id: Mapped[str] = mapped_column(String(120), default="")
    dlt_header_id: Mapped[str] = mapped_column(String(40), default="")
    whatsapp_phone_number_id: Mapped[str] = mapped_column(String(120), default="")
    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, default=30)
    frequency_cap_days: Mapped[int] = mapped_column(Integer, default=7)
    frequency_cap_max: Mapped[int] = mapped_column(Integer, default=3)
    compliance_region: Mapped[str] = mapped_column(String(40), default="IN_DPDP_TRAI")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CommunicationTemplate(Base):
    __tablename__ = "communication_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(30), default="email")
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    campaign_type: Mapped[str] = mapped_column(String(60), default="custom")
    subject_template: Mapped[str] = mapped_column(String(255), default="")
    body_template: Mapped[str] = mapped_column(Text, default="")
    dlt_template_id: Mapped[str] = mapped_column(String(120), default="")
    whatsapp_template_name: Mapped[str] = mapped_column(String(120), default="")
    approval_status: Mapped[str] = mapped_column(String(40), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommunicationCampaign(Base):
    __tablename__ = "communication_campaigns"
    __table_args__ = (Index("ix_comm_camp_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    channel: Mapped[str] = mapped_column(String(30), default="email")  # email, sms, whatsapp
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    campaign_type: Mapped[str] = mapped_column(String(80), default="follow_up")
    message_category: Mapped[str] = mapped_column(String(30), default="promotional")  # promotional, transactional
    objective: Mapped[str] = mapped_column(Text, default="")
    product_info: Mapped[str] = mapped_column(Text, default="")
    main_offer: Mapped[str] = mapped_column(Text, default="")
    cta: Mapped[str] = mapped_column(String(200), default="")
    brand_name: Mapped[str] = mapped_column(String(160), default="")
    tone: Mapped[str] = mapped_column(String(60), default="professional_b2b")
    important_details: Mapped[str] = mapped_column(Text, default="")
    target_segment_json: Mapped[str] = mapped_column(Text, default="{}")
    dlt_template_id: Mapped[str] = mapped_column(String(120), default="")
    whatsapp_template_name: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(40), default="draft")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[str] = mapped_column(String(120), default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provider_used: Mapped[str] = mapped_column(String(60), default="")
    sender_email: Mapped[str] = mapped_column(String(220), default="")
    cc_emails: Mapped[str] = mapped_column(Text, default="")
    bcc_emails: Mapped[str] = mapped_column(Text, default="")
    recipient_source_mode: Mapped[str] = mapped_column(String(30), default="dataset")  # dataset, manual, mixed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    recipients: Mapped[list["CampaignRecipient"]] = relationship(back_populates="campaign", cascade="all, delete-orphan")


class CampaignRecipient(Base):
    __tablename__ = "campaign_recipients"
    __table_args__ = (
        Index("ix_camp_rec_camp", "campaign_id"),
        Index("ix_camp_rec_ws", "workspace_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("communication_campaigns.id", ondelete="CASCADE"), nullable=False)
    contact_id: Mapped[int] = mapped_column(ForeignKey("customer_contacts.id", ondelete="CASCADE"), nullable=False)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    unsubscribe_token: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(180), default="")
    recipient_email: Mapped[str] = mapped_column(String(220), default="")
    recipient_phone: Mapped[str] = mapped_column(String(60), default="")
    subject: Mapped[str] = mapped_column(String(255), default="")
    subject_variants_json: Mapped[str] = mapped_column(Text, default="[]")
    body_text: Mapped[str] = mapped_column(Text, default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    variant_label: Mapped[str] = mapped_column(String(40), default="A")
    quality_score: Mapped[float] = mapped_column(Float, default=100.0)
    quality_warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    validation_status: Mapped[str] = mapped_column(String(40), default="valid")  # valid, invalid, suppressed, no_consent, duplicate, frequency_capped
    approval_status: Mapped[str] = mapped_column(String(30), default="pending")  # pending, approved, excluded
    delivery_status: Mapped[str] = mapped_column(String(40), default="draft")  # draft, pending_approval, scheduled, queued, sent, accepted_by_provider, delivered, bounced, failed, cancelled, simulated
    provider_message_id: Mapped[str] = mapped_column(String(200), default="")
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    opens_count: Mapped[int] = mapped_column(Integer, default=0)
    clicks_count: Mapped[int] = mapped_column(Integer, default=0)
    replied: Mapped[bool] = mapped_column(Boolean, default=False)
    converted: Mapped[bool] = mapped_column(Boolean, default=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    campaign: Mapped["CommunicationCampaign"] = relationship(back_populates="recipients")


class MessageDeliveryEvent(Base):
    __tablename__ = "message_delivery_events"
    __table_args__ = (Index("ix_msg_events_camp", "campaign_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("communication_campaigns.id", ondelete="CASCADE"), nullable=False)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("campaign_recipients.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(160), default="")
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommunicationAuditLog(Base):
    __tablename__ = "communication_audit_logs"
    __table_args__ = (Index("ix_comm_audit_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    actor: Mapped[str] = mapped_column(String(80), default="user")
    target_type: Mapped[str] = mapped_column(String(60), default="")
    target_id: Mapped[str] = mapped_column(String(80), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GmailSenderAccount(Base):
    __tablename__ = "gmail_sender_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_email: Mapped[str] = mapped_column(String(220), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), default="")
    verified_email: Mapped[str] = mapped_column(String(220), default="")
    status: Mapped[str] = mapped_column(String(40), default="not_connected")  # not_connected, pending_verification, connected, token_expired, error
    auth_method: Mapped[str] = mapped_column(String(20), default="smtp")  # smtp, oauth
    smtp_host: Mapped[str] = mapped_column(String(120), default="smtp.gmail.com")
    smtp_port: Mapped[int] = mapped_column(Integer, default=587)
    smtp_username: Mapped[str] = mapped_column(String(220), default="")
    smtp_encryption: Mapped[str] = mapped_column(String(20), default="STARTTLS")
    smtp_configured: Mapped[bool] = mapped_column(Boolean, default=False)
    scopes_json: Mapped[str] = mapped_column(Text, default="[]")
    last_connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CreativeAsset(Base):
    __tablename__ = "creative_assets"
    __table_args__ = (
        Index("ix_creative_assets_ws", "workspace_id"),
        Index("ix_creative_assets_type", "asset_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    brand_name: Mapped[str] = mapped_column(String(160), default="")
    product_service: Mapped[str] = mapped_column(String(200), default="")
    asset_type: Mapped[str] = mapped_column(String(60), nullable=False)  # image, blog, ad_copy, social_post, campaign_package, creative_prompt, content
    platform: Mapped[str] = mapped_column(String(60), default="universal")
    campaign_name: Mapped[str] = mapped_column(String(160), default="")
    prompt: Mapped[str] = mapped_column(Text, default="")
    content_text: Mapped[str] = mapped_column(Text, default="")
    content_json: Mapped[str] = mapped_column(Text, default="{}")
    image_path: Mapped[str] = mapped_column(String(500), default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    thumbnail_url: Mapped[str] = mapped_column(String(500), default="")
    aspect_ratio: Mapped[str] = mapped_column(String(20), default="1:1")
    visual_style: Mapped[str] = mapped_column(String(60), default="")
    model_used: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(40), default="ready")  # draft, ready, scheduled, archived
    tags: Mapped[str] = mapped_column(String(255), default="")
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class BlogArticle(Base):
    __tablename__ = "blog_articles"
    __table_args__ = (Index("ix_blog_articles_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    brand_name: Mapped[str] = mapped_column(String(160), default="")
    topic: Mapped[str] = mapped_column(String(300), default="")
    industry: Mapped[str] = mapped_column(String(100), default="")
    target_audience: Mapped[str] = mapped_column(String(200), default="")
    primary_keyword: Mapped[str] = mapped_column(String(120), default="")
    secondary_keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    search_intent: Mapped[str] = mapped_column(String(60), default="Informational")
    blog_type: Mapped[str] = mapped_column(String(60), default="SEO blog")
    article_length: Mapped[str] = mapped_column(String(40), default="medium")
    tone: Mapped[str] = mapped_column(String(40), default="Professional")
    language: Mapped[str] = mapped_column(String(40), default="English")
    seo_title: Mapped[str] = mapped_column(String(255), default="")
    meta_description: Mapped[str] = mapped_column(String(350), default="")
    slug: Mapped[str] = mapped_column(String(200), default="")
    headlines_json: Mapped[str] = mapped_column(Text, default="[]")
    outline_json: Mapped[str] = mapped_column(Text, default="[]")
    introduction: Mapped[str] = mapped_column(Text, default="")
    content_markdown: Mapped[str] = mapped_column(Text, default="")
    content_html: Mapped[str] = mapped_column(Text, default="")
    key_takeaways_json: Mapped[str] = mapped_column(Text, default="[]")
    faq_json: Mapped[str] = mapped_column(Text, default="[]")
    cta: Mapped[str] = mapped_column(String(300), default="")
    suggested_internal_links_json: Mapped[str] = mapped_column(Text, default="[]")
    featured_image_prompt: Mapped[str] = mapped_column(Text, default="")
    social_captions_json: Mapped[str] = mapped_column(Text, default="{}")
    fact_checking_notes: Mapped[str] = mapped_column(Text, default="")
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    reading_time_minutes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AdCopyGroup(Base):
    __tablename__ = "ad_copy_groups"
    __table_args__ = (Index("ix_ad_copy_groups_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="Untitled Ad Group")
    brand_name: Mapped[str] = mapped_column(String(160), default="")
    product_service: Mapped[str] = mapped_column(String(200), default="")
    target_audience: Mapped[str] = mapped_column(String(200), default="")
    platform: Mapped[str] = mapped_column(String(60), default="meta")
    campaign_objective: Mapped[str] = mapped_column(String(100), default="Conversions")
    offer: Mapped[str] = mapped_column(String(255), default="")
    price: Mapped[str] = mapped_column(String(80), default="")
    tone: Mapped[str] = mapped_column(String(40), default="Persuasive")
    cta: Mapped[str] = mapped_column(String(120), default="")
    character_limit: Mapped[int] = mapped_column(Integer, default=0)
    competitor_positioning: Mapped[str] = mapped_column(Text, default="")
    variations_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CampaignPackage(Base):
    __tablename__ = "campaign_packages"
    __table_args__ = (Index("ix_campaign_packages_ws", "workspace_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    campaign_name: Mapped[str] = mapped_column(String(200), nullable=False)
    brand_name: Mapped[str] = mapped_column(String(160), default="")
    product_service: Mapped[str] = mapped_column(String(200), default="")
    campaign_objective: Mapped[str] = mapped_column(String(100), default="")
    target_audience: Mapped[str] = mapped_column(String(255), default="")
    duration: Mapped[str] = mapped_column(String(80), default="30 days")
    budget: Mapped[str] = mapped_column(String(80), default="")
    market_location: Mapped[str] = mapped_column(String(120), default="")
    tone: Mapped[str] = mapped_column(String(40), default="Professional")
    platform: Mapped[str] = mapped_column(String(60), default="cross-platform")
    strategy_json: Mapped[str] = mapped_column(Text, default="{}")
    headlines_json: Mapped[str] = mapped_column(Text, default="[]")
    ad_copy_json: Mapped[str] = mapped_column(Text, default="[]")
    social_posts_json: Mapped[str] = mapped_column(Text, default="[]")
    blog_draft_json: Mapped[str] = mapped_column(Text, default="{}")
    email_draft_json: Mapped[str] = mapped_column(Text, default="{}")
    image_prompts_json: Mapped[str] = mapped_column(Text, default="[]")
    generated_images_json: Mapped[str] = mapped_column(Text, default="[]")
    cta_variations_json: Mapped[str] = mapped_column(Text, default="[]")
    schedule_recommendation_json: Mapped[str] = mapped_column(Text, default="[]")
    ab_testing_strategy: Mapped[str] = mapped_column(Text, default="")
    kpis_to_monitor_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(40), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ContentCalendarItem(Base):
    __tablename__ = "content_calendar_items"
    __table_args__ = (
        Index("ix_content_calendar_ws", "workspace_id"),
        Index("ix_content_calendar_date", "scheduled_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(60), default="social_post")  # blog, instagram, facebook, linkedin, google_ads, email, youtube, promotion
    platform: Mapped[str] = mapped_column(String(60), default="instagram")
    scheduled_date: Mapped[str] = mapped_column(String(30), nullable=False)  # ISO date string "YYYY-MM-DD"
    time_slot: Mapped[str] = mapped_column(String(20), default="10:00")
    status: Mapped[str] = mapped_column(String(30), default="draft")  # idea, draft, ready, scheduled, published
    campaign_name: Mapped[str] = mapped_column(String(160), default="")
    copy_text: Mapped[str] = mapped_column(Text, default="")
    image_asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_url: Mapped[str] = mapped_column(String(500), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
