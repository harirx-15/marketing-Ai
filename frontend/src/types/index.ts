export interface Workspace {
  id: number;
  name: string;
  industry: string;
  description: string;
  currency: string;
  is_demo: boolean;
  dataset_count: number;
  created_at: string;
  updated_at: string;
}

export interface DatasetColumn {
  id: number;
  column_name: string;
  original_dtype: string;
  inferred_role: string;
  detected_metric: string | null;
  mapped_metric: string | null;
  mapping_confidence: number;
  null_count: number;
  unique_count: number;
  sample_values: unknown[];
}

export interface DataQualityReport {
  id: number;
  dataset_id: number;
  total_rows: number;
  total_columns: number;
  missing_cells: number;
  duplicate_rows: number;
  invalid_dates_count: number;
  outlier_columns: Record<string, {
    outlier_count: number;
    lower_bound: number;
    upper_bound: number;
    min_value: number;
    max_value: number;
  }>;
  dtype_distribution: Record<string, number>;
  completeness_pct: number;
  warnings: string[];
  inconsistent_formats: { column: string; issue: string }[];
  created_at: string;
}

export interface CleaningOperation {
  id: number;
  operation_type: string;
  rows_affected: number;
  summary: string;
  created_at: string;
}

export interface DatasetSummary {
  id: number;
  workspace_id: number;
  name: string;
  original_filename: string;
  file_format: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  detected_category: string;
  confirmed_category: string;
  classification_confidence: number;
  classification_rationale: string;
  is_confirmed: boolean;
  is_demo: boolean;
  status: string;
  has_cleaned_version: boolean;
  created_at: string;
  updated_at: string;
}

export interface DatasetDetail extends DatasetSummary {
  columns: DatasetColumn[];
  quality_report: DataQualityReport | null;
  cleaning_operations: CleaningOperation[];
  preview_rows: Record<string, unknown>[];
}

export interface KPIItem {
  key: string;
  label: string;
  value: number;
  format: 'currency' | 'percent' | 'number' | 'multiplier';
}

export interface AnalyticsResponse {
  dataset_id: number;
  dataset_name: string;
  row_count: number;
  currency: string;
  category: string;
  metric_map: Record<string, string>;
  kpis: KPIItem[];
  unavailable_metrics: { metric: string; reason: string }[];
  trends: Record<string, string | number>[];
  campaign_comparison: Record<string, string | number>[];
  channel_comparison: Record<string, string | number>[];
  funnel: { stage: string; value: number; pct_of_top: number; step_rate_pct?: number }[];
  correlations: { metric_a: string; metric_b: string; correlation: number; strength: string }[];
  anomalies: { scope: string; description: string; direction: string; date?: string; campaign?: string }[];
  period_comparison: {
    previous_range: string;
    current_range: string;
    metrics: Record<string, { previous_period: number; current_period: number; change_pct: number | null }>;
  } | null;
  general_summary: {
    numeric_columns?: { column: string; count: number; sum: number; mean: number; median: number; min: number; max: number }[];
    categorical_columns?: { column: string; unique_count: number; top_values: { value: string; count: number }[] }[];
  };
  available_filters: Record<string, string[]>;
  insights: { type: string; title: string; evidence: string; recommendation: string }[];
}

export interface ForecastPoint {
  date: string;
  actual: number | null;
  predicted: number | null;
  lower: number | null;
  upper: number | null;
}

export interface ForecastResult {
  id?: number;
  target_metric: string;
  date_column: string;
  frequency: string;
  horizon_days: number;
  best_model: string;
  status: string;
  eligibility_notes: string;
  explanation: string;
  recommendations: string[];
  model_comparisons: {
    model_name: string;
    mae: number | null;
    rmse: number | null;
    mape: number | null;
    is_best: boolean;
    notes: string;
  }[];
  forecast_points: ForecastPoint[];
  created_at?: string;
}

export interface LeadRecordItem {
  id?: number;
  external_lead_id: string;
  lead_name: string;
  email: string;
  phone: string;
  company_name?: string;
  last_interaction?: string;
  priority?: 'high' | 'medium' | 'low';
  rescue_status?: 'pending' | 'contacted' | 'converted' | 'not_interested' | 'excluded';
  recommended_action?: string;
  notes?: string;
  source: string;
  status: string;
  industry: string;
  location: string;
  budget: number | null;
  interest: string;
  score: number;
  tier: 'Hot' | 'Warm' | 'Cold';
  conversion_probability: number | null;
  scoring_method: string;
  score_reasons: string[];
  follow_up_date: string | null;
  is_overdue: boolean;
  rescue_flag: boolean;
  rescue_reason: string;
}

export interface AutomationWorkflow {
  id: number;
  workspace_id: number;
  name: string;
  description: string;
  trigger_type: string;
  trigger_config: Record<string, unknown>;
  conditions: { field: string; operator: string; value: string | number | boolean }[];
  actions: { type: string; config: Record<string, unknown> }[];
  require_approval: boolean;
  is_enabled: boolean;
  created_at: string;
}

export interface WorkflowExecution {
  id: number;
  workflow_id: number;
  workflow_name: string;
  dataset_id: number | null;
  status: string;
  matched_count: number;
  trigger_summary: string;
  actions_output: Record<string, unknown>[];
  error_message: string | null;
  executed_at: string;
}

export interface TaskItem {
  id: number;
  title: string;
  description: string;
  priority: string;
  status: string;
  action_type: string;
  draft_content: string;
  target_ref: string;
  created_at: string;
}

export interface AISettings {
  ai_provider: string;
  ai_model: string;
  ai_base_url: string;
  ai_allow_pii: boolean;
  api_key_configured: boolean;
  api_key_source: string;
  masked_key?: string;
  storage_mode?: string;
  google_ai_studio_url?: string;
  last_checked_at?: string | null;
  last_check_status?: string;
  last_error_message?: string;
  last_checked_message?: string;
}

export interface ModuleAIResponse {
  answer: string;
  evidence: string[];
  recommendations: string[];
  limitations: string[];
  provider_used: string;
  ai_error?: {
    error_code: string;
    message: string;
    retryable: boolean;
    action_hint: string;
    google_ai_studio_url: string;
  };
  proposed_workflow?: {
    name: string;
    description: string;
    trigger_type: string;
    conditions: { field: string; operator: string; value: string | number | boolean }[];
    actions: { type: string; config: Record<string, unknown> }[];
    require_approval: boolean;
    logic_explanation: string;
    missing_conditions: string[];
    conflict_warnings: string[];
    safeguards: string[];
  };
  proposed_task?: {
    title: string;
    description: string;
    priority: string;
  };
  strategy_recommendation?: {
    recommended_segment: string;
    recommended_channel: string;
    recommended_message_type: string;
    recommended_tone: string;
    suggested_subject: string;
    suggested_whatsapp_message: string;
    recommended_cta: string;
    reasons: string[];
    estimated_eligible_count: number;
  };
}
