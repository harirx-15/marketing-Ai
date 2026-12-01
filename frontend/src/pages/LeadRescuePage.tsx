import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  ClipboardList,
  LifeBuoy,
  Mail,
  MessageSquare,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, EmptyState, LoadingState, MetricCard, NoDatasetNotice } from '../components/ui/Common';
import { ModuleAIAssistant } from '../components/ai/ModuleAIAssistant';
import { LeadRecordItem } from '../types';
import { formatCurrency } from '../utils/formatters';

export function LeadRescuePage() {
  const { activeDataset, activeWorkspace, notify } = useApp();
  const [loading, setLoading] = useState(false);
  const [applicable, setApplicable] = useState(true);
  const [reason, setReason] = useState('');
  const [rescueList, setRescueList] = useState<LeadRecordItem[]>([]);
  const [allLeadsCount, setAllLeadsCount] = useState(0);
  const [draftModal, setDraftModal] = useState<{
    lead: LeadRecordItem;
    channel: string;
    subject: string;
    body: string;
    approval_notice: string;
  } | null>(null);

  const loadRescueLeads = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    try {
      const res = await api.analyzeLeads({
        dataset_id: activeDataset.id,
        hot_threshold: 75,
        warm_threshold: 45,
      });
      setApplicable(res.applicable);
      setReason(res.reason);
      setRescueList(res.rescue_opportunities || []);
      setAllLeadsCount(res.summary?.total_leads || 0);
    } catch (err) {
      setApplicable(false);
      setReason(err instanceof Error ? err.message : 'Unable to analyze leads.');
      notify('error', err instanceof Error ? err.message : 'Failed to load Lead Rescue.');
    } finally {
      setLoading(false);
    }
  }, [activeDataset, notify]);

  useEffect(() => {
    setRescueList([]);
    if (activeDataset) loadRescueLeads();
  }, [activeDataset, loadRescueLeads]);

  if (!activeDataset) return <NoDatasetNotice feature="Lead Rescue" />;

  const handleDraft = async (lead: LeadRecordItem, channel: string) => {
    if (!lead.id) {
      notify('error', 'Lead record ID unavailable.');
      return;
    }
    try {
      const d = await api.draftLeadMessage({ lead_id: lead.id, channel, tone: 'consultative' });
      setDraftModal({ lead, channel, ...d });
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to generate draft.');
    }
  };

  const handleStatusUpdate = async (lead: LeadRecordItem, status: string) => {
    if (!lead.id) return;
    try {
      await api.updateLeadRescue(lead.id, { rescue_status: status });
      notify('success', `${lead.lead_name} marked as ${status.replace('_', ' ')}.`);
      await loadRescueLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Status update failed.');
    }
  };

  const handlePriorityChange = async (lead: LeadRecordItem, priority: string) => {
    if (!lead.id) return;
    try {
      await api.updateLeadRescue(lead.id, { priority });
      setRescueList((prev) => prev.map((l) => (l.id === lead.id ? { ...l, priority: priority as 'high' | 'medium' | 'low' } : l)));
      notify('success', `Priority updated to ${priority}.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Priority update failed.');
    }
  };

  const handleCreateTask = async (lead: LeadRecordItem) => {
    if (!lead.id) return;
    try {
      const res = await api.createLeadTask(lead.id, { priority: lead.priority || 'high' });
      notify('success', `Follow-up task created: "${res.title}".`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create follow-up task.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Lead Rescue</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Identifies missed opportunities, overdue follow-ups, and unengaged high-intent leads in{' '}
          <span className="font-medium">{activeDataset.name}</span>.
        </p>
      </div>

      {loading && <LoadingState message="Scanning pipeline for missed opportunities..." />}

      {!loading && !applicable && (
        <EmptyState
          title="Lead Rescue Not Applicable"
          description={reason}
          icon={<LifeBuoy className="w-5 h-5" />}
        />
      )}

      {!loading && applicable && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Total Scored Leads" value={String(allLeadsCount)} accent="slate" />
            <MetricCard label="Rescue Candidates" value={String(rescueList.length)} accent="rose" />
            <MetricCard label="High Priority" value={String(rescueList.filter((l) => l.priority === 'high').length)} accent="amber" />
            <MetricCard label="Contacted in Rescue" value={String(rescueList.filter((l) => l.rescue_status === 'contacted').length)} accent="emerald" />
          </div>

          <ModuleAIAssistant
            module="lead_rescue"
            title="AI Lead Rescue Assistant"
            subtitle="Ask which leads to prioritize first, why they are urgent, or request follow-up strategies."
            datasetId={activeDataset.id}
            suggestedPrompts={[
              'Which leads should I contact first?',
              'Which customers are at risk of being lost?',
              'Why are these leads classified as high priority?',
              'Recommend the next action for the top rescue leads.',
            ]}
          />

          <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            <span>
              <strong>Approval Control:</strong> Lead Rescue prepares personalized drafts and follow-up tasks for human review. External messages are never sent automatically without approval and provider configuration.
            </span>
          </div>

          {rescueList.length === 0 ? (
            <EmptyState
              title="No Missed Opportunities Flagged"
              description="All eligible leads in this dataset are up to date, converted, or excluded."
              icon={<LifeBuoy className="w-5 h-5" />}
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {rescueList.map((lead) => (
                <Card key={lead.id || lead.external_lead_id} className="p-4 space-y-3 border-l-4 border-l-rose-500">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-slate-900">{lead.lead_name}</h3>
                        <Badge variant={lead.tier === 'Hot' ? 'rose' : 'amber'}>
                          {lead.tier} ({lead.score})
                        </Badge>
                        {lead.rescue_status && lead.rescue_status !== 'pending' && (
                          <Badge variant="indigo">{lead.rescue_status}</Badge>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5">
                        {lead.company_name ? `${lead.company_name} · ` : ''}{lead.source} · Stage: {lead.status}
                      </p>
                      <p className="text-[11px] text-slate-500 mt-0.5">
                        Email: {lead.email || '—'} · Mobile: {lead.phone || '—'} · Follow-up: {lead.follow_up_date || 'Not scheduled'}
                      </p>
                      {lead.last_interaction && (
                        <p className="text-[11px] text-slate-600 mt-0.5">
                          Last interaction: <span className="font-medium">{lead.last_interaction}</span>
                        </p>
                      )}
                    </div>
                    <div className="text-right space-y-1">
                      {lead.budget !== null && (
                        <span className="block text-xs font-semibold text-slate-800 tabular-nums">
                          {formatCurrency(lead.budget, activeWorkspace?.currency)}
                        </span>
                      )}
                      <select
                        value={lead.priority || 'medium'}
                        onChange={(e) => handlePriorityChange(lead, e.target.value)}
                        className="px-2 py-0.5 text-[11px] border border-slate-300 rounded bg-white"
                        aria-label="Lead priority"
                      >
                        <option value="high">High Priority</option>
                        <option value="medium">Medium Priority</option>
                        <option value="low">Low Priority</option>
                      </select>
                    </div>
                  </div>

                  <div className="text-xs text-rose-900 bg-rose-50 border border-rose-200 rounded-lg p-2.5 space-y-1">
                    <p><strong>Rescue Reason:</strong> {lead.rescue_reason}</p>
                    {lead.recommended_action && (
                      <p className="text-slate-700"><strong>Recommended Next Action:</strong> {lead.recommended_action}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    <button
                      onClick={() => handleDraft(lead, 'email')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
                    >
                      <Mail className="w-3.5 h-3.5" /> Draft Email
                    </button>
                    <button
                      onClick={() => handleDraft(lead, 'whatsapp')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-medium"
                    >
                      <MessageSquare className="w-3.5 h-3.5" /> Draft WhatsApp
                    </button>
                    <button
                      onClick={() => handleCreateTask(lead)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 text-xs font-medium"
                    >
                      <ClipboardList className="w-3.5 h-3.5" /> Create Task
                    </button>
                    <button
                      onClick={() => handleStatusUpdate(lead, 'contacted')}
                      className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 text-xs"
                    >
                      Mark Contacted
                    </button>
                    <button
                      onClick={() => handleStatusUpdate(lead, 'converted')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs"
                    >
                      <CheckCircle2 className="w-3 h-3" /> Converted
                    </button>
                    <button
                      onClick={() => handleStatusUpdate(lead, 'not_interested')}
                      className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-100 text-xs"
                    >
                      Not Interested
                    </button>
                    <button
                      onClick={() => handleStatusUpdate(lead, 'excluded')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-rose-200 text-rose-600 hover:bg-rose-50 text-xs"
                    >
                      <XCircle className="w-3 h-3" /> Exclude
                    </button>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </>
      )}

      {draftModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">
                {draftModal.channel === 'whatsapp' ? 'WhatsApp' : 'Email'} Follow-Up Draft for {draftModal.lead.lead_name}
              </h3>
              <Badge variant="amber">Review Required</Badge>
            </div>
            <div className="space-y-2 text-xs">
              {draftModal.channel !== 'whatsapp' && (
                <p className="font-semibold text-slate-700">Subject: {draftModal.subject}</p>
              )}
              <textarea
                rows={7}
                readOnly
                value={draftModal.body}
                className="w-full p-3 rounded-lg bg-slate-50 border border-slate-200 text-slate-800 font-sans"
              />
              <p className="text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">
                {draftModal.approval_notice}
              </p>
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => {
                  const txt = draftModal.channel === 'whatsapp' ? draftModal.body : `Subject: ${draftModal.subject}\n\n${draftModal.body}`;
                  navigator.clipboard?.writeText(txt);
                  notify('success', 'Draft copied to clipboard.');
                }}
                className="px-3.5 py-2 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
              >
                Copy Draft
              </button>
              <button
                onClick={() => setDraftModal(null)}
                className="px-3.5 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
