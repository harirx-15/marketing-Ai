import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  CheckCircle2,
  Download,
  ExternalLink,
  Filter,
  LayoutDashboard,
  Mail,
  MessageCircle,
  MessageSquare,
  RefreshCw,
  Settings,
  ShieldAlert,
  Trash2,
  Users,
  Workflow,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { commApi } from '../../services/communicationApi';
import { Badge, Card, MetricCard } from '../../components/ui/Common';
import { ModuleAIAssistant } from '../../components/ai/ModuleAIAssistant';
import { ContactsTab } from './ContactsTab';
import { CampaignsTab } from './CampaignsTab';

type SubmoduleKey =
  | 'overview'
  | 'contacts'
  | 'email_campaigns'
  | 'activity'
  | 'ai_generator'
  | 'sms_campaigns'
  | 'whatsapp'
  | 'segments'
  | 'workflows'
  | 'analytics'
  | 'consent'
  | 'settings';

const SUBMODULES: { key: SubmoduleKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: 'overview', label: 'Overview', icon: LayoutDashboard },
  { key: 'contacts', label: 'Customer Contacts', icon: Users },
  { key: 'email_campaigns', label: 'Email Campaigns', icon: Mail },
  { key: 'activity', label: 'Email Activity', icon: Activity },
  { key: 'ai_generator', label: 'AI Email Generator', icon: Bot },
  { key: 'sms_campaigns', label: 'SMS Campaigns', icon: MessageSquare },
  { key: 'whatsapp', label: 'WhatsApp Integration', icon: MessageCircle },
  { key: 'segments', label: 'Customer Segments', icon: Filter },
  { key: 'workflows', label: 'Automation Workflows', icon: Workflow },
  { key: 'analytics', label: 'Campaign Analytics', icon: BarChart3 },
  { key: 'consent', label: 'Consent & Suppression', icon: ShieldAlert },
  { key: 'settings', label: 'Communication Settings', icon: Settings },
];

export function CommunicationHubPage() {
  const { activeWorkspace, notify } = useApp();
  const [tab, setTab] = useState<SubmoduleKey>('overview');
  const [overview, setOverview] = useState<Record<string, unknown> | null>(null);
  const [analytics, setAnalytics] = useState<Record<string, unknown> | null>(null);
  const [suppression, setSuppression] = useState<Record<string, unknown>[]>([]);
  const [auditLogs, setAuditLogs] = useState<Record<string, unknown>[]>([]);
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [presets, setPresets] = useState<{ key: string; name: string; description: string; trigger_type: string; campaign_type: string }[]>([]);

  // Targeting view state
  const [segLocation, setSegLocation] = useState('');
  const [segStatus, setSegStatus] = useState('');
  const [segInterest, setSegInterest] = useState('');
  const [segScore, setSegScore] = useState('');
  const [segResult, setSegResult] = useState<Record<string, unknown> | null>(null);

  // Suppression form
  const [supVal, setSupVal] = useState('');
  const [supChannel, setSupChannel] = useState('email');
  const [supReason, setSupReason] = useState('do_not_contact');

  // Provider settings form
  const [emailProv, setEmailProv] = useState('simulation');
  const [senderName, setSenderName] = useState('MarketingFlow Team');
  const [senderEmail, setSenderEmail] = useState('');
  const [rateLimit, setRateLimit] = useState(30);
  const [freqDays, setFreqDays] = useState(7);
  const [freqMax, setFreqMax] = useState(3);
  const [smsProv, setSmsProv] = useState('simulation');
  const [dltEntityId, setDltEntityId] = useState('');
  const [dltHeaderId, setDltHeaderId] = useState('');
  const [testConnOut, setTestConnOut] = useState<{ connected: boolean; details: string } | null>(null);
  const [testEmailAddr, setTestEmailAddr] = useState('');

  // Composer bridge + Email Activity state + Gmail summary
  const [composerContactIds, setComposerContactIds] = useState<number[]>([]);
  const [gmailAccounts, setGmailAccounts] = useState<
    Awaited<ReturnType<typeof commApi.listGmailAccounts>>['accounts']
  >([]);
  const [activityData, setActivityData] = useState<Awaited<ReturnType<typeof commApi.listEmailActivity>> | null>(null);
  const [actSender, setActSender] = useState('');
  const [actStatus, setActStatus] = useState('');
  const [actRecipient, setActRecipient] = useState('');
  const [actCampaignId, setActCampaignId] = useState('');
  const [actDateFrom, setActDateFrom] = useState('');
  const [actDateTo, setActDateTo] = useState('');

  const loadActivity = useCallback(async () => {
    if (!activeWorkspace) return;
    const res = await commApi.listEmailActivity({
      workspace_id: activeWorkspace.id,
      sender_email: actSender || undefined,
      status: actStatus || undefined,
      recipient: actRecipient || undefined,
      campaign_id: actCampaignId ? Number(actCampaignId) : undefined,
      date_from: actDateFrom || undefined,
      date_to: actDateTo || undefined,
    });
    setActivityData(res);
  }, [activeWorkspace, actSender, actStatus, actRecipient, actCampaignId, actDateFrom, actDateTo]);

  const loadWorkspaceComm = useCallback(async () => {
    if (!activeWorkspace) return;
    const [ov, an, sup, aud, st, m, gmail] = await Promise.all([
      commApi.getOverview(activeWorkspace.id),
      commApi.getAnalytics(activeWorkspace.id),
      commApi.listSuppression(activeWorkspace.id),
      commApi.listAuditLogs(activeWorkspace.id),
      commApi.getSettings(activeWorkspace.id),
      commApi.getMeta(),
      commApi.listGmailAccounts().catch(() => null),
    ]);
    if (gmail?.accounts) setGmailAccounts(gmail.accounts);
    setOverview(ov);
    setAnalytics(an);
    setSuppression(sup);
    setAuditLogs(aud);
    setSettings(st);
    setPresets(m.journey_presets);

    const em = (st.email as Record<string, unknown>) || {};
    const sm = (st.sms as Record<string, unknown>) || {};
    setEmailProv(String(em.provider_name || 'simulation'));
    setSenderName(String(em.sender_name || 'MarketingFlow Team'));
    setSenderEmail(String(em.sender_email || ''));
    setRateLimit(Number(em.rate_limit_per_minute || 30));
    setFreqDays(Number(em.frequency_cap_days || 7));
    setFreqMax(Number(em.frequency_cap_max || 3));
    setSmsProv(String(sm.provider_name || 'simulation'));
    setDltEntityId(String(sm.dlt_entity_id || ''));
    setDltHeaderId(String(sm.dlt_header_id || ''));
  }, [activeWorkspace]);

  useEffect(() => {
    loadWorkspaceComm().catch(() => {});
  }, [loadWorkspaceComm]);

  useEffect(() => {
    if (tab === 'activity') {
      loadActivity().catch(() => {});
    }
  }, [tab, loadActivity]);

  if (!activeWorkspace) return null;

  const provSummary = (overview?.providers as Record<string, Record<string, unknown>>) || {};
  const totals = (analytics?.totals as Record<string, number>) || {};
  const rates = (analytics?.rates as Record<string, number | null>) || {};
  const campRows = (analytics?.campaigns as Record<string, unknown>[]) || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Personalized Customer Communication</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Consent-checked, AI-personalized Email, SMS, and WhatsApp Business automation for <span className="font-medium">{activeWorkspace.name}</span>.
          </p>
        </div>
        <button
          onClick={async () => {
            const res = await commApi.processScheduled();
            loadWorkspaceComm();
            notify('info', `Processed ${res.processed_campaigns} due scheduled campaign(s).`);
          }}
          className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          Process Scheduled Queue
        </button>
      </div>

      {/* 11 Submodule Navigation Bar */}
      <div className="flex flex-wrap gap-1.5 bg-white p-2 rounded-xl border border-slate-200 shadow-sm">
        {SUBMODULES.map((s) => {
          const Icon = s.icon;
          const active = tab === s.key;
          return (
            <button
              key={s.key}
              onClick={() => setTab(s.key)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                active ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {s.label}
            </button>
          );
        })}
      </div>

      {/* 1. OVERVIEW */}
      {tab === 'overview' && overview && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard label="Imported Contacts" value={String(overview.total_contacts)} subtext={`${overview.valid_emails} valid emails · ${overview.valid_phones} phones`} accent="indigo" />
            <MetricCard label="Email Opted-In" value={String(overview.email_opted_in)} subtext={`${overview.suppressed_count} suppressed/unsubscribed`} accent="emerald" />
            <MetricCard label="Real Messages Sent" value={String(overview.real_messages_sent)} subtext={`${overview.campaigns_count} total campaigns`} accent="amber" />
            <MetricCard label="Simulated Draft Runs" value={String(overview.simulated_messages)} subtext="Preview/simulation only (not real delivery)" accent="slate" />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {(['email', 'sms', 'whatsapp'] as const).map((ch) => {
              const p = provSummary[ch] || {};
              return (
                <Card key={ch} className="p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold uppercase text-slate-800">{ch} Provider</h3>
                    <Badge variant={p.configured ? (p.is_simulated ? 'amber' : 'emerald') : 'rose'}>
                      {String(p.provider || 'unconfigured')}
                    </Badge>
                  </div>
                  <p className="text-xs text-slate-600">{String(p.details || '')}</p>
                </Card>
              );
            })}
          </div>

          <ModuleAIAssistant
            module="communication"
            title="AI Customer Communication Strategist"
            subtitle="Recommends target segment, channel, message type, tone, subject line, WhatsApp message, and CTA using imported customer consent data."
            suggestedPrompts={[
              'Which customers should I contact first and via which channel?',
              'Recommend a follow-up campaign strategy for interested leads.',
              'Which customers should be excluded due to consent or suppression?',
              'Generate a personalized WhatsApp and Email recommendation for this workspace.',
            ]}
            renderAction={(res) => {
              const sr = res.strategy_recommendation;
              if (!sr) return null;
              return (
                <div className="p-3.5 rounded-lg bg-indigo-50/70 border border-indigo-200 space-y-2 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-indigo-950">
                      Recommended Strategy: {sr.recommended_channel.toUpperCase()} ({sr.recommended_message_type.replace(/_/g, ' ')})
                    </span>
                    <Badge variant="emerald">Est. Eligible: {sr.estimated_eligible_count}</Badge>
                  </div>
                  <p><strong>Target Segment:</strong> {sr.recommended_segment}</p>
                  <p><strong>Tone:</strong> {sr.recommended_tone} · <strong>CTA:</strong> {sr.recommended_cta}</p>
                  <p><strong>Suggested Email Subject:</strong> {sr.suggested_subject}</p>
                  <div className="p-2.5 rounded bg-white border border-indigo-100">
                    <p className="font-semibold text-slate-700 mb-0.5">Suggested WhatsApp Message:</p>
                    <p className="text-slate-800">{sr.suggested_whatsapp_message}</p>
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      onClick={() => setTab('email_campaigns')}
                      className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white font-medium"
                    >
                      Open Email Campaigns
                    </button>
                    <button
                      onClick={() => setTab('whatsapp')}
                      className="px-3 py-1.5 rounded-lg border border-indigo-300 bg-white text-indigo-700 font-medium"
                    >
                      Open WhatsApp Integration
                    </button>
                  </div>
                </div>
              );
            }}
          />
        </div>
      )}

      {/* 2. CUSTOMER CONTACTS */}
      {tab === 'contacts' && (
        <ContactsTab
          onImported={loadWorkspaceComm}
          onComposeWithSelected={(ids) => {
            setComposerContactIds(ids);
            setTab('email_campaigns');
          }}
        />
      )}

      {/* 3. EMAIL CAMPAIGNS & COMPOSER */}
      {tab === 'email_campaigns' && (
        <CampaignsTab defaultChannel="email" preselectedContactIds={composerContactIds} />
      )}

      {/* 3b. EMAIL ACTIVITY LOG */}
      {tab === 'activity' && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Email Activity &amp; Gmail API Audit Log</h2>
              <p className="text-xs text-slate-500">
                Tracks every campaign send via its authorized Gmail sender account, exact Gmail Message ID, and truthful delivery state.
              </p>
            </div>
            <button
              type="button"
              onClick={() => loadActivity().catch(() => {})}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium hover:bg-slate-50"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Refresh Activity
            </button>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-6 gap-2 text-xs">
            <select
              value={actSender}
              onChange={(e) => setActSender(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Sender Accounts</option>
              <option value="harirk15112003@gmail.com">harirk15112003@gmail.com</option>
            </select>
            <select
              value={actStatus}
              onChange={(e) => setActStatus(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Statuses</option>
              <option value="accepted_by_smtp">Accepted by SMTP</option>
              <option value="accepted_by_gmail">Accepted by Gmail</option>
              <option value="draft">Draft</option>
              <option value="queued">Queued</option>
              <option value="sending">Sending</option>
              <option value="failed">Failed</option>
              <option value="excluded">Excluded</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <input
              value={actRecipient}
              onChange={(e) => setActRecipient(e.target.value)}
              placeholder="Recipient email..."
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
            <input
              type="number"
              value={actCampaignId}
              onChange={(e) => setActCampaignId(e.target.value)}
              placeholder="Campaign ID"
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
            <input
              type="date"
              value={actDateFrom}
              onChange={(e) => setActDateFrom(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
            <input
              type="date"
              value={actDateTo}
              onChange={(e) => setActDateTo(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="overflow-x-auto max-h-[28rem] border border-slate-200 rounded-lg">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                <tr>
                  <th className="py-2 px-3">Campaign</th>
                  <th className="py-2 px-3">Sender Gmail</th>
                  <th className="py-2 px-3">Recipient &amp; Customer ID</th>
                  <th className="py-2 px-3">Subject</th>
                  <th className="py-2 px-3">Timestamp</th>
                  <th className="py-2 px-3">Gmail Message ID</th>
                  <th className="py-2 px-3">Status &amp; Error Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(activityData?.items || []).length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-slate-500">
                      No email activity records match the active filters.
                    </td>
                  </tr>
                ) : (
                  (activityData?.items || []).map((row) => (
                    <tr key={row.id} className="hover:bg-slate-50">
                      <td className="py-2 px-3">
                        <p className="font-semibold text-slate-800">#{row.campaign_id}</p>
                        <p className="text-[11px] text-slate-500 max-w-[140px] truncate">{row.campaign_name}</p>
                      </td>
                      <td className="py-2 px-3 font-medium text-indigo-700">{row.sender_email || 'default'}</td>
                      <td className="py-2 px-3">
                        <p className="text-slate-900">{row.recipient_email}</p>
                        <p className="text-[11px] text-slate-400">
                          {row.customer_id ? `Customer #${row.customer_id}` : 'Ad-hoc / Excluded'}
                        </p>
                      </td>
                      <td className="py-2 px-3 max-w-xs truncate text-slate-700">{row.subject || '—'}</td>
                      <td className="py-2 px-3 text-slate-500 whitespace-nowrap">
                        {row.timestamp ? new Date(row.timestamp).toLocaleString() : '—'}
                      </td>
                      <td className="py-2 px-3 font-mono text-[11px] text-slate-600">
                        {row.gmail_message_id || '—'}
                      </td>
                      <td className="py-2 px-3">
                        <Badge
                          variant={
                            row.status === 'accepted_by_smtp' ||
                            row.status === 'accepted_by_gmail' ||
                            row.status === 'delivered'
                              ? 'emerald'
                              : row.status === 'failed' || row.status === 'excluded'
                              ? 'rose'
                              : 'amber'
                          }
                        >
                          {row.status_label}
                        </Badge>
                        {row.error_message && (
                          <p className="text-[11px] text-rose-600 mt-0.5 max-w-xs">{row.error_message}</p>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* 4. AI EMAIL GENERATOR */}
      {tab === 'ai_generator' && <CampaignsTab standaloneGeneratorOnly />}

      {/* 5. SMS CAMPAIGNS */}
      {tab === 'sms_campaigns' && (
        <div className="space-y-4">
          <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
            <strong>India TRAI &amp; DLT Compliance Notice:</strong> Bulk promotional SMS in India requires registered DLT Entity ID, Sender Header ID, approved DLT Template ID, and explicit SMS consent. Standard API keys alone are not sufficient for compliant Indian promotional SMS.
          </div>
          <CampaignsTab defaultChannel="sms" />
        </div>
      )}

      {/* 6. WHATSAPP INTEGRATION */}
      {tab === 'whatsapp' && (
        <div className="space-y-4">
          <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Official WhatsApp Business Platform (Cloud API)</h2>
              <p className="text-xs text-slate-600 mt-0.5">
                {String((settings?.whatsapp as Record<string, unknown>)?.details || 'Check configuration in Settings.')}
              </p>
            </div>
            <Badge variant={(settings?.whatsapp as Record<string, unknown>)?.configured ? 'emerald' : 'amber'}>
              {String((settings?.whatsapp as Record<string, unknown>)?.status || 'configuration_required')}
            </Badge>
          </Card>
          <CampaignsTab defaultChannel="whatsapp" />
        </div>
      )}

      {/* 7. CUSTOMER SEGMENTS / TARGETING */}
      {tab === 'segments' && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Audience Targeting &amp; Eligibility Builder</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
            <input placeholder="Location (e.g. Chennai)" value={segLocation} onChange={(e) => setSegLocation(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <input placeholder="Lead Status (e.g. Interested)" value={segStatus} onChange={(e) => setSegStatus(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <input placeholder="Product Interest" value={segInterest} onChange={(e) => setSegInterest(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <input type="number" placeholder="Min Lead Score" value={segScore} onChange={(e) => setSegScore(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <button
              onClick={async () => {
                const res = await commApi.previewTargeting({
                  workspace_id: activeWorkspace.id,
                  channel: 'email',
                  message_category: 'promotional',
                  targeting: {
                    location: segLocation || undefined,
                    lead_status: segStatus || undefined,
                    product_interest: segInterest || undefined,
                    min_lead_score: segScore ? Number(segScore) : undefined,
                    not_converted_only: true,
                  },
                });
                setSegResult(res);
              }}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white font-medium"
            >
              Evaluate Segment
            </button>
          </div>
          {segResult && (
            <div className="space-y-3 pt-2">
              <div className="flex flex-wrap gap-3 text-xs">
                <Badge variant="indigo">Matched: {String(segResult.total_matched)}</Badge>
                <Badge variant="emerald">Email Eligible (Consent + Frequency Cap): {String(segResult.eligible_count)}</Badge>
                {Object.entries((segResult.excluded_breakdown as Record<string, number>) || {}).map(([k, v]) => (
                  <Badge key={k} variant="amber">Excluded ({k}): {v}</Badge>
                ))}
              </div>
            </div>
          )}
        </Card>
      )}

      {/* 8. AUTOMATION WORKFLOWS */}
      {tab === 'workflows' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {presets.map((p) => (
            <Card key={p.key} className="p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">{p.name}</h3>
                <Badge variant="indigo">{p.campaign_type}</Badge>
              </div>
              <p className="text-xs text-slate-600">{p.description}</p>
              <div className="flex gap-2 pt-1">
                <button
                  onClick={async () => {
                    const wf = await commApi.createJourneyPreset(activeWorkspace.id, p.key);
                    const runRes = await commApi.runJourney(wf.id, false);
                    notify('success', `Journey executed (${runRes.status}): ${runRes.matched_count} eligible match(es) queued for approval.`);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium"
                >
                  Create &amp; Run Journey (Approval-Gated)
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* 9. CAMPAIGN ANALYTICS */}
      {tab === 'analytics' && analytics && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            <MetricCard label="Attempted" value={String(totals.attempted || 0)} accent="slate" />
            <MetricCard label="Accepted" value={String(totals.accepted_by_provider || 0)} accent="indigo" />
            <MetricCard label="Delivered" value={String(totals.delivered || 0)} subtext={rates.delivery_rate_pct !== null ? `${rates.delivery_rate_pct}%` : 'Awaiting webhooks'} accent="emerald" />
            <MetricCard label="Bounced" value={String(totals.bounced || 0)} subtext={rates.bounce_rate_pct !== null ? `${rates.bounce_rate_pct}%` : undefined} accent="rose" />
            <MetricCard label="Opens (Approx)" value={String(totals.opens || 0)} subtext={rates.open_rate_pct !== null ? `${rates.open_rate_pct}%` : undefined} accent="amber" />
            <MetricCard label="Clicks" value={String(totals.clicks || 0)} subtext={rates.ctr_pct !== null ? `${rates.ctr_pct}% CTR` : undefined} accent="indigo" />
          </div>

          <Card className="p-5 overflow-x-auto">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Campaign Performance Breakdown</h2>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                <tr>
                  <th className="py-2 px-3">Campaign</th>
                  <th className="py-2 px-3">Channel / Provider</th>
                  <th className="py-2 px-3">Attempted</th>
                  <th className="py-2 px-3">Delivered</th>
                  <th className="py-2 px-3">Bounced / Failed</th>
                  <th className="py-2 px-3">Opens / Clicks</th>
                  <th className="py-2 px-3">Export</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {campRows.map((r) => (
                  <tr key={String(r.id)}>
                    <td className="py-2 px-3 font-medium text-slate-900">{String(r.name)}</td>
                    <td className="py-2 px-3">{String(r.channel)} · {String(r.provider_used)}</td>
                    <td className="py-2 px-3">{String(r.attempted)} (Sim: {String(r.simulated)})</td>
                    <td className="py-2 px-3">{String(r.delivered)}</td>
                    <td className="py-2 px-3">{String(r.bounced)} / {String(r.failed)}</td>
                    <td className="py-2 px-3">{String(r.opens)} / {String(r.clicks)}</td>
                    <td className="py-2 px-3">
                      <a href={`/api/communication/campaigns/${r.id}/export`} className="inline-flex items-center gap-1 text-indigo-600 hover:underline">
                        <Download className="w-3.5 h-3.5" /> CSV
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="p-4 bg-slate-50 text-xs text-slate-600 space-y-1">
            <p className="font-semibold text-slate-800">Metric Definitions &amp; Measurement Accuracy:</p>
            {((analytics.metric_definitions as string[]) || []).map((d, i) => (
              <p key={i}>• {d}</p>
            ))}
          </Card>
        </div>
      )}

      {/* 10. CONSENT & SUPPRESSION */}
      {tab === 'consent' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Card className="p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">Suppression &amp; Do-Not-Contact List ({suppression.length})</h2>
            <div className="flex flex-wrap gap-2 text-xs">
              <input placeholder="Email or phone to suppress..." value={supVal} onChange={(e) => setSupVal(e.target.value)} className="flex-1 px-3 py-1.5 border border-slate-300 rounded-lg" />
              <select value={supChannel} onChange={(e) => setSupChannel(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white">
                <option value="email">Email</option>
                <option value="sms">SMS</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="all">All Channels</option>
              </select>
              <select value={supReason} onChange={(e) => setSupReason(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white">
                <option value="do_not_contact">Do Not Contact</option>
                <option value="unsubscribed">Unsubscribed</option>
                <option value="manual">Manual Block</option>
              </select>
              <button
                onClick={async () => {
                  if (!supVal.trim()) return;
                  await commApi.addSuppression({ workspace_id: activeWorkspace.id, channel: supChannel, value: supVal, reason: supReason });
                  setSupVal('');
                  loadWorkspaceComm();
                  notify('success', 'Added to suppression list.');
                }}
                className="px-3 py-1.5 rounded-lg bg-rose-600 text-white font-medium"
              >
                Suppress
              </button>
            </div>
            <div className="space-y-1.5 max-h-72 overflow-y-auto text-xs">
              {suppression.map((s) => (
                <div key={String(s.id)} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <div>
                    <span className="font-medium text-slate-900">{String(s.normalized_value)}</span>
                    <span className="ml-2 text-slate-500">({String(s.channel)} · {String(s.reason)})</span>
                  </div>
                  <button
                    onClick={async () => {
                      await commApi.removeSuppression(Number(s.id));
                      loadWorkspaceComm();
                    }}
                    className="text-rose-600 p-1 hover:bg-rose-50 rounded"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Compliance &amp; Communication Audit Log</h2>
            <div className="space-y-1.5 max-h-80 overflow-y-auto text-xs">
              {auditLogs.map((a) => (
                <div key={String(a.id)} className="p-2.5 rounded-lg border border-slate-200">
                  <div className="flex justify-between">
                    <span className="font-semibold text-slate-800">{String(a.action)}</span>
                    <span className="text-slate-400">{String(a.created_at).slice(0, 19)}</span>
                  </div>
                  <p className="text-slate-600 mt-0.5">{String(a.summary)}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* 11. COMMUNICATION SETTINGS */}
      {tab === 'settings' && (
        <div className="space-y-6">
          <Card className="p-5 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Authorized Gmail Sender Accounts (Google OAuth 2.0)
                </h2>
                <p className="text-slate-500">
                  Manage OAuth connections, account identity verification, and test emails in Settings → Email Configuration → Sender Accounts.
                </p>
              </div>
              <Link
                to="/settings"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white font-medium hover:bg-indigo-700"
              >
                <ExternalLink className="w-3.5 h-3.5" /> Manage Sender Accounts in Settings
              </Link>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {gmailAccounts.map((acc) => (
                <div key={acc.account_email} className="p-3 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-slate-900">{acc.account_email}</p>
                    <p className="text-[11px] text-slate-500">
                      {acc.last_sent_at ? `Last sent: ${new Date(acc.last_sent_at).toLocaleString()}` : 'No sends recorded yet'}
                    </p>
                  </div>
                  <Badge variant={acc.connected ? 'emerald' : 'amber'}>
                    {acc.connected ? 'Connected' : 'Not Connected'}
                  </Badge>
                </div>
              ))}
            </div>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card className="p-5 space-y-3 text-xs">
            <h2 className="text-base font-semibold text-slate-900">Email Delivery Provider Configuration</h2>
            <p className="text-slate-500">
              API keys and SMTP passwords must be placed in backend <code>.env</code> variables (never stored in browser code).
            </p>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Active Email Provider</label>
              <select value={emailProv} onChange={(e) => setEmailProv(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white text-sm">
                <option value="simulation">Simulation / Preview Mode (No Real Delivery)</option>
                <option value="smtp">SMTP Provider (SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASSWORD)</option>
                <option value="resend">Resend (RESEND_API_KEY)</option>
                <option value="sendgrid">SendGrid (SENDGRID_API_KEY)</option>
                <option value="ses">Amazon SES (AWS_SES_REGION)</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Sender Name</label>
                <input value={senderName} onChange={(e) => setSenderName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Sender Email</label>
                <input value={senderEmail} onChange={(e) => setSenderEmail(e.target.value)} placeholder="team@yourdomain.com" className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Rate Limit / min</label>
                <input type="number" value={rateLimit} onChange={(e) => setRateLimit(Number(e.target.value))} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg" />
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Freq Cap (Days)</label>
                <input type="number" value={freqDays} onChange={(e) => setFreqDays(Number(e.target.value))} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg" />
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Max Msgs / Window</label>
                <input type="number" value={freqMax} onChange={(e) => setFreqMax(Number(e.target.value))} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg" />
              </div>
            </div>
            <div className="flex flex-wrap gap-2 pt-2">
              <button
                onClick={async () => {
                  await commApi.updateSettings({
                    workspace_id: activeWorkspace.id,
                    channel: 'email',
                    provider_name: emailProv,
                    sender_name: senderName,
                    sender_email: senderEmail,
                    rate_limit_per_minute: rateLimit,
                    frequency_cap_days: freqDays,
                    frequency_cap_max: freqMax,
                  });
                  await loadWorkspaceComm();
                  notify('success', 'Email provider settings saved.');
                }}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white font-medium"
              >
                Save Email Settings
              </button>
              <button
                onClick={async () => {
                  const res = await commApi.testEmailConnection(activeWorkspace.id);
                  setTestConnOut(res);
                }}
                className="px-4 py-2 rounded-lg border border-slate-300 font-medium"
              >
                Test Connection
              </button>
            </div>
            {testConnOut && (
              <div className={`p-2.5 rounded-lg border ${testConnOut.connected ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-rose-50 border-rose-200 text-rose-900'}`}>
                <CheckCircle2 className="w-3.5 h-3.5 inline mr-1" />
                {testConnOut.details}
              </div>
            )}
            <div className="flex gap-2 pt-2 border-t border-slate-200">
              <input placeholder="Send test email to..." value={testEmailAddr} onChange={(e) => setTestEmailAddr(e.target.value)} className="flex-1 px-3 py-1.5 border border-slate-300 rounded-lg" />
              <button
                onClick={async () => {
                  if (!testEmailAddr) return;
                  try {
                    const r = await commApi.sendTestEmail({
                      workspace_id: activeWorkspace.id,
                      to_email: testEmailAddr,
                      subject: 'MarketingFlow AI — Provider Verification',
                      body_text: 'This is a verification email from MarketingFlow AI.',
                    });
                    notify(r.success ? 'success' : 'error', `Status: ${r.delivery_status} (${r.provider_name}) ${r.error_message}`);
                  } catch (err) {
                    notify('error', err instanceof Error ? err.message : 'Test email failed.');
                  }
                }}
                className="px-3.5 py-1.5 rounded-lg bg-slate-900 text-white font-medium"
              >
                Send Test Email
              </button>
            </div>
          </Card>

          <Card className="p-5 space-y-3 text-xs">
            <h2 className="text-base font-semibold text-slate-900">SMS &amp; WhatsApp Configuration</h2>
            <div>
              <label className="block font-medium text-slate-700 mb-1">SMS Provider</label>
              <select value={smsProv} onChange={(e) => setSmsProv(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white text-sm">
                <option value="simulation">Simulation Mode</option>
                <option value="twilio">Twilio (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN)</option>
                <option value="india_dlt_sms">India DLT Gateway (SMS_API_KEY / SMS_API_URL)</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input placeholder="DLT Entity ID (India)" value={dltEntityId} onChange={(e) => setDltEntityId(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
              <input placeholder="DLT Sender Header ID" value={dltHeaderId} onChange={(e) => setDltHeaderId(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
            <button
              onClick={async () => {
                await commApi.updateSettings({
                  workspace_id: activeWorkspace.id,
                  channel: 'sms',
                  provider_name: smsProv,
                  dlt_entity_id: dltEntityId,
                  dlt_header_id: dltHeaderId,
                });
                await loadWorkspaceComm();
                notify('success', 'SMS settings saved.');
              }}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white font-medium"
            >
              Save SMS Settings
            </button>

            <div className="pt-3 border-t border-slate-200 space-y-1.5">
              <p className="font-semibold text-slate-800">WhatsApp Business Cloud API Status</p>
              <p className="text-slate-600">{String((settings?.whatsapp as Record<string, unknown>)?.details || '')}</p>
            </div>
          </Card>
          </div>
        </div>
      )}
    </div>
  );
}
