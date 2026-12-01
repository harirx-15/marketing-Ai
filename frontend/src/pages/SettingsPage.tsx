import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  ExternalLink,
  Image as ImageIcon,
  KeyRound,
  Link2,
  Mail,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  Trash2,
  Unlink,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { commApi } from '../services/communicationApi';
import { useApp } from '../context/AppContext';
import { Badge, Card } from '../components/ui/Common';
import { AISettings } from '../types';

export function SettingsPage() {
  const { notify } = useApp();
  const [cfg, setCfg] = useState<AISettings | null>(null);
  const [provider, setProvider] = useState('google_ai_studio');
  const [model, setModel] = useState('gemini-2.5-flash');
  const [models, setModels] = useState<{ id: string; label: string }[]>([]);
  const [baseUrl, setBaseUrl] = useState('');
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [replaceMode, setReplaceMode] = useState(false);
  const [allowPii, setAllowPii] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{
    connected: boolean;
    details?: string;
    message?: string;
    action_hint?: string;
    google_ai_studio_url?: string;
  } | null>(null);

  // Gmail Sender Accounts state (SMTP App Passwords primary, OAuth alternative)
  const [gmailData, setGmailData] = useState<Awaited<ReturnType<typeof commApi.listGmailAccounts>> | null>(null);
  const [gmailLoading, setGmailLoading] = useState(false);
  const [testToEmail, setTestToEmail] = useState<Record<string, string>>({});
  const [appPasswords, setAppPasswords] = useState<Record<string, string>>({});
  const [smtpUsernames, setSmtpUsernames] = useState<Record<string, string>>({});
  const [gmailBusyEmail, setGmailBusyEmail] = useState<string | null>(null);

  // Cloudflare Workers AI (Image Generation) state
  const [cfCfg, setCfCfg] = useState<Awaited<ReturnType<typeof api.getImageAISettings>> | null>(null);
  const [cfAccountId, setCfAccountId] = useState('');
  const [cfTokenInput, setCfTokenInput] = useState('');
  const [cfModel, setCfModel] = useState('@cf/black-forest-labs/flux-1-schnell');
  const [cfReplaceMode, setCfReplaceMode] = useState(false);
  const [cfSaving, setCfSaving] = useState(false);
  const [cfTesting, setCfTesting] = useState(false);
  const [cfTestResult, setCfTestResult] = useState<{
    connected: boolean;
    token_valid?: boolean;
    details?: string;
    message?: string;
    action_hint?: string;
  } | null>(null);

  const loadImageAISettings = async () => {
    const res = await api.getImageAISettings();
    setCfCfg(res);
    setCfAccountId('');
    setCfModel(res.default_image_model || '@cf/black-forest-labs/flux-1-schnell');
  };

  const loadGmailAccounts = async () => {
    setGmailLoading(true);
    try {
      const res = await commApi.listGmailAccounts();
      setGmailData(res);
    } catch (err: any) {
      notify('error', err.message || 'Failed to load Gmail sender accounts');
    } finally {
      setGmailLoading(false);
    }
  };

  const loadSettings = async () => {
    const res = await api.getAISettings();
    setCfg(res);
    setProvider(res.ai_provider === 'gemini' ? 'google_ai_studio' : res.ai_provider);
    setModel(res.ai_model || 'gemini-2.5-flash');
    setBaseUrl(res.ai_base_url || '');
    setAllowPii(res.ai_allow_pii);
  };

  useEffect(() => {
    loadSettings().catch(() => {});
    loadImageAISettings().catch(() => {});
    loadGmailAccounts().catch(() => {});
  }, []);

  useEffect(() => {
    api
      .getAIModels(provider)
      .then((res) => setModels(res.models || []))
      .catch(() => setModels([]));
  }, [provider]);

  const handleTestConnection = async () => {
    setTesting(true);
    try {
      const res = await api.testAIConnection({
        ai_provider: provider,
        ai_api_key: apiKeyInput.trim() || undefined,
        ai_model: model,
        ai_base_url: baseUrl,
      });
      setTestResult(res);
      await loadSettings();
      if (res.connected) {
        notify('success', 'AI API connection verified.');
      } else {
        notify('error', res.message || res.details || 'Connection test failed.');
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Test connection error.');
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        ai_provider: provider,
        ai_model: model,
        ai_base_url: baseUrl,
        ai_allow_pii: allowPii,
      };
      if (apiKeyInput.trim()) {
        payload.ai_api_key = apiKeyInput.trim();
      }
      const updated = await api.updateAISettings(payload);
      setCfg(updated);
      setApiKeyInput('');
      setReplaceMode(false);
      notify('success', 'AI configuration and encrypted key saved on backend.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleClearKey = async () => {
    try {
      const updated = await api.clearAIKey(provider);
      setCfg(updated);
      setTestResult(null);
      setApiKeyInput('');
      notify('info', 'Stored API key cleared from encrypted backend store.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to clear key.');
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Settings &amp; Google AI Studio Configuration</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Manage your Google AI Studio (or alternative) API key directly from the UI. Keys are encrypted on the backend using Fernet, never stored in localStorage or plaintext SQLite, and never exposed to browser JavaScript.
        </p>
      </div>

      <Card className="p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-200">
          <div className="flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-indigo-600" />
            <h2 className="text-sm font-semibold text-slate-900">AI Configuration &amp; Key Lifecycle</h2>
          </div>
          <div className="flex items-center gap-2">
            {cfg && (
              <Badge variant={cfg.last_check_status === 'connected' ? 'emerald' : cfg.last_check_status === 'error' ? 'rose' : 'slate'}>
                {cfg.last_check_status === 'connected'
                  ? 'Connected'
                  : cfg.last_check_status === 'error'
                  ? 'Connection Error'
                  : cfg.api_key_configured
                  ? 'Key Stored (Untested)'
                  : 'Offline Mode'}
              </Badge>
            )}
            <a
              href={cfg?.google_ai_studio_url || 'https://aistudio.google.com/apikey'}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
            >
              Get Google AI Studio Key <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        {/* Status Summary Box */}
        {cfg && (
          <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
            <div className="flex flex-wrap justify-between gap-2">
              <span><strong>Stored Key:</strong> {cfg.api_key_configured ? `${cfg.masked_key} (${cfg.storage_mode})` : 'None configured'}</span>
              <span><strong>Last Check:</strong> {cfg.last_checked_at ? cfg.last_checked_at.slice(0, 19).replace('T', ' ') + ' UTC' : 'Never'}</span>
            </div>
            {cfg.last_error_message && (
              <p className="text-rose-700 font-medium pt-1">Last Error: {cfg.last_error_message}</p>
            )}
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-4 text-sm">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">AI Provider</label>
            <select
              value={provider}
              onChange={(e) => {
                const next = e.target.value;
                setProvider(next);
                if (next === 'ollama') setModel('llama3.2:latest');
                else if (next === 'google_ai_studio') setModel('gemini-2.5-flash');
              }}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
            >
              <option value="google_ai_studio">Google AI Studio (Gemini — Auto-Fallback to Local Ollama)</option>
              <option value="ollama">Ollama Local (llama3.2:latest — 100% Offline, No API Key)</option>
              <option value="none">None (Python Analytical Engine Only)</option>
              <option value="openai">OpenAI</option>
              <option value="anthropic">Anthropic Claude</option>
              <option value="openai_compatible">OpenAI-Compatible Endpoint</option>
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Model Name</label>
              {models.length > 0 ? (
                <select
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  {models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label}
                    </option>
                  ))}
                  {!models.some((m) => m.id === model) && model && (
                    <option value={model}>{model}</option>
                  )}
                </select>
              ) : (
                <input
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  placeholder="e.g., gemini-2.5-flash"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              )}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Custom Base URL (Optional)</label>
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="Only needed for OpenAI-compatible endpoints"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          {provider !== 'ollama' && provider !== 'none' && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="block text-xs font-medium text-slate-700">
                  API Key (Encrypted Backend Secret Store)
                </label>
                {cfg?.api_key_configured && !replaceMode && (
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setReplaceMode(true)}
                      className="text-xs font-medium text-indigo-600 hover:underline"
                    >
                      Replace API Key
                    </button>
                    <button
                      type="button"
                      onClick={handleClearKey}
                      className="inline-flex items-center gap-1 text-xs font-medium text-rose-600 hover:underline"
                    >
                      <Trash2 className="w-3 h-3" /> Clear Key
                    </button>
                  </div>
                )}
              </div>

              {(!cfg?.api_key_configured || replaceMode) && (
                <input
                  type="password"
                  autoComplete="off"
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder="Paste new Google AI Studio API key (e.g. AIza... or AQ...)"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              )}
            </div>
          )}

          {testResult && (
            <div
              className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${
                testResult.connected
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                  : 'bg-rose-50 border-rose-200 text-rose-900'
              }`}
            >
              {testResult.connected ? (
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-4 h-4 shrink-0 mt-0.5" />
              )}
              <div>
                <p className="font-semibold">{testResult.details || testResult.message}</p>
                {testResult.action_hint && <p className="mt-0.5">{testResult.action_hint}</p>}
              </div>
            </div>
          )}

          <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 flex items-start gap-2.5 text-xs text-slate-700">
            <ShieldCheck className="w-4 h-4 text-emerald-600 mt-0.5 shrink-0" />
            <div className="space-y-1.5">
              <p>
                <strong>Data Privacy Safeguard:</strong> Only minimal module summaries are sent to Google AI Studio. Full uploaded files and unnecessary PII (emails/phones) are excluded automatically.
              </p>
              <label className="flex items-center gap-2 font-medium">
                <input
                  type="checkbox"
                  checked={allowPii}
                  onChange={(e) => setAllowPii(e.target.checked)}
                />
                Allow non-redacted summary fields in external AI prompts (not recommended)
              </label>
            </div>
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={handleTestConnection}
              disabled={testing || provider === 'none'}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 text-sm font-medium disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${testing ? 'animate-spin' : ''}`} />
              {testing ? 'Testing...' : 'Test API Connection'}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {saving ? 'Saving...' : 'Save API Configuration'}
            </button>
          </div>
        </form>
      </Card>

      {/* Cloudflare Workers AI -> Image Generation */}
      <Card className="p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-200">
          <div className="flex items-center gap-2">
            <ImageIcon className="w-4 h-4 text-indigo-600" />
            <h2 className="text-sm font-semibold text-slate-900">
              AI Image Studio — Cloudflare Workers AI (FLUX.1 / SDXL)
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {cfCfg && (
              <Badge
                variant={
                  cfCfg.token_configured && cfCfg.account_id_configured
                    ? 'emerald'
                    : cfCfg.token_configured
                    ? 'amber'
                    : 'slate'
                }
              >
                {cfCfg.token_configured && cfCfg.account_id_configured
                  ? 'Ready for Image Generation'
                  : cfCfg.token_configured
                  ? 'Token Saved (Account ID Required)'
                  : 'Not Configured'}
              </Badge>
            )}
            <a
              href={cfCfg?.cloudflare_dashboard_url || 'https://dash.cloudflare.com/'}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
            >
              Open Cloudflare Dashboard <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        {cfCfg && (
          <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
            <div className="flex flex-wrap justify-between gap-2">
              <span>
                <strong>Stored Cloudflare Token:</strong>{' '}
                {cfCfg.token_configured ? `${cfCfg.masked_token} (${cfCfg.token_source})` : 'None configured'}
              </span>
              <span>
                <strong>Account ID:</strong>{' '}
                {cfCfg.account_id_configured ? cfCfg.masked_account_id : 'Missing (Required for Workers AI)'}
              </span>
            </div>
          </div>
        )}

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            setCfSaving(true);
            try {
              const payload: Record<string, string> = {
                default_image_model: cfModel,
              };
              if (cfAccountId.trim()) {
                payload.cloudflare_account_id = cfAccountId.trim();
              }
              if (cfTokenInput.trim()) {
                payload.cloudflare_api_token = cfTokenInput.trim();
              }
              const updated = await api.updateImageAISettings(payload);
              setCfCfg(updated);
              setCfAccountId('');
              setCfTokenInput('');
              setCfReplaceMode(false);
              notify('success', 'Cloudflare Workers AI image configuration saved securely.');
            } catch (err: any) {
              notify('error', err.message || 'Failed to save Cloudflare settings.');
            } finally {
              setCfSaving(false);
            }
          }}
          className="space-y-4 text-sm"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Cloudflare Account ID {cfCfg?.account_id_configured ? '(Saved — enter to replace)' : '(32-char ID)'}
              </label>
              <input
                type="password"
                autoComplete="off"
                value={cfAccountId}
                onChange={(e) => setCfAccountId(e.target.value)}
                placeholder={cfCfg?.account_id_configured ? 'Saved securely on backend (enter to replace)' : 'e.g. a1b2c3d4e5f67890...'}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg font-mono text-xs"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                Found in Cloudflare Dashboard URL (<code>dash.cloudflare.com/&lt;Account-ID&gt;</code>) or Overview right sidebar.
              </p>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Default Cloudflare Image Model
              </label>
              <select
                value={cfModel}
                onChange={(e) => setCfModel(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white text-xs"
              >
                {(cfCfg?.models || [
                  { id: '@cf/black-forest-labs/flux-1-schnell', label: 'Cloudflare FLUX.1 Schnell (Recommended)' },
                  { id: '@cf/bytedance/stable-diffusion-xl-lightning', label: 'Cloudflare SDXL Lightning' },
                  { id: '@cf/stabilityai/stable-diffusion-xl-base-1.0', label: 'Cloudflare SDXL 1.0' },
                ]).map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="block text-xs font-medium text-slate-700">
                Cloudflare API Token (Encrypted Backend Secret Store)
              </label>
              {cfCfg?.token_configured && !cfReplaceMode && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setCfReplaceMode(true)}
                    className="text-xs font-medium text-indigo-600 hover:underline"
                  >
                    Replace Token
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      const updated = await api.clearImageAIKey();
                      setCfCfg(updated);
                      setCfTestResult(null);
                      notify('info', 'Cloudflare API token cleared.');
                    }}
                    className="inline-flex items-center gap-1 text-xs font-medium text-rose-600 hover:underline"
                  >
                    <Trash2 className="w-3 h-3" /> Clear Token
                  </button>
                </div>
              )}
            </div>

            {(!cfCfg?.token_configured || cfReplaceMode) && (
              <input
                type="password"
                autoComplete="off"
                value={cfTokenInput}
                onChange={(e) => setCfTokenInput(e.target.value)}
                placeholder="Paste Cloudflare Workers AI API token (cfut_...)"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg font-mono text-xs"
              />
            )}
          </div>

          {cfTestResult && (
            <div
              className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${
                cfTestResult.connected
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                  : 'bg-amber-50 border-amber-200 text-amber-900'
              }`}
            >
              {cfTestResult.connected ? (
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-600" />
              ) : (
                <XCircle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
              )}
              <div>
                <p className="font-semibold">{cfTestResult.details || cfTestResult.message}</p>
                {cfTestResult.action_hint && <p className="mt-0.5">{cfTestResult.action_hint}</p>}
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              disabled={cfTesting}
              onClick={async () => {
                setCfTesting(true);
                try {
                  const res = await api.testImageAIConnection({
                    cloudflare_api_token: cfTokenInput.trim() || undefined,
                    cloudflare_account_id: cfAccountId.trim() || undefined,
                  });
                  setCfTestResult(res);
                  if (res.connected) {
                    notify('success', 'Cloudflare Workers AI verified.');
                  } else {
                    notify('error', res.message || 'Cloudflare verification incomplete.');
                  }
                } catch (err: any) {
                  notify('error', err.message || 'Failed to test Cloudflare token.');
                } finally {
                  setCfTesting(false);
                }
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 text-sm font-medium disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${cfTesting ? 'animate-spin' : ''}`} />
              {cfTesting ? 'Testing...' : 'Test Cloudflare Token'}
            </button>
            <button
              type="submit"
              disabled={cfSaving}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {cfSaving ? 'Saving...' : 'Save Cloudflare Configuration'}
            </button>
          </div>
        </form>
      </Card>

      {/* Email Configuration -> SMTP Sender Accounts (Gmail App Passwords + OAuth Alternative) */}
      <Card className="p-6 space-y-5">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-slate-900">
            Email Configuration → SMTP Sender Accounts (Gmail App Passwords)
          </h2>
          <p className="text-xs text-slate-500">
            Configure each approved Gmail sender account with its 16-character Google App Password over <code>smtp.gmail.com:587 (STARTTLS)</code>. Credentials are encrypted on the backend and never exposed to the browser.
          </p>
        </div>
        <div className="space-y-4 text-sm">
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700 flex flex-wrap items-center justify-between gap-2">
            <span>
              <strong>SMTP Server:</strong> <code>smtp.gmail.com</code> &nbsp;|&nbsp; <strong>Port:</strong> <code>587</code> &nbsp;|&nbsp; <strong>Encryption:</strong> <code>STARTTLS</code>
            </span>
            <button
              type="button"
              onClick={loadGmailAccounts}
              disabled={gmailLoading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${gmailLoading ? 'animate-spin' : ''}`} />
              Refresh Status
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(gmailData?.accounts || []).map((acc) => {
              const busy = gmailBusyEmail === acc.account_email;
              const pwVal = appPasswords[acc.account_email] || '';
              const userVal = smtpUsernames[acc.account_email] ?? (acc.smtp_username || acc.account_email);
              return (
                <div
                  key={acc.account_email}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="w-9 h-9 rounded-lg bg-indigo-100 text-indigo-700 flex items-center justify-center">
                        <Mail className="w-4 h-4" />
                      </div>
                      <div>
                        <p className="font-semibold text-slate-900">{acc.account_email}</p>
                        <p className="text-xs text-slate-500">
                          {acc.smtp_connected
                            ? `SMTP Verified: ${acc.smtp_username}`
                            : acc.oauth_connected
                            ? `OAuth Verified (Alternative): ${acc.verified_email}`
                            : acc.smtp_configured
                            ? 'App Password saved — run Test SMTP Connection'
                            : 'Not configured'}
                        </p>
                      </div>
                    </div>
                    <Badge
                      variant={
                        acc.connected
                          ? 'emerald'
                          : acc.status === 'error'
                          ? 'rose'
                          : acc.smtp_configured
                          ? 'indigo'
                          : 'amber'
                      }
                    >
                      {acc.connected
                        ? acc.auth_method === 'smtp'
                          ? 'SMTP Connected'
                          : 'OAuth Connected'
                        : acc.status === 'error'
                        ? 'Auth Error'
                        : acc.smtp_configured
                        ? 'Pending Test'
                        : 'Not Connected'}
                    </Badge>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs text-slate-600 bg-white p-2.5 rounded-lg border border-slate-200">
                    <div>
                      <span className="text-slate-400 block">Last Connection / Test</span>
                      <span className="font-medium text-slate-800">
                        {acc.last_tested_at
                          ? new Date(acc.last_tested_at).toLocaleString()
                          : acc.last_connected_at
                          ? new Date(acc.last_connected_at).toLocaleString()
                          : 'Never'}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Last Sending Activity</span>
                      <span className="font-medium text-slate-800">
                        {acc.last_sent_at ? new Date(acc.last_sent_at).toLocaleString() : 'No sends yet'}
                      </span>
                    </div>
                  </div>

                  {acc.last_error && (
                    <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-md px-2.5 py-1.5">
                      {acc.last_error}
                    </p>
                  )}

                  {/* SMTP Credentials Form */}
                  <div className="space-y-2 pt-1">
                    <div className="p-3 rounded-lg bg-indigo-50/80 border border-indigo-200 text-xs text-indigo-950 space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold flex items-center gap-1 text-indigo-900">
                          <KeyRound className="w-3.5 h-3.5 text-indigo-600" />
                          How to get your 16-character App Password (60 seconds):
                        </span>
                        <a
                          href="https://myaccount.google.com/apppasswords"
                          target="_blank"
                          rel="noreferrer"
                          className="font-medium text-indigo-700 hover:text-indigo-900 underline inline-flex items-center gap-1 text-[11px]"
                        >
                          Open Google Security <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                      <ol className="list-decimal list-inside space-y-0.5 text-[11px] text-slate-700">
                        <li>Make sure <strong>2-Step Verification</strong> is ON at <a href="https://myaccount.google.com/signinoptions/two-step-verification" target="_blank" rel="noreferrer" className="text-indigo-600 underline">Google 2-Step</a>.</li>
                        <li>Open <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer" className="text-indigo-600 underline">Google App Passwords</a>.</li>
                        <li>Enter App name <strong>MarketingFlow AI</strong> and click <strong>Create</strong>.</li>
                        <li>Copy the 16-letter code (e.g. <code>abcd efgh ijkl mnop</code>), paste below, and click <strong>Save App Password</strong>.</li>
                      </ol>
                    </div>

                    <div>
                      <label className="block text-[11px] font-medium text-slate-600 mb-0.5">
                        SMTP Username (must match sender Gmail)
                      </label>
                      <input
                        type="email"
                        value={userVal}
                        onChange={(e) =>
                          setSmtpUsernames((prev) => ({ ...prev, [acc.account_email]: e.target.value }))
                        }
                        placeholder={acc.account_email}
                        className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                      />
                    </div>
                    <div>
                      <div className="flex items-center justify-between mb-0.5">
                        <label className="block text-[11px] font-medium text-slate-600">
                          16-Character Google App Password {acc.smtp_configured ? '(Saved — enter new to replace)' : ''}
                        </label>
                        <a
                          href="https://myaccount.google.com/apppasswords"
                          target="_blank"
                          rel="noreferrer"
                          className="text-[11px] font-medium text-indigo-600 hover:underline inline-flex items-center gap-1"
                        >
                          Generate Code <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                      <input
                        type="password"
                        autoComplete="new-password"
                        value={pwVal}
                        onChange={(e) =>
                          setAppPasswords((prev) => ({ ...prev, [acc.account_email]: e.target.value }))
                        }
                        placeholder="xxxx xxxx xxxx xxxx"
                        className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white font-mono"
                      />
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={busy || !pwVal.trim()}
                        onClick={async () => {
                          setGmailBusyEmail(acc.account_email);
                          try {
                            await commApi.saveGmailSmtp(acc.account_email, {
                              smtp_username: userVal.trim() || acc.account_email,
                              app_password: pwVal.trim(),
                            });
                            setAppPasswords((prev) => ({ ...prev, [acc.account_email]: '' }));
                            notify('success', `Saved encrypted App Password for ${acc.account_email}. Now click Test SMTP Connection.`);
                            await loadGmailAccounts();
                          } catch (err: any) {
                            notify('error', err.message || 'Failed to save SMTP credentials');
                          } finally {
                            setGmailBusyEmail(null);
                          }
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium disabled:opacity-50"
                      >
                        <KeyRound className="w-3.5 h-3.5" />
                        Save App Password
                      </button>

                      <button
                        type="button"
                        disabled={busy || !acc.smtp_configured}
                        onClick={async () => {
                          setGmailBusyEmail(acc.account_email);
                          try {
                            const res = await commApi.testGmailSmtp(acc.account_email);
                            if (res.connected) {
                              notify('success', res.details);
                            } else {
                              notify('error', res.details);
                            }
                            await loadGmailAccounts();
                          } catch (err: any) {
                            notify('error', err.message || 'SMTP connection test failed');
                            await loadGmailAccounts();
                          } finally {
                            setGmailBusyEmail(null);
                          }
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 disabled:opacity-50"
                      >
                        <ShieldCheck className="w-3.5 h-3.5" />
                        Test SMTP Connection
                      </button>

                      {acc.smtp_configured && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={async () => {
                            setGmailBusyEmail(acc.account_email);
                            try {
                              await commApi.removeGmailSmtp(acc.account_email);
                              notify('success', `Removed SMTP App Password for ${acc.account_email}`);
                              await loadGmailAccounts();
                            } catch (err: any) {
                              notify('error', err.message || 'Failed to remove credentials');
                            } finally {
                              setGmailBusyEmail(null);
                            }
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-300 bg-white hover:bg-rose-50 text-xs font-medium text-rose-700 disabled:opacity-50"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Remove
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Test Email */}
                  <div className="pt-2 border-t border-slate-200 flex gap-2">
                    <input
                      type="email"
                      value={testToEmail[acc.account_email] || ''}
                      onChange={(e) =>
                        setTestToEmail((prev) => ({ ...prev, [acc.account_email]: e.target.value }))
                      }
                      placeholder="Test recipient email..."
                      className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                    />
                    <button
                      type="button"
                      disabled={busy || !acc.connected || !(testToEmail[acc.account_email] || '').trim()}
                      onClick={async () => {
                        setGmailBusyEmail(acc.account_email);
                        try {
                          const res = await commApi.testSendGmailAccount(acc.account_email, {
                            to_email: (testToEmail[acc.account_email] || '').trim(),
                          });
                          notify('success', `Test email accepted (${res.delivery_status}, ID: ${res.provider_message_id})`);
                          await loadGmailAccounts();
                        } catch (err: any) {
                          notify('error', err.message || 'Test send failed');
                        } finally {
                          setGmailBusyEmail(null);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium disabled:opacity-50"
                    >
                      <Send className="w-3.5 h-3.5" />
                      Send Test Email
                    </button>
                  </div>

                  {/* Alternative OAuth option if App Passwords are unsupported */}
                  <details className="pt-2 border-t border-slate-200 text-[11px] text-slate-600">
                    <summary className="cursor-pointer font-medium text-slate-700 hover:text-indigo-700">
                      Alternative: Google OAuth 2.0 (if App Passwords are not supported on this account)
                    </summary>
                    <div className="mt-2 space-y-2">
                      <p>
                        App Passwords require Google 2-Step Verification and may be disabled by some Google Workspace admins. If unavailable, you can authorize this account via OAuth 2.0 instead.
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={async () => {
                            setGmailBusyEmail(acc.account_email);
                            try {
                              const res = await commApi.connectGmailAccount(acc.account_email);
                              window.open(res.auth_url, '_blank', 'noopener,noreferrer');
                              notify('info', `Opened Google OAuth consent screen for ${acc.account_email}`);
                            } catch (err: any) {
                              notify('error', err.message || 'OAuth client credentials not configured in backend .env');
                            } finally {
                              setGmailBusyEmail(null);
                            }
                          }}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-indigo-300 bg-white text-indigo-700 font-medium"
                        >
                          <Link2 className="w-3 h-3" />
                          {acc.oauth_connected ? 'Reconnect OAuth' : 'Connect via OAuth'}
                        </button>
                        {acc.has_token && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={async () => {
                              setGmailBusyEmail(acc.account_email);
                              try {
                                await commApi.disconnectGmailAccount(acc.account_email);
                                notify('success', `Disconnected OAuth for ${acc.account_email}`);
                                await loadGmailAccounts();
                              } catch (err: any) {
                                notify('error', err.message || 'Failed to disconnect OAuth');
                              } finally {
                                setGmailBusyEmail(null);
                              }
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-rose-300 bg-white text-rose-700 font-medium"
                          >
                            <Unlink className="w-3 h-3" /> Disconnect OAuth
                          </button>
                        )}
                      </div>
                    </div>
                  </details>
                </div>
              );
            })}
          </div>
        </div>
      </Card>
    </div>
  );
}
