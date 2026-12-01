import React, { useCallback, useEffect, useState } from 'react';
import { Sliders, UserCheck } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, EmptyState, LoadingState, MetricCard, NoDatasetNotice } from '../components/ui/Common';
import { LeadRecordItem } from '../types';
import { formatCurrency } from '../utils/formatters';

export function LeadIntelligencePage() {
  const { activeDataset, activeWorkspace, notify } = useApp();
  const [hotThreshold, setHotThreshold] = useState(75);
  const [warmThreshold, setWarmThreshold] = useState(45);
  const [tierFilter, setTierFilter] = useState<'ALL' | 'Hot' | 'Warm' | 'Cold'>('ALL');
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<{
    applicable: boolean;
    reason: string;
    scoring_method: string;
    scoring_notes?: string;
    summary: Record<string, number>;
    source_analysis: Record<string, unknown>[];
    leads: LeadRecordItem[];
  } | null>(null);

  const runAnalysis = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    try {
      const res = await api.analyzeLeads({
        dataset_id: activeDataset.id,
        hot_threshold: hotThreshold,
        warm_threshold: warmThreshold,
      });
      setData(res);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Lead analysis failed.');
    } finally {
      setLoading(false);
    }
  }, [activeDataset, hotThreshold, warmThreshold, notify]);

  useEffect(() => {
    if (activeDataset) runAnalysis();
  }, [activeDataset, runAnalysis]);

  if (!activeDataset) return <NoDatasetNotice feature="Lead Intelligence" />;

  const filteredLeads = data?.leads.filter((l) => tierFilter === 'ALL' || l.tier === tierFilter) || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Predictive Lead Intelligence</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Explainable lead scoring, source quality, and conversion probability for <span className="font-medium">{activeDataset.name}</span>.
          </p>
        </div>
        {data?.applicable && (
          <Badge variant={data.scoring_method === 'ml_logistic' ? 'emerald' : 'indigo'}>
            Method: {data.scoring_method === 'ml_logistic' ? 'ML Logistic Regression + Rules' : 'Transparent Rule-Based Scoring'}
          </Badge>
        )}
      </div>

      {loading && <LoadingState message="Scoring leads and evaluating source quality..." />}

      {data && !loading && !data.applicable && (
        <EmptyState
          title="Lead Scoring Not Applicable for This Dataset"
          description={data.reason}
          icon={<UserCheck className="w-5 h-5" />}
        />
      )}

      {data && !loading && data.applicable && (
        <>
          <Card className="p-4 flex flex-wrap items-end justify-between gap-4">
            <div className="flex flex-wrap items-end gap-4">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 self-center">
                <Sliders className="w-4 h-4 text-indigo-600" /> Thresholds
              </div>
              <div>
                <label className="block text-[11px] text-slate-500 mb-1">Hot Score &ge;</label>
                <input
                  type="number"
                  min={50}
                  max={95}
                  value={hotThreshold}
                  onChange={(e) => setHotThreshold(Number(e.target.value))}
                  className="w-20 px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-500 mb-1">Warm Score &ge;</label>
                <input
                  type="number"
                  min={20}
                  max={74}
                  value={warmThreshold}
                  onChange={(e) => setWarmThreshold(Number(e.target.value))}
                  className="w-20 px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
                />
              </div>
              <button
                onClick={runAnalysis}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
              >
                Re-score
              </button>
            </div>
            <p className="text-xs text-slate-500">{data.scoring_notes}</p>
          </Card>

          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <MetricCard label="Total Leads" value={String(data.summary.total_leads)} accent="slate" />
            <MetricCard label="Hot Leads" value={String(data.summary.hot_count)} accent="rose" />
            <MetricCard label="Warm Leads" value={String(data.summary.warm_count)} accent="amber" />
            <MetricCard label="Cold Leads" value={String(data.summary.cold_count)} accent="indigo" />
            <MetricCard label="Overdue Follow-ups" value={String(data.summary.overdue_followups)} accent="rose" />
          </div>

          {/* Source Analysis */}
          {data.source_analysis.length > 0 && (
            <Card className="p-5 overflow-x-auto">
              <h2 className="text-sm font-semibold text-slate-900 mb-3">Lead Source Performance</h2>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                  <tr>
                    <th className="py-2 px-3">Source</th>
                    <th className="py-2 px-3">Total Leads</th>
                    <th className="py-2 px-3">Hot Leads</th>
                    <th className="py-2 px-3">Avg Score</th>
                    <th className="py-2 px-3">Conversion Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {data.source_analysis.map((s, idx) => (
                    <tr key={idx}>
                      <td className="py-2 px-3 font-medium text-slate-900">{String(s.source)}</td>
                      <td className="py-2 px-3">{String(s.total_leads)}</td>
                      <td className="py-2 px-3">{String(s.hot_leads)}</td>
                      <td className="py-2 px-3 font-semibold">{String(s.avg_score)}</td>
                      <td className="py-2 px-3">
                        {s.conversion_rate_pct !== null && s.conversion_rate_pct !== undefined ? `${s.conversion_rate_pct}%` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}

          {/* Lead Table with Explainable Reasons */}
          <Card className="p-5 overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="text-sm font-semibold text-slate-900">Prioritized Leads ({filteredLeads.length})</h2>
              <div className="flex gap-1.5">
                {(['ALL', 'Hot', 'Warm', 'Cold'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTierFilter(t)}
                    className={`px-2.5 py-1 rounded-md text-xs font-medium border ${
                      tierFilter === t
                        ? 'bg-slate-900 text-white border-slate-900'
                        : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
            <div className="overflow-x-auto max-h-[460px]">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-y border-slate-200 text-slate-600 sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Lead</th>
                    <th className="py-2 px-3">Tier</th>
                    <th className="py-2 px-3">Score</th>
                    <th className="py-2 px-3">Conv. Prob</th>
                    <th className="py-2 px-3">Source / Status</th>
                    <th className="py-2 px-3">Budget</th>
                    <th className="py-2 px-3">Why This Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredLeads.slice(0, 100).map((l, idx) => (
                    <tr key={idx} className="hover:bg-slate-50">
                      <td className="py-2.5 px-3">
                        <p className="font-medium text-slate-900">{l.lead_name}</p>
                        <p className="text-[11px] text-slate-500">{l.external_lead_id}</p>
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge variant={l.tier === 'Hot' ? 'rose' : l.tier === 'Warm' ? 'amber' : 'slate'}>
                          {l.tier}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 font-semibold tabular-nums">{l.score}</td>
                      <td className="py-2.5 px-3 tabular-nums">
                        {l.conversion_probability !== null ? `${l.conversion_probability}%` : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="block text-slate-800">{l.source}</span>
                        <span className="text-[11px] text-slate-500">{l.status}</span>
                      </td>
                      <td className="py-2.5 px-3 tabular-nums">
                        {l.budget !== null ? formatCurrency(l.budget, activeWorkspace?.currency) : '—'}
                      </td>
                      <td className="py-2.5 px-3 text-slate-600 max-w-xs">
                        {l.score_reasons.slice(0, 3).join(' · ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
