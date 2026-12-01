import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Check,
  Clock,
  Edit3,
  Eye,
  Mail,
  MessageSquare,
  Play,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Wand2,
  XCircle,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { commApi } from '../../services/communicationApi';
import { Badge, Card } from '../../components/ui/Common';

export function CampaignsTab({
  defaultChannel = 'email',
  standaloneGeneratorOnly = false,
  preselectedContactIds = [],
}: {
  defaultChannel?: 'email' | 'sms' | 'whatsapp';
  standaloneGeneratorOnly?: boolean;
  preselectedContactIds?: number[];
}) {
  const { activeWorkspace, activeDataset, notify } = useApp();
  const [meta, setMeta] = useState<{
    campaign_types: { key: string; label: string; default_cta: string }[];
    tones: string[];
  }>({ campaign_types: [], tones: [] });
  const [contacts, setContacts] = useState<Record<string, unknown>[]>([]);
  const [campaigns, setCampaigns] = useState<Record<string, unknown>[]>([]);
  const [selectedCampaign, setSelectedCampaign] = useState<Record<string, unknown> | null>(null);
  const [gmailAccounts, setGmailAccounts] = useState<
    Awaited<ReturnType<typeof commApi.listGmailAccounts>>['accounts']
  >([]);
  const [selectedSenderEmail, setSelectedSenderEmail] = useState<string>('harirk15112003@gmail.com');
  const [emailPanelMode, setEmailPanelMode] = useState<'composer' | 'bulk'>('composer');

  // Direct Email Composer state
  const [composerContactIds, setComposerContactIds] = useState<number[]>(preselectedContactIds);
  const [composerManualEmails, setComposerManualEmails] = useState('');
  const [composerCc, setComposerCc] = useState('');
  const [composerBcc, setComposerBcc] = useState('');
  const [composerSubject, setComposerSubject] = useState('');
  const [composerBody, setComposerBody] = useState('');
  const [composerTone, setComposerTone] = useState('professional');
  const [composerType, setComposerType] = useState('follow_up');
  const [composerCategory, setComposerCategory] = useState('promotional');
  const [composerManualConsent, setComposerManualConsent] = useState('unknown');
  const [composerCampaignName, setComposerCampaignName] = useState('Direct Personalized Email');
  const [composerPreviewTab, setComposerPreviewTab] = useState<'edit' | 'preview'>('edit');
  const [composerBusy, setComposerBusy] = useState(false);
  const [confirmModalData, setConfirmModalData] = useState<Record<string, any> | null>(null);
  const [composerTestEmail, setComposerTestEmail] = useState('');

  // Form / Wizard state
  const [channel, setChannel] = useState<'email' | 'sms' | 'whatsapp'>(defaultChannel);
  const [name, setName] = useState('');
  const [campaignType, setCampaignType] = useState('follow_up');
  const [messageCategory, setMessageCategory] = useState('promotional');
  const [objective, setObjective] = useState('');
  const [productInfo, setProductInfo] = useState('');
  const [mainOffer, setMainOffer] = useState('');
  const [cta, setCta] = useState('');
  const [brandName, setBrandName] = useState('Marketing Team');
  const [tone, setTone] = useState('professional_b2b');
  const [importantDetails, setImportantDetails] = useState('');
  const [dltTemplateId, setDltTemplateId] = useState('');
  const [waTemplateName, setWaTemplateName] = useState('');
  const [useAiLlm, setUseAiLlm] = useState(false);

  // Targeting filters
  const [targetLocation, setTargetLocation] = useState('');
  const [targetStatus, setTargetStatus] = useState('');
  const [targetInterest, setTargetInterest] = useState('');
  const [targetPreview, setTargetPreview] = useState<{
    total_matched: number;
    eligible_count: number;
    excluded_breakdown: Record<string, number>;
  } | null>(null);

  // Standalone AI generator state
  const [sampleContactId, setSampleContactId] = useState<number | ''>('');
  const [generatedPreview, setGeneratedPreview] = useState<{
    subject: string;
    subject_variants: string[];
    body_text: string;
    quality_score: number;
    quality_warnings: string[];
    provider_used: string;
  } | null>(null);

  // Edit recipient modal & Test send
  const [editingRec, setEditingRec] = useState<Record<string, unknown> | null>(null);
  const [editSubject, setEditSubject] = useState('');
  const [editBody, setEditBody] = useState('');
  const [testTarget, setTestTarget] = useState('');
  const [scheduleAt, setScheduleAt] = useState('');

  useEffect(() => {
    setChannel(defaultChannel);
  }, [defaultChannel]);

  useEffect(() => {
    if (preselectedContactIds.length > 0) {
      setComposerContactIds(preselectedContactIds);
      setEmailPanelMode('composer');
    }
  }, [preselectedContactIds]);

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    const [m, ct, camps, gmail] = await Promise.all([
      commApi.getMeta(),
      commApi.listContacts(activeWorkspace.id),
      commApi.listCampaigns(activeWorkspace.id, standaloneGeneratorOnly ? undefined : channel),
      commApi.listGmailAccounts().catch(() => null),
    ]);
    setMeta(m);
    setContacts(ct);
    setCampaigns(camps);
    if (gmail?.accounts) {
      setGmailAccounts(gmail.accounts);
      const firstConn = gmail.accounts.find((a) => a.connected);
      if (firstConn) setSelectedSenderEmail(firstConn.account_email);
    }
    if (ct.length > 0 && !sampleContactId) setSampleContactId(Number(ct[0].id));
  }, [activeWorkspace, channel, sampleContactId, standaloneGeneratorOnly]);

  useEffect(() => {
    loadData().catch(() => { });
  }, [loadData]);

  const checkTargetCount = async () => {
    if (!activeWorkspace) return;
    const res = await commApi.previewTargeting({
      workspace_id: activeWorkspace.id,
      channel,
      message_category: messageCategory,
      targeting: {
        location: targetLocation || undefined,
        lead_status: targetStatus || undefined,
        product_interest: targetInterest || undefined,
      },
    });
    setTargetPreview(res);
  };

  const handleGenerateStandalone = async () => {
    if (!activeWorkspace) return;
    try {
      const res = await commApi.generateEmail({
        workspace_id: activeWorkspace.id,
        contact_id: sampleContactId || null,
        campaign_type: campaignType,
        message_category: messageCategory,
        objective,
        product_info: productInfo,
        main_offer: mainOffer,
        cta,
        brand_name: brandName,
        tone,
        important_details: importantDetails,
        use_ai_llm: true,
      });
      setGeneratedPreview(res);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Generation failed.');
    }
  };

  const handleCreateCampaign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !name.trim()) return;
    try {
      const created = await commApi.createCampaign({
        workspace_id: activeWorkspace.id,
        dataset_id: activeDataset?.id ?? null,
        channel,
        name,
        campaign_type: campaignType,
        message_category: messageCategory,
        objective,
        product_info: productInfo,
        main_offer: mainOffer,
        cta,
        brand_name: brandName,
        tone,
        important_details: importantDetails,
        dlt_template_id: dltTemplateId,
        whatsapp_template_name: waTemplateName,
        sender_email: channel === 'email' ? selectedSenderEmail : '',
        selected_contact_ids: channel === 'email' && composerContactIds.length > 0 ? composerContactIds : undefined,
        use_ai_llm: useAiLlm,
        targeting: {
          location: targetLocation || undefined,
          lead_status: targetStatus || undefined,
          product_interest: targetInterest || undefined,
        },
      });
      const detail = await commApi.getCampaignDetail(Number(created.id));
      setSelectedCampaign(detail);
      await loadData();
      notify('success', `Campaign "${name}" created with ${detail.recipient_count} drafted recipient(s).`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create campaign.');
    }
  };

  const refreshSelected = async (campId: number) => {
    const d = await commApi.getCampaignDetail(campId);
    setSelectedCampaign(d);
    await loadData();
  };

  if (standaloneGeneratorOnly) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-3 text-xs">
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-indigo-600" /> AI Email Personalization Studio
          </h2>
          <div>
            <label className="block font-medium text-slate-700 mb-1">Preview With Imported Customer</label>
            <select
              value={sampleContactId}
              onChange={(e) => setSampleContactId(e.target.value ? Number(e.target.value) : '')}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white text-sm"
            >
              <option value="">-- Generic (Missing Customer Details Test) --</option>
              {contacts.map((c) => (
                <option key={String(c.id)} value={String(c.id)}>
                  {String(c.full_name || c.email)} ({String(c.company_name || c.location || 'No company')})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Email Campaign Type</label>
              <select value={campaignType} onChange={(e) => setCampaignType(e.target.value)} className="w-full px-2.5 py-2 border border-slate-300 rounded-lg bg-white">
                {meta.campaign_types.map((t) => (
                  <option key={t.key} value={t.key}>{t.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Tone</label>
              <select value={tone} onChange={(e) => setTone(e.target.value)} className="w-full px-2.5 py-2 border border-slate-300 rounded-lg bg-white">
                {meta.tones.map((t) => (
                  <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>
                ))}
              </select>
            </div>
          </div>
          <input placeholder="Brand Name" value={brandName} onChange={(e) => setBrandName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          <input placeholder="Campaign Objective" value={objective} onChange={(e) => setObjective(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          <input placeholder="Product / Service Information" value={productInfo} onChange={(e) => setProductInfo(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          <input placeholder="Main Offer (never fabricated if empty)" value={mainOffer} onChange={(e) => setMainOffer(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          <input placeholder="Call to Action (CTA)" value={cta} onChange={(e) => setCta(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          <button
            onClick={handleGenerateStandalone}
            className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            Generate Personalized Preview &amp; Quality Check
          </button>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Live Personalized Output &amp; Quality Guard</h2>
          {generatedPreview ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <Badge variant="indigo">{generatedPreview.provider_used}</Badge>
                <Badge variant={generatedPreview.quality_score >= 85 ? 'emerald' : 'amber'}>
                  Quality Score: {generatedPreview.quality_score}/100
                </Badge>
              </div>
              <div>
                <p className="font-semibold text-slate-700 mb-1">Subject Variants (A/B/C):</p>
                <ul className="space-y-1 text-slate-600 list-disc list-inside">
                  {generatedPreview.subject_variants.map((sv, i) => (
                    <li key={i}>{sv}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-slate-700 mb-1">Selected Subject: {generatedPreview.subject}</p>
                <pre className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap font-sans text-slate-800 text-xs">
                  {generatedPreview.body_text}
                </pre>
              </div>
              {generatedPreview.quality_warnings.length > 0 && (
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
                  <p className="font-semibold mb-1">Quality Warnings:</p>
                  {generatedPreview.quality_warnings.map((w, i) => <p key={i}>• {w}</p>)}
                </div>
              )}
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a contact and click Generate to test personalization rules and quality checks.</p>
          )}
        </Card>
      </div>
    );
  }

  const recipients = (selectedCampaign?.recipients as Record<string, unknown>[]) || [];

  const handleComposerGenerateAI = async () => {
    if (!activeWorkspace) return;
    setComposerBusy(true);
    try {
      const targetContactId = composerContactIds[0] || (contacts[0] ? Number(contacts[0].id) : null);
      const res = await commApi.generateEmail({
        workspace_id: activeWorkspace.id,
        contact_id: targetContactId,
        campaign_type: composerType,
        message_category: composerCategory,
        tone: composerTone,
        brand_name: brandName || 'MarketingFlow AI',
        use_ai_llm: true,
      });
      setComposerSubject(res.subject);
      setComposerBody(res.body_text);
      notify('success', `Generated draft via ${res.provider_used}`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'AI generation failed.');
    } finally {
      setComposerBusy(false);
    }
  };

  const handleComposerRewrite = async (targetTone?: string) => {
    if (!activeWorkspace || !composerBody.trim()) return;
    setComposerBusy(true);
    try {
      const useTone = targetTone || composerTone;
      const res = await commApi.rewriteEmail({
        workspace_id: activeWorkspace.id,
        subject: composerSubject,
        body_text: composerBody,
        tone: useTone,
      });
      setComposerSubject(res.subject);
      setComposerBody(res.body_text);
      if (targetTone) setComposerTone(targetTone);
      notify('success', `Rewrote draft in "${useTone}" tone (${res.provider_used}).`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Rewrite failed.');
    } finally {
      setComposerBusy(false);
    }
  };

  const handleComposerSubmit = async (mode: 'draft' | 'preview' | 'send') => {
    if (!activeWorkspace) return;
    setComposerBusy(true);
    try {
      const manualList = composerManualEmails
        .split(/[\s,;]+/)
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await commApi.sendDirectComposer({
        workspace_id: activeWorkspace.id,
        sender_email: selectedSenderEmail,
        recipient_contact_ids: composerContactIds,
        to_emails: manualList,
        cc_emails: composerCc,
        bcc_emails: composerBcc,
        subject: composerSubject,
        body_text: composerBody,
        campaign_name: composerCampaignName,
        campaign_type: composerType,
        message_category: composerCategory,
        tone: composerTone,
        manual_email_consent: composerManualConsent,
        save_draft_only: mode === 'draft',
        confirm_send: mode === 'send',
      });
      if (mode === 'draft') {
        notify('success', `Saved draft campaign #${res.campaign_id} (${res.eligible_count} recipient(s)).`);
        await loadData();
        await refreshSelected(Number(res.campaign_id));
      } else if (mode === 'preview') {
        setConfirmModalData(res);
      } else if (mode === 'send') {
        setConfirmModalData(null);
        notify(
          res.failed > 0 ? 'info' : 'success',
          `Gmail dispatch finished (${res.status}): sent=${res.accepted_by_provider}, failed=${res.failed}`
        );
        await loadData();
        await refreshSelected(Number(res.campaign_id));
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Action failed.');
    } finally {
      setComposerBusy(false);
    }
  };

  const activeGmailObj = gmailAccounts.find((a) => a.account_email === selectedSenderEmail);

  return (
    <div className="space-y-6">
      {channel === 'email' && (
        <div className="space-y-4">
          {/* Sender Gmail Selection + Composer vs Bulk Toggle */}
          <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-slate-200 shadow-sm">
            <div className="flex flex-wrap items-center gap-2.5 text-xs">
              <span className="font-semibold text-slate-700">Choose Sender Gmail Account:</span>
              <select
                value={selectedSenderEmail}
                onChange={(e) => setSelectedSenderEmail(e.target.value)}
                className="px-3 py-1.5 border border-slate-300 rounded-lg bg-white font-medium text-slate-800"
              >
                {(gmailAccounts.length > 0
                  ? gmailAccounts
                  : [{ account_email: 'harirk15112003@gmail.com', connected: false }]
                ).map((acc) => (
                  <option key={acc.account_email} value={acc.account_email}>
                    {acc.account_email} — {acc.connected ? 'Connected' : 'Not Connected'}
                  </option>
                ))}
                <option value="">Workspace Default Email Provider (SMTP / Simulation)</option>
              </select>
              {selectedSenderEmail && (
                <Badge variant={activeGmailObj?.connected ? 'emerald' : 'amber'}>
                  {activeGmailObj?.connected
                    ? activeGmailObj.auth_method === 'smtp'
                      ? 'Connected via Gmail SMTP (STARTTLS)'
                      : 'Connected via OAuth'
                    : 'Not Connected — Configure in Settings'}
                </Badge>
              )}
            </div>

            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => setEmailPanelMode('composer')}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium ${emailPanelMode === 'composer' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700'
                  }`}
              >
                Email Composer
              </button>
              <button
                type="button"
                onClick={() => setEmailPanelMode('bulk')}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium ${emailPanelMode === 'bulk' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700'
                  }`}
              >
                Bulk Campaign Wizard
              </button>
            </div>
          </div>

          {emailPanelMode === 'composer' && (
            <Card className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                    <Mail className="w-4 h-4 text-indigo-600" /> AI-Assisted Gmail Composer
                  </h2>
                  <p className="text-xs text-slate-500">
                    Send personalized emails directly through <strong>{selectedSenderEmail || 'default provider'}</strong> to selected contacts or manually entered recipients.
                  </p>
                </div>
                <div className="flex gap-1.5 text-xs">
                  <button
                    type="button"
                    onClick={() => setComposerPreviewTab('edit')}
                    className={`px-2.5 py-1 rounded ${composerPreviewTab === 'edit' ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-700'}`}
                  >
                    Plain / Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => setComposerPreviewTab('preview')}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded ${composerPreviewTab === 'preview' ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-700'}`}
                  >
                    <Eye className="w-3.5 h-3.5" /> HTML Preview
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <input
                  value={composerCampaignName}
                  onChange={(e) => setComposerCampaignName(e.target.value)}
                  placeholder="Campaign Label"
                  className="px-3 py-2 border border-slate-300 rounded-lg"
                />
                <select
                  value={composerCategory}
                  onChange={(e) => setComposerCategory(e.target.value)}
                  className="px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="promotional">Category: Promotional (Consent Required)</option>
                  <option value="transactional">Category: Transactional / Support</option>
                </select>
                <select
                  value={composerType}
                  onChange={(e) => setComposerType(e.target.value)}
                  className="px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  {meta.campaign_types.map((t) => (
                    <option key={t.key} value={t.key}>{t.label}</option>
                  ))}
                </select>
              </div>

              {/* To (Selected + Manual), CC, BCC */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">
                    To: Manual Email(s) ({composerContactIds.length} selected contact(s) also attached)
                  </label>
                  <input
                    value={composerManualEmails}
                    onChange={(e) => setComposerManualEmails(e.target.value)}
                    placeholder="Comma or semicolon separated emails (optional if selected from Contacts)"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                  />
                  {composerManualEmails.trim() && (
                    <select
                      value={composerManualConsent}
                      onChange={(e) => setComposerManualConsent(e.target.value)}
                      className="mt-1.5 w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-slate-50 text-[11px]"
                    >
                      <option value="unknown">Manual recipient consent: Unknown</option>
                      <option value="opted_in">Confirmed: Manual recipient opted in to emails</option>
                    </select>
                  )}
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">CC</label>
                    <input
                      value={composerCc}
                      onChange={(e) => setComposerCc(e.target.value)}
                      placeholder="cc1@example.com, ..."
                      className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">BCC</label>
                    <input
                      value={composerBcc}
                      onChange={(e) => setComposerBcc(e.target.value)}
                      placeholder="bcc@example.com"
                      className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                    />
                  </div>
                </div>
              </div>

              <div className="space-y-2 text-xs">
                <input
                  value={composerSubject}
                  onChange={(e) => setComposerSubject(e.target.value)}
                  placeholder="Subject line (supports {{name}} and {{company}} personalization)"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg font-medium text-sm"
                />

                {composerPreviewTab === 'edit' ? (
                  <textarea
                    rows={8}
                    value={composerBody}
                    onChange={(e) => setComposerBody(e.target.value)}
                    placeholder="Write your personalized email body here, or click 'Generate Email with AI' below..."
                    className="w-full p-3 border border-slate-300 rounded-lg font-sans text-xs"
                  />
                ) : (
                  <div className="p-4 rounded-lg border border-slate-200 bg-slate-50 text-xs space-y-2">
                    <p className="text-slate-500">
                      <strong>From:</strong> {selectedSenderEmail || 'Default Provider'} &nbsp;|&nbsp;{' '}
                      <strong>Subject:</strong> {composerSubject || '(Empty subject)'}
                    </p>
                    <div className="p-4 bg-white rounded border border-slate-200 whitespace-pre-wrap text-slate-800 leading-relaxed">
                      {composerBody || '(Empty body)'}
                    </div>
                  </div>
                )}
              </div>

              {/* AI & Composer Actions */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={composerBusy}
                    onClick={handleComposerGenerateAI}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 font-medium hover:bg-indigo-100 disabled:opacity-50"
                  >
                    <Sparkles className="w-3.5 h-3.5" /> Generate Email with AI
                  </button>
                  <button
                    type="button"
                    disabled={composerBusy || !composerBody.trim()}
                    onClick={() => handleComposerRewrite()}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-700 font-medium hover:bg-slate-50 disabled:opacity-50"
                  >
                    <Wand2 className="w-3.5 h-3.5" /> Rewrite Email
                  </button>
                  <select
                    value={composerTone}
                    onChange={(e) => {
                      const nextTone = e.target.value;
                      setComposerTone(nextTone);
                      if (composerBody.trim()) handleComposerRewrite(nextTone);
                    }}
                    className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    <option value="professional">Change Tone: Professional</option>
                    <option value="friendly">Change Tone: Friendly</option>
                    <option value="sales_focused">Change Tone: Sales-Focused</option>
                    <option value="concise">Change Tone: Concise</option>
                    <option value="formal">Change Tone: Formal</option>
                  </select>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={composerBusy}
                    onClick={() => handleComposerSubmit('draft')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-800 font-medium hover:bg-slate-50 disabled:opacity-50"
                  >
                    <Save className="w-3.5 h-3.5" /> Save Draft
                  </button>
                  <button
                    type="button"
                    disabled={composerBusy}
                    onClick={() => handleComposerSubmit('preview')}
                    className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold disabled:opacity-50"
                  >
                    <Send className="w-3.5 h-3.5" /> Preview &amp; Send Now
                  </button>
                </div>
              </div>

              {/* Quick Send Test inside Composer */}
              {selectedSenderEmail && (
                <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100 text-xs">
                  <span className="text-slate-500 font-medium">Quick Test via {selectedSenderEmail}:</span>
                  <input
                    type="email"
                    value={composerTestEmail}
                    onChange={(e) => setComposerTestEmail(e.target.value)}
                    placeholder="Your test recipient email..."
                    className="flex-1 max-w-xs px-2.5 py-1.5 border border-slate-300 rounded-lg"
                  />
                  <button
                    type="button"
                    disabled={composerBusy || !composerTestEmail.trim()}
                    onClick={async () => {
                      if (!activeWorkspace) return;
                      setComposerBusy(true);
                      try {
                        const r = await commApi.testSendGmailAccount(selectedSenderEmail, {
                          workspace_id: activeWorkspace.id,
                          to_email: composerTestEmail.trim(),
                          subject: composerSubject || 'MarketingFlow AI — Test Email',
                          body_text: composerBody || 'Test email from MarketingFlow AI Composer.',
                        });
                        notify('success', `Test accepted by Gmail (ID: ${r.provider_message_id})`);
                      } catch (err) {
                        notify('error', err instanceof Error ? err.message : 'Test email failed.');
                      } finally {
                        setComposerBusy(false);
                      }
                    }}
                    className="px-3 py-1.5 rounded-lg bg-slate-900 text-white font-medium disabled:opacity-50"
                  >
                    Send Test Email
                  </button>
                </div>
              )}
            </Card>
          )}
        </div>
      )}

      {/* Campaign Creation Wizard */}
      {(channel !== 'email' || emailPanelMode === 'bulk') && (
        <Card className="p-5">
          <h2 className="text-base font-semibold text-slate-900 mb-3 flex items-center gap-2">
            {channel === 'email' ? <Mail className="w-4 h-4 text-indigo-600" /> : <MessageSquare className="w-4 h-4 text-indigo-600" />}
            Create {channel.toUpperCase()} Personalized Campaign
          </h2>

          <form onSubmit={handleCreateCampaign} className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <input required placeholder="Campaign Name (e.g. Chennai Packaging Follow-up)" value={name} onChange={(e) => setName(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <select value={campaignType} onChange={(e) => setCampaignType(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg bg-white">
              {meta.campaign_types.map((t) => (
                <option key={t.key} value={t.key}>{t.label}</option>
              ))}
            </select>
            <select value={messageCategory} onChange={(e) => setMessageCategory(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg bg-white">
              <option value="promotional">Promotional (Consent + Unsubscribe Required)</option>
              <option value="transactional">Transactional (Order/Appointment Notice)</option>
            </select>

            <input placeholder="Brand / Sender Display Name" value={brandName} onChange={(e) => setBrandName(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <select value={tone} onChange={(e) => setTone(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg bg-white">
              {meta.tones.map((t) => (
                <option key={t} value={t}>Tone: {t.replace(/_/g, ' ')}</option>
              ))}
            </select>
            <input placeholder="Call To Action (CTA)" value={cta} onChange={(e) => setCta(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />

            <input placeholder="Product / Service Info" value={productInfo} onChange={(e) => setProductInfo(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <input placeholder="Main Offer (optional, explicit)" value={mainOffer} onChange={(e) => setMainOffer(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />
            <input placeholder="Objective / Important Details" value={objective} onChange={(e) => setObjective(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-lg" />

            {channel === 'sms' && (
              <input placeholder="TRAI DLT Approved Template ID (required for India DLT)" value={dltTemplateId} onChange={(e) => setDltTemplateId(e.target.value)} className="px-3 py-2 border border-amber-300 rounded-lg md:col-span-3" />
            )}
            {channel === 'whatsapp' && (
              <input placeholder="Approved Meta WhatsApp Template Name (e.g. packaging_followup_v1)" value={waTemplateName} onChange={(e) => setWaTemplateName(e.target.value)} className="px-3 py-2 border border-emerald-300 rounded-lg md:col-span-3" />
            )}

            {/* Targeting Bar */}
            <div className="md:col-span-3 p-3 rounded-lg bg-slate-50 border border-slate-200 flex flex-wrap items-center gap-2">
              <span className="font-semibold text-slate-700">Targeting:</span>
              <input placeholder="Location (e.g. Chennai)" value={targetLocation} onChange={(e) => setTargetLocation(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white" />
              <input placeholder="Status (e.g. Interested)" value={targetStatus} onChange={(e) => setTargetStatus(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white" />
              <input placeholder="Interest keyword" value={targetInterest} onChange={(e) => setTargetInterest(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded bg-white" />
              <button type="button" onClick={checkTargetCount} className="px-3 py-1.5 rounded bg-slate-800 text-white font-medium">
                Check Eligible Count
              </button>
              {targetPreview && (
                <span className="text-indigo-700 font-semibold">
                  {targetPreview.eligible_count} eligible of {targetPreview.total_matched} matched
                </span>
              )}
            </div>

            <div className="md:col-span-3 flex flex-wrap items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-slate-600">
                <input type="checkbox" checked={useAiLlm} onChange={(e) => setUseAiLlm(e.target.checked)} />
                Use configured external LLM when available (otherwise local personalization engine)
              </label>
              <button type="submit" className="px-5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium">
                Generate Personalized Drafts
              </button>
            </div>
          </form>
        </Card>
      )}

      {/* Campaign List + Active Preview/Approval/Dispatch */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-4 lg:col-span-1 h-fit space-y-2">
          <h3 className="text-sm font-semibold text-slate-900">
            {channel.toUpperCase()} Campaigns ({campaigns.length})
          </h3>
          {campaigns.length === 0 ? (
            <p className="text-xs text-slate-500">No {channel} campaigns yet.</p>
          ) : (
            campaigns.map((c) => (
              <button
                key={String(c.id)}
                onClick={() => refreshSelected(Number(c.id))}
                className={`w-full text-left p-3 rounded-lg border text-xs transition ${selectedCampaign?.id === c.id ? 'bg-indigo-50 border-indigo-400' : 'bg-slate-50 border-slate-200 hover:bg-slate-100'
                  }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900 truncate">{String(c.name)}</span>
                  <Badge variant={c.status === 'completed' ? 'emerald' : c.status === 'failed' ? 'rose' : 'amber'}>
                    {String(c.status)}
                  </Badge>
                </div>
                <p className="text-slate-500 mt-1">
                  {String(c.valid_count)} valid / {String(c.recipient_count)} total · {String(c.approved_count)} approved
                </p>
              </button>
            ))
          )}
        </Card>

        <Card className="p-5 lg:col-span-2 space-y-4">
          {selectedCampaign ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{String(selectedCampaign.name)}</h3>
                  <p className="text-xs text-slate-500">
                    Status: <strong>{String(selectedCampaign.status)}</strong> · Provider: {String(selectedCampaign.provider_used || 'Pending send')}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={async () => {
                      await commApi.bulkRecipientAction(Number(selectedCampaign.id), 'approve_all_valid');
                      await commApi.approveCampaign(Number(selectedCampaign.id));
                      await refreshSelected(Number(selectedCampaign.id));
                      notify('success', 'All valid recipients & campaign approved.');
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium"
                  >
                    <ShieldCheck className="w-3.5 h-3.5" /> Approve All Valid
                  </button>
                  <button
                    onClick={async () => {
                      try {
                        const res = await commApi.sendCampaign(Number(selectedCampaign.id));
                        await refreshSelected(Number(selectedCampaign.id));
                        notify('success', `Dispatch finished (${res.status}): accepted=${res.accepted_by_provider}, simulated=${res.simulated}, failed=${res.failed}`);
                      } catch (err) {
                        notify('error', err instanceof Error ? err.message : 'Send failed.');
                      }
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium"
                  >
                    <Send className="w-3.5 h-3.5" /> Send Approved
                  </button>
                  <button
                    onClick={async () => {
                      try {
                        const res = await commApi.retryCampaign(Number(selectedCampaign.id));
                        await refreshSelected(Number(selectedCampaign.id));
                        notify('info', `Retry completed: attempted=${res.attempted}`);
                      } catch (err) {
                        notify('error', err instanceof Error ? err.message : 'Retry failed.');
                      }
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium"
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Retry Failed
                  </button>
                  <button
                    onClick={async () => {
                      await commApi.cancelCampaign(Number(selectedCampaign.id));
                      await refreshSelected(Number(selectedCampaign.id));
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-rose-200 text-rose-600 text-xs font-medium"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Cancel
                  </button>
                </div>
              </div>

              {/* Test Send & Schedule Controls */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
                <div className="flex gap-2">
                  <input
                    placeholder={channel === 'email' ? 'Test email address...' : 'Test mobile number...'}
                    value={testTarget}
                    onChange={(e) => setTestTarget(e.target.value)}
                    className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded bg-white"
                  />
                  <button
                    onClick={async () => {
                      if (!activeWorkspace || !testTarget) return;
                      try {
                        if (channel === 'email') {
                          const r = await commApi.sendTestEmail({
                            workspace_id: activeWorkspace.id,
                            to_email: testTarget,
                            subject: String(recipients[0]?.subject || selectedCampaign.name),
                            body_text: String(recipients[0]?.body_text || 'Test message'),
                          });
                          notify(r.success ? 'success' : 'error', `Test email: ${r.delivery_status} (${r.provider_name}) ${r.error_message}`);
                        } else {
                          const r = await commApi.sendTestSMS({
                            workspace_id: activeWorkspace.id,
                            to_phone: testTarget,
                            body_text: String(recipients[0]?.body_text || 'Test SMS'),
                            dlt_template_id: dltTemplateId,
                          });
                          notify(r.success ? 'success' : 'error', `Test SMS: ${r.delivery_status} (${r.provider_name}) ${r.error_message}`);
                        }
                      } catch (err) {
                        notify('error', err instanceof Error ? err.message : 'Test send failed.');
                      }
                    }}
                    className="px-3 py-1.5 rounded bg-slate-900 text-white font-medium"
                  >
                    Send Test
                  </button>
                </div>

                <div className="flex gap-2">
                  <input
                    type="datetime-local"
                    value={scheduleAt}
                    onChange={(e) => setScheduleAt(e.target.value)}
                    className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded bg-white"
                  />
                  <button
                    onClick={async () => {
                      if (!scheduleAt) return;
                      try {
                        await commApi.scheduleCampaign(Number(selectedCampaign.id), new Date(scheduleAt).toISOString());
                        await refreshSelected(Number(selectedCampaign.id));
                        notify('success', 'Campaign scheduled.');
                      } catch (err) {
                        notify('error', err instanceof Error ? err.message : 'Schedule failed (approve first).');
                      }
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded border border-slate-300 bg-white font-medium"
                  >
                    <Clock className="w-3.5 h-3.5" /> Schedule
                  </button>
                </div>
              </div>

              {/* Recipient Preview Table */}
              <div className="overflow-x-auto max-h-96">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-y border-slate-200 text-slate-600 sticky top-0">
                    <tr>
                      <th className="py-2 px-2.5">Recipient</th>
                      <th className="py-2 px-2.5">Subject / Preview</th>
                      <th className="py-2 px-2.5">Validation</th>
                      <th className="py-2 px-2.5">Status</th>
                      <th className="py-2 px-2.5">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {recipients.map((r) => (
                      <tr key={String(r.id)} className="hover:bg-slate-50">
                        <td className="py-2 px-2.5">
                          <p className="font-medium text-slate-900">{String(r.recipient_name)}</p>
                          <p className="text-[11px] text-slate-500">{String(r.recipient_email || r.recipient_phone)}</p>
                        </td>
                        <td className="py-2 px-2.5 max-w-xs">
                          {Boolean(r.subject) && <p className="font-medium text-slate-800 truncate">{String(r.subject)}</p>}
                          <p className="text-slate-500 truncate">{String(r.body_text)}</p>
                        </td>
                        <td className="py-2 px-2.5">
                          <Badge variant={r.validation_status === 'valid' ? 'emerald' : 'rose'}>
                            {String(r.validation_status)}
                          </Badge>
                        </td>
                        <td className="py-2 px-2.5">
                          <Badge variant={r.delivery_status === 'failed' ? 'rose' : r.delivery_status === 'delivered' || r.delivery_status === 'accepted_by_provider' ? 'emerald' : 'slate'}>
                            {String(r.approval_status)} / {String(r.delivery_status)}
                          </Badge>
                          {Boolean(r.error_message) && <p className="text-[10px] text-rose-600 mt-0.5">{String(r.error_message)}</p>}
                        </td>
                        <td className="py-2 px-2.5 flex gap-1">
                          <button
                            onClick={() => {
                              setEditingRec(r);
                              setEditSubject(String(r.subject || ''));
                              setEditBody(String(r.body_text || ''));
                            }}
                            className="p-1 rounded border border-slate-200 hover:bg-slate-100"
                            title="Open & Edit Personalized Message"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                          </button>
                          {r.validation_status === 'valid' && r.approval_status !== 'approved' && (
                            <button
                              onClick={async () => {
                                await commApi.editRecipient(Number(selectedCampaign.id), Number(r.id), { approval_status: 'approved' });
                                refreshSelected(Number(selectedCampaign.id));
                              }}
                              className="p-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200"
                              title="Approve"
                            >
                              <Check className="w-3.5 h-3.5" />
                            </button>
                          )}
                          {r.approval_status !== 'excluded' && (
                            <button
                              onClick={async () => {
                                await commApi.editRecipient(Number(selectedCampaign.id), Number(r.id), { approval_status: 'excluded' });
                                refreshSelected(Number(selectedCampaign.id));
                              }}
                              className="p-1 rounded bg-rose-50 text-rose-700 border border-rose-200"
                              title="Exclude recipient"
                            >
                              <XCircle className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <div className="py-12 text-center text-xs text-slate-500">
              <Play className="w-6 h-6 mx-auto mb-2 text-slate-400" />
              Create a campaign above or select one from the left to preview individualized drafts, edit messages, approve, and dispatch.
            </div>
          )}
        </Card>
      </div>

      {/* Individual Message Editor Modal */}
      {editingRec && selectedCampaign && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-xl w-full p-6 space-y-4">
            <h3 className="text-base font-semibold text-slate-900">
              Edit Message for {String(editingRec.recipient_name)}
            </h3>
            {channel === 'email' && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Subject</label>
                <input
                  value={editSubject}
                  onChange={(e) => setEditSubject(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Message Body</label>
              <textarea
                rows={9}
                value={editBody}
                onChange={(e) => setEditBody(e.target.value)}
                className="w-full p-3 text-xs border border-slate-300 rounded-lg font-sans"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button onClick={() => setEditingRec(null)} className="px-3.5 py-2 rounded-lg border border-slate-300 text-xs font-medium">
                Cancel
              </button>
              <button
                onClick={async () => {
                  await commApi.editRecipient(Number(selectedCampaign.id), Number(editingRec.id), {
                    subject: editSubject,
                    body_text: editBody,
                  });
                  setEditingRec(null);
                  refreshSelected(Number(selectedCampaign.id));
                  notify('success', 'Recipient message updated.');
                }}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-medium"
              >
                Save Changes
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Pre-Send Confirmation Screen Modal */}
      {confirmModalData && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-2xl max-w-2xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between border-b border-slate-200 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">Confirm Real Email Dispatch</h3>
                <p className="text-xs text-slate-500">
                  Emails will be sent through Gmail API from your selected authorized account.
                </p>
              </div>
              <Badge variant="indigo">From: {String(confirmModalData.sender_email)}</Badge>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
              <div>
                <span className="text-slate-500 block">Eligible Recipients</span>
                <strong className="text-emerald-700 text-sm">{Number(confirmModalData.eligible_count || 0)}</strong>
              </div>
              <div>
                <span className="text-slate-500 block">Excluded (DNC / Unsubscribed / Consent)</span>
                <strong className="text-rose-700 text-sm">{Number(confirmModalData.excluded_count || 0)}</strong>
              </div>
              {Boolean(confirmModalData.cc_emails) && (
                <div className="col-span-2 text-slate-700">
                  <strong>CC:</strong> {String(confirmModalData.cc_emails)}
                </div>
              )}
              {Boolean(confirmModalData.bcc_emails) && (
                <div className="col-span-2 text-slate-700">
                  <strong>BCC:</strong> {String(confirmModalData.bcc_emails)}
                </div>
              )}
              <div className="col-span-2 text-slate-800">
                <strong>Subject:</strong> {String(confirmModalData.subject)}
              </div>
            </div>

            {(confirmModalData.consent_warnings as string[] | undefined)?.length ? (
              <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <div>
                  {(confirmModalData.consent_warnings as string[]).map((w, idx) => (
                    <p key={idx}>{w}</p>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="space-y-1 text-xs">
              <p className="font-semibold text-slate-700">Message Preview:</p>
              <pre className="p-3 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap font-sans text-slate-800 max-h-40 overflow-y-auto">
                {String(confirmModalData.body_text)}
              </pre>
            </div>

            <div className="space-y-1 text-xs">
              <p className="font-semibold text-slate-700">Recipient List:</p>
              <div className="max-h-32 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100">
                {((confirmModalData.eligible_recipients as Record<string, any>[]) || []).map((r, i) => (
                  <div key={i} className="px-3 py-1.5 flex justify-between">
                    <span className="font-medium text-slate-800">{String(r.email)}</span>
                    <span className="text-slate-500">{String(r.full_name || '—')}</span>
                  </div>
                ))}
                {((confirmModalData.excluded_recipients as Record<string, any>[]) || []).map((ex, i) => (
                  <div key={`ex-${i}`} className="px-3 py-1.5 flex justify-between bg-rose-50/50 text-rose-700">
                    <span>{String(ex.email)}</span>
                    <span>Excluded: {String(ex.reason)}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-200">
              <button
                type="button"
                onClick={() => setConfirmModalData(null)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={composerBusy || Number(confirmModalData.eligible_count || 0) === 0}
                onClick={() => handleComposerSubmit('send')}
                className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                {composerBusy ? 'Sending...' : `Confirm & Send (${Number(confirmModalData.eligible_count || 0)})`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
