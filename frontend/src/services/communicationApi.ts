const BASE = '/api/communication';

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const d = await res.json();
      if (d?.detail) msg = typeof d.detail === 'string' ? d.detail : JSON.stringify(d.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const commApi = {
  getMeta: () => req<{
    campaign_types: { key: string; label: string; default_cta: string }[];
    tones: string[];
    target_fields: string[];
    journey_presets: { key: string; name: string; description: string; trigger_type: string; campaign_type: string }[];
  }>('/meta'),

  getOverview: (workspaceId: number) => req<Record<string, unknown>>(`/overview?workspace_id=${workspaceId}`),

  // Contacts & Import
  previewDatasetContacts: (body: { dataset_id: number; column_overrides: Record<string, string | null>; limit?: number }) =>
    req<Record<string, unknown>>('/contacts/preview-dataset', { method: 'POST', body: JSON.stringify(body) }),
  importContacts: (body: Record<string, unknown>) =>
    req<{ imported: number; updated: number; duplicates_skipped: number; suppressed_added: number }>(
      '/contacts/import',
      { method: 'POST', body: JSON.stringify(body) }
    ),
  listContacts: (workspaceId: number, search = '') =>
    req<Record<string, unknown>[]>(`/contacts?workspace_id=${workspaceId}&search=${encodeURIComponent(search)}`),
  updateConsent: (contactId: number, body: { channel: string; status: string; consent_source: string; jurisdiction: string }) =>
    req<{ message: string }>(`/contacts/${contactId}/consent`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteContact: (contactId: number) =>
    req<{ message: string }>(`/contacts/${contactId}`, { method: 'DELETE' }),

  // Suppression & Audit
  listSuppression: (workspaceId: number) => req<Record<string, unknown>[]>(`/suppression?workspace_id=${workspaceId}`),
  addSuppression: (body: { workspace_id: number; channel: string; value: string; reason: string; notes?: string }) =>
    req<Record<string, unknown>>('/suppression', { method: 'POST', body: JSON.stringify(body) }),
  removeSuppression: (entryId: number) => req<{ message: string }>(`/suppression/${entryId}`, { method: 'DELETE' }),
  listAuditLogs: (workspaceId: number) => req<Record<string, unknown>[]>(`/audit-logs?workspace_id=${workspaceId}`),

  // AI Personalizer & Targeting
  generateEmail: (body: Record<string, unknown>) =>
    req<{
      subject: string;
      subject_variants: string[];
      body_text: string;
      body_html: string;
      quality_score: number;
      quality_warnings: string[];
      provider_used: string;
    }>('/ai/generate-email', { method: 'POST', body: JSON.stringify(body) }),
  generateSMS: (body: Record<string, unknown>) =>
    req<{ body_text: string; char_count: number; warnings: string[] }>('/ai/generate-sms', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  previewTargeting: (body: Record<string, unknown>) =>
    req<{
      total_matched: number;
      eligible_count: number;
      excluded_breakdown: Record<string, number>;
      sample_eligible: Record<string, unknown>[];
    }>('/targeting/preview', { method: 'POST', body: JSON.stringify(body) }),

  // Campaigns
  listCampaigns: (workspaceId: number, channel?: string) =>
    req<Record<string, unknown>[]>(`/campaigns?workspace_id=${workspaceId}${channel ? `&channel=${channel}` : ''}`),
  createCampaign: (body: Record<string, unknown>) =>
    req<Record<string, unknown>>('/campaigns', { method: 'POST', body: JSON.stringify(body) }),
  getCampaignDetail: (campaignId: number) => req<Record<string, unknown>>(`/campaigns/${campaignId}`),
  editRecipient: (campaignId: number, recipientId: number, body: Record<string, unknown>) =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/recipients/${recipientId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  bulkRecipientAction: (campaignId: number, action: string, recipientIds: number[] = []) =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/recipients/bulk`, {
      method: 'POST',
      body: JSON.stringify({ action, recipient_ids: recipientIds }),
    }),
  approveCampaign: (campaignId: number, approvedBy = 'Marketing Lead') =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approved_by: approvedBy }),
    }),
  scheduleCampaign: (campaignId: number, scheduledAt: string) =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/schedule`, {
      method: 'POST',
      body: JSON.stringify({ scheduled_at: scheduledAt }),
    }),
  sendCampaign: (campaignId: number) =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/send`, { method: 'POST' }),
  retryCampaign: (campaignId: number) =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/retry`, { method: 'POST' }),
  cancelCampaign: (campaignId: number) =>
    req<Record<string, unknown>>(`/campaigns/${campaignId}/cancel`, { method: 'POST' }),
  processScheduled: () => req<{ processed_campaigns: number }>('/scheduler/process', { method: 'POST' }),

  // Settings & Tests
  getSettings: (workspaceId: number) => req<Record<string, unknown>>(`/settings?workspace_id=${workspaceId}`),
  updateSettings: (body: Record<string, unknown>) =>
    req<Record<string, unknown>>('/settings', { method: 'PUT', body: JSON.stringify(body) }),
  testEmailConnection: (workspaceId: number) =>
    req<{ connected: boolean; provider: string; details: string }>(`/settings/test-connection?workspace_id=${workspaceId}`, {
      method: 'POST',
    }),
  sendTestEmail: (body: { workspace_id: number; to_email: string; subject: string; body_text: string }) =>
    req<{ success: boolean; delivery_status: string; provider_name: string; provider_message_id: string; error_message: string; is_simulated: boolean }>(
      '/send-test-email',
      { method: 'POST', body: JSON.stringify(body) }
    ),
  sendTestSMS: (body: { workspace_id: number; to_phone: string; body_text: string; dlt_template_id?: string; message_category?: string }) =>
    req<{ success: boolean; delivery_status: string; provider_name: string; error_message: string; is_simulated: boolean }>(
      '/send-test-sms',
      { method: 'POST', body: JSON.stringify(body) }
    ),

  // Analytics & Journeys
  getAnalytics: (workspaceId: number) => req<Record<string, unknown>>(`/analytics/${workspaceId}`),
  createJourneyPreset: (workspaceId: number, presetKey: string) =>
    req<{ id: number; name: string; trigger_type: string }>('/journeys/preset', {
      method: 'POST',
      body: JSON.stringify({ workspace_id: workspaceId, preset_key: presetKey, require_approval: true }),
    }),
  runJourney: (workflowId: number, dryRun = false) =>
    req<{ execution_id: number; status: string; matched_count: number; trigger_summary: string; outputs: Record<string, unknown>[] }>(
      `/journeys/${workflowId}/run?dry_run=${dryRun}`,
      { method: 'POST' }
    ),

  // Gmail Dual Sender OAuth Accounts
  listGmailAccounts: () =>
    req<{
      oauth_configured: boolean;
      redirect_uri: string;
      approved_accounts: string[];
      accounts: {
        account_email: string;
        display_name: string;
        connected: boolean;
        status: string;
        auth_method: string;
        smtp_host: string;
        smtp_port: number;
        smtp_username: string;
        smtp_encryption: string;
        smtp_configured: boolean;
        smtp_connected: boolean;
        oauth_connected: boolean;
        verified_email: string;
        scopes: string[];
        has_token: boolean;
        last_connected_at: string | null;
        last_tested_at: string | null;
        last_sent_at: string | null;
        last_error: string;
      }[];
    }>('/gmail/accounts'),

  saveGmailSmtp: (
    email: string,
    payload: { smtp_username?: string; app_password: string; display_name?: string }
  ) =>
    req<{
      account_email: string;
      smtp_username: string;
      smtp_host: string;
      smtp_port: number;
      smtp_encryption: string;
      smtp_configured: boolean;
      status: string;
    }>(`/gmail/accounts/${encodeURIComponent(email)}/smtp`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  testGmailSmtp: (email: string) =>
    req<{
      connected: boolean;
      verified: boolean;
      account_email: string;
      verified_email?: string;
      status: string;
      details: string;
    }>(`/gmail/accounts/${encodeURIComponent(email)}/smtp/test`, { method: 'POST' }),

  removeGmailSmtp: (email: string) =>
    req<{ account_email: string; smtp_configured: boolean; status: string }>(
      `/gmail/accounts/${encodeURIComponent(email)}/smtp`,
      { method: 'DELETE' }
    ),

  connectGmailAccount: (email: string, workspaceId?: number) =>
    req<{ account_email: string; auth_url: string }>(
      `/gmail/accounts/${encodeURIComponent(email)}/connect${workspaceId ? `?workspace_id=${workspaceId}` : ''}`,
      { method: 'POST' }
    ),

  verifyGmailAccount: (email: string) =>
    req<{ verified: boolean; account_email: string; verified_email?: string; status: string; details?: string }>(
      `/gmail/accounts/${encodeURIComponent(email)}/verify`,
      { method: 'POST' }
    ),

  disconnectGmailAccount: (email: string) =>
    req<{ account_email: string; status: string; connected: boolean }>(
      `/gmail/accounts/${encodeURIComponent(email)}/disconnect`,
      { method: 'POST' }
    ),

  testSendGmailAccount: (
    email: string,
    payload: { workspace_id?: number; to_email: string; subject?: string; body_text?: string }
  ) =>
    req<{ success: boolean; sender_email: string; to_email: string; delivery_status: string; provider_message_id: string }>(
      `/gmail/accounts/${encodeURIComponent(email)}/test-send`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  // Manual Recipient Entry
  addManualRecipients: (payload: {
    workspace_id: number;
    raw_emails: string;
    full_name?: string;
    company_name?: string;
    product_interest?: string;
    email_consent?: string;
    save_contacts?: boolean;
  }) =>
    req<{
      total_parsed: number;
      valid_count: number;
      invalid_count: number;
      duplicate_count: number;
      eligible_count: number;
      excluded_count: number;
      invalid: string[];
      duplicates: string[];
      recipients: {
        email: string;
        contact_id: number | null;
        full_name: string;
        company_name: string;
        product_interest: string;
        consent_status: string;
        eligibility_status: string;
        eligible: boolean;
        is_duplicate_in_input: boolean;
      }[];
    }>('/contacts/manual-entry', { method: 'POST', body: JSON.stringify(payload) }),

  // AI Email Rewrite & Direct Composer
  rewriteEmail: (payload: {
    workspace_id: number;
    subject: string;
    body_text: string;
    tone: string;
    instruction?: string;
  }) =>
    req<{ subject: string; body_text: string; body_html: string; provider_used: string }>(
      '/ai/rewrite-email',
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  sendDirectComposer: (payload: {
    workspace_id: number;
    sender_email: string;
    recipient_contact_ids?: number[];
    to_emails?: string[];
    cc_emails?: string;
    bcc_emails?: string;
    subject: string;
    body_text: string;
    body_html?: string;
    campaign_name?: string;
    campaign_type?: string;
    message_category?: string;
    tone?: string;
    manual_email_consent?: string;
    confirm_send?: boolean;
    save_draft_only?: boolean;
  }) =>
    req<Record<string, any>>('/composer/send-direct', { method: 'POST', body: JSON.stringify(payload) }),

  listEmailActivity: (params: {
    workspace_id?: number;
    sender_email?: string;
    campaign_id?: number;
    status?: string;
    recipient?: string;
    date_from?: string;
    date_to?: string;
    limit?: number;
  }) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== '') q.set(k, String(v));
    });
    return req<{
      total: number;
      status_counts: Record<string, number>;
      items: {
        id: number;
        campaign_id: number;
        campaign_name: string;
        sender_email: string;
        recipient_email: string;
        recipient_name: string;
        customer_id: number | null;
        subject: string;
        timestamp: string;
        gmail_message_id: string;
        status: string;
        status_label: string;
        error_message: string;
        retry_count: number;
        cc_emails: string;
        bcc_emails: string;
        recipient_source_mode: string;
      }[];
    }>(`/activity?${q.toString()}`);
  },
};
