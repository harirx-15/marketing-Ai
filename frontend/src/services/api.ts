const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; app: string }>('/health'),

  // Workspaces
  listWorkspaces: () => request<import('../types').Workspace[]>('/workspaces'),
  createWorkspace: (body: { name: string; industry: string; description: string; currency: string }) =>
    request<import('../types').Workspace>('/workspaces', { method: 'POST', body: JSON.stringify(body) }),
  updateWorkspace: (id: number, body: Partial<{ name: string; industry: string; description: string; currency: string }>) =>
    request<import('../types').Workspace>(`/workspaces/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteWorkspace: (id: number) =>
    request<{ message: string }>(`/workspaces/${id}`, { method: 'DELETE' }),

  // Datasets
  getDatasetMetaOptions: () =>
    request<{ categories: { key: string; label: string }[]; canonical_metrics: string[] }>('/datasets/meta/options'),
  listDatasets: (workspaceId: number) =>
    request<import('../types').DatasetSummary[]>(`/datasets?workspace_id=${workspaceId}`),
  uploadDataset: (workspaceId: number, file: File, name?: string) => {
    const fd = new FormData();
    fd.append('workspace_id', String(workspaceId));
    if (name) fd.append('name', name);
    fd.append('file', file);
    return request<import('../types').DatasetDetail>('/datasets/upload', { method: 'POST', body: fd });
  },
  getDatasetDetail: (datasetId: number, useCleaned = true) =>
    request<import('../types').DatasetDetail>(`/datasets/${datasetId}?use_cleaned=${useCleaned}`),
  updateMapping: (datasetId: number, body: { confirmed_category?: string; mappings: Record<string, string | null>; confirm_dataset: boolean }) =>
    request<import('../types').DatasetDetail>(`/datasets/${datasetId}/mapping`, { method: 'PUT', body: JSON.stringify(body) }),
  cleanDataset: (datasetId: number, body: Record<string, unknown>) =>
    request<import('../types').DatasetDetail>(`/datasets/${datasetId}/clean`, { method: 'POST', body: JSON.stringify(body) }),
  deleteDataset: (datasetId: number) =>
    request<{ message: string }>(`/datasets/${datasetId}`, { method: 'DELETE' }),

  // Analytics
  runAnalytics: (datasetId: number, body: { date_from?: string | null; date_to?: string | null; filters?: Record<string, string>; use_cleaned?: boolean }) =>
    request<import('../types').AnalyticsResponse>(`/analytics/${datasetId}`, { method: 'POST', body: JSON.stringify(body) }),

  // AI Analyst
  askAI: (datasetId: number, question: string, includeForecast = true) =>
    request<{ id: number; answer: string; evidence: string[]; limitations: string[]; recommendations: string[]; provider_used: string; created_at: string; ai_error?: import('../types').ModuleAIResponse['ai_error'] }>(
      '/ai/ask',
      { method: 'POST', body: JSON.stringify({ dataset_id: datasetId, question, include_forecast_context: includeForecast }) }
    ),
  askModuleAssistant: (body: {
    module: string;
    workspace_id: number;
    dataset_id?: number | null;
    question: string;
    history?: { role: string; content: string }[];
    extra?: Record<string, unknown>;
  }) =>
    request<import('../types').ModuleAIResponse>('/ai/assistant', { method: 'POST', body: JSON.stringify(body) }),
  getAIHistory: (datasetId: number) =>
    request<{ id: number; question: string; answer: string; evidence: string[]; limitations: string[]; recommendations: string[]; provider_used: string; created_at: string }[]>(
      `/ai/${datasetId}/history`
    ),

  // Forecasting
  getForecastEligibility: (datasetId: number) =>
    request<{
      eligible: boolean;
      reason: string;
      date_columns: string[];
      target_metrics: { column_name: string; mapped_metric: string | null; label: string }[];
      detected_frequency: string | null;
      observation_count: number;
    }>(`/forecasting/${datasetId}/eligibility`),
  runForecast: (body: { dataset_id: number; target_metric: string; date_column?: string; horizon_days: number }) =>
    request<import('../types').ForecastResult>('/forecasting/run', { method: 'POST', body: JSON.stringify(body) }),
  getForecastHistory: (datasetId: number) =>
    request<import('../types').ForecastResult[]>(`/forecasting/${datasetId}/history`),

  // Segmentation
  getSegmentationOptions: (datasetId: number) =>
    request<{ eligible: boolean; recommended_method: string | null; methods: { key: string; label: string; reason: string }[] }>(
      `/segmentation/${datasetId}/options`
    ),
  runSegmentation: (body: { dataset_id: number; method: string; n_clusters: number }) =>
    request<{
      method: string;
      message: string;
      segments: {
        segment_name: string;
        segment_size: number;
        pct_of_total: number;
        characteristics: Record<string, number>;
        interpretation: string;
        recommended_actions: string[];
      }[];
      labeled_records: Record<string, unknown>[];
    }>('/segmentation/run', { method: 'POST', body: JSON.stringify(body) }),

  // Leads & Lead Rescue
  analyzeLeads: (body: { dataset_id: number; hot_threshold: number; warm_threshold: number }) =>
    request<{
      applicable: boolean;
      reason: string;
      scoring_method: string;
      scoring_notes?: string;
      summary: Record<string, number>;
      source_analysis: Record<string, unknown>[];
      leads: import('../types').LeadRecordItem[];
      rescue_opportunities: import('../types').LeadRecordItem[];
    }>('/leads/analyze', { method: 'POST', body: JSON.stringify(body) }),
  draftLeadMessage: (body: { lead_id: number; channel: string; tone: string }) =>
    request<{ subject: string; body: string; approval_notice: string }>('/leads/draft-message', { method: 'POST', body: JSON.stringify(body) }),
  updateLeadRescue: (leadId: number, body: { priority?: string; rescue_status?: string; notes?: string }) =>
    request<{ id: number; priority: string; rescue_status: string; rescue_flag: boolean; notes: string }>(`/leads/${leadId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  createLeadTask: (leadId: number, body: { title?: string; priority?: string; due_note?: string }) =>
    request<{ task_id: number; title: string; priority: string; status: string }>(`/leads/${leadId}/create-task`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Campaigns
  analyzeCampaigns: (datasetId: number) =>
    request<{
      applicable: boolean;
      reason?: string;
      currency?: string;
      campaigns: Record<string, unknown>[];
      channels: Record<string, unknown>[];
      top_performers: Record<string, unknown>[];
      underperformers: Record<string, unknown>[];
      trends: Record<string, unknown>[];
      recommendations: string[];
    }>(`/campaigns/${datasetId}`),
  createCampaignTask: (body: { workspace_id: number; title: string; description: string; priority: string }) =>
    request<{ task_id: number; title: string; priority: string; status: string }>('/campaigns/create-task', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Automation
  listWorkflows: (workspaceId: number) =>
    request<import('../types').AutomationWorkflow[]>(`/automation/workflows?workspace_id=${workspaceId}`),
  createWorkflow: (body: Record<string, unknown>) =>
    request<import('../types').AutomationWorkflow>('/automation/workflows', { method: 'POST', body: JSON.stringify(body) }),
  updateWorkflow: (workflowId: number, body: Record<string, unknown>) =>
    request<import('../types').AutomationWorkflow>(`/automation/workflows/${workflowId}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteWorkflow: (workflowId: number) =>
    request<{ message: string }>(`/automation/workflows/${workflowId}`, { method: 'DELETE' }),
  runWorkflow: (workflowId: number, body: { dataset_id: number | null; dry_run: boolean }) =>
    request<{ execution_id: number; status: string; matched_count: number; trigger_summary: string; actions_output: Record<string, unknown>[] }>(
      `/automation/workflows/${workflowId}/run`,
      { method: 'POST', body: JSON.stringify(body) }
    ),
  listExecutions: (workspaceId: number) =>
    request<import('../types').WorkflowExecution[]>(`/automation/executions?workspace_id=${workspaceId}`),
  listTasks: (workspaceId: number) =>
    request<import('../types').TaskItem[]>(`/automation/tasks?workspace_id=${workspaceId}`),
  updateTaskStatus: (taskId: number, status: string) =>
    request<{ id: number; status: string; title: string }>(`/automation/tasks/${taskId}`, { method: 'PATCH', body: JSON.stringify({ status }) }),

  // Simulator
  calculateScenario: (body: Record<string, unknown>) =>
    request<{
      saved_id: number | null;
      simulation_disclaimer: string;
      base_outputs: Record<string, unknown>;
      adjusted_outputs: Record<string, unknown>;
      deltas: Record<string, number>;
    }>('/simulator/calculate', { method: 'POST', body: JSON.stringify(body) }),
  listScenarios: (workspaceId: number) =>
    request<Record<string, unknown>[]>(`/simulator/saved?workspace_id=${workspaceId}`),
  deleteScenario: (scenarioId: number) =>
    request<{ message: string }>(`/simulator/saved/${scenarioId}`, { method: 'DELETE' }),

  // Reports
  listReports: (workspaceId: number) =>
    request<Record<string, unknown>[]>(`/reports?workspace_id=${workspaceId}`),
  createReport: (body: { workspace_id: number; dataset_id: number | null; title: string; report_type: string; reporting_period: string }) =>
    request<Record<string, unknown>>('/reports', { method: 'POST', body: JSON.stringify(body) }),

  // Settings & Demo
  getAISettings: () => request<import('../types').AISettings>('/settings/ai'),
  updateAISettings: (body: Record<string, unknown>) =>
    request<import('../types').AISettings>('/settings/ai', { method: 'PUT', body: JSON.stringify(body) }),
  testAIConnection: (body: { ai_provider: string; ai_api_key?: string; ai_model: string; ai_base_url?: string }) =>
    request<{ connected: boolean; provider: string; model?: string; details?: string; error_code?: string; message?: string; action_hint?: string; google_ai_studio_url?: string }>(
      '/settings/ai/test',
      { method: 'POST', body: JSON.stringify(body) }
    ),
  clearAIKey: (provider = 'google_ai_studio') =>
    request<import('../types').AISettings>(`/settings/ai/clear?provider=${encodeURIComponent(provider)}`, { method: 'POST' }),
  getAIModels: (provider = 'google_ai_studio') =>
    request<{ provider: string; models: { id: string; label: string }[] }>(`/settings/ai/models?provider=${encodeURIComponent(provider)}`),

  // Cloudflare Workers AI (Image Generation)
  getImageAISettings: () =>
    request<{
      provider: string;
      token_configured: boolean;
      token_source: string;
      masked_token: string;
      masked_account_id: string;
      account_id_configured: boolean;
      default_image_model: string;
      models: { id: string; label: string; provider?: string }[];
      cloudflare_dashboard_url: string;
    }>('/settings/image-ai'),
  updateImageAISettings: (body: { cloudflare_api_token?: string; cloudflare_account_id?: string; default_image_model?: string }) =>
    request<any>('/settings/image-ai', { method: 'PUT', body: JSON.stringify(body) }),
  testImageAIConnection: (body: { cloudflare_api_token?: string; cloudflare_account_id?: string }) =>
    request<{
      connected: boolean;
      token_valid: boolean;
      masked_account_id?: string;
      details?: string;
      error_code?: string;
      message?: string;
      action_hint?: string;
    }>('/settings/image-ai/test', { method: 'POST', body: JSON.stringify(body) }),
  clearImageAIKey: () =>
    request<any>('/settings/image-ai/clear', { method: 'POST' }),

  getDemoCatalog: () =>
    request<{ key: string; filename: string; format: string; title: string; category: string; description: string }[]>('/demo/catalog'),
  bootstrapDemo: () =>
    request<{ workspace_id: number; workspace_name: string; is_demo: boolean; datasets_loaded: number; message: string }>(
      '/demo/bootstrap',
      { method: 'POST' }
    ),
  loadSampleIntoWorkspace: (sampleKey: string, workspaceId: number) =>
    request<{ dataset_id: number; name: string; is_demo: boolean }>(
      `/demo/load-sample/${sampleKey}?workspace_id=${workspaceId}`,
      { method: 'POST' }
    ),
};
