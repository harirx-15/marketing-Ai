import React, { useEffect, useState } from 'react';
import { AlertTriangle, Award, Megaphone } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, EmptyState, LoadingState, NoDatasetNotice } from '../components/ui/Common';
import { ModuleAIAssistant } from '../components/ai/ModuleAIAssistant';
import { formatCurrency } from '../utils/formatters';

export function CampaignIntelligencePage() {
  const { activeDataset, activeWorkspace, notify } = useApp();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<{
    applicable: boolean;
    reason?: string;
    currency?: string;
    campaigns: Record<string, unknown>[];
    channels: Record<string, unknown>[];
    top_performers: Record<string, unknown>[];
    underperformers: Record<string, unknown>[];
    recommendations: string[];
  } | null>(null);

  useEffect(() => {
    if (!activeDataset) return;
    setLoading(true);
    api
      .analyzeCampaigns(activeDataset.id)
      .then(setData)
      .catch((err) => notify('error', err.message))
      .finally(() => setLoading(false));
  }, [activeDataset, notify]);

  if (!activeDataset) return <NoDatasetNotice feature="Campaign Intelligence" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Campaign Intelligence</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Campaign efficiency, ROAS, budget share, and underperforming campaign detection for <span className="font-medium">{activeDataset.name}</span>.
        </p>
      </div>

      {loading && <LoadingState message="Analyzing campaign efficiency..." />}

      {data && !loading && !data.applicable && (
        <EmptyState
          title="Campaign Intelligence Not Applicable"
          description={data.reason || 'Upload or map a campaign/channel column to enable campaign analysis.'}
          icon={<Megaphone className="w-5 h-5" />}
        />
      )}

      {data && !loading && data.applicable && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2 mb-3">
                <Award className="w-4 h-4 text-emerald-600" /> Top Performers
              </h2>
              <div className="space-y-2">
                {data.top_performers.map((c, idx) => (
                  <div key={idx} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-emerald-50/70 border border-emerald-200">
                    <span className="font-semibold text-slate-900">{String(c.name)}</span>
                    <div className="flex gap-3 tabular-nums">
                      {'roas' in c && <Badge variant="emerald">{String(c.roas)}x ROAS</Badge>}
                      {'revenue' in c && <span>Rev: {formatCurrency(Number(c.revenue), data.currency)}</span>}
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2 mb-3">
                <AlertTriangle className="w-4 h-4 text-rose-600" /> Underperforming Campaigns
              </h2>
              {data.underperformers.length === 0 ? (
                <p className="text-xs text-slate-500">No high-spend low-return campaigns flagged under current thresholds.</p>
              ) : (
                <div className="space-y-2">
                  {data.underperformers.map((c, idx) => (
                    <div key={idx} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-rose-50 border border-rose-200">
                      <span className="font-semibold text-rose-950">{String(c.name)}</span>
                      <div className="flex gap-3 tabular-nums text-rose-800">
                        {'roas' in c && <Badge variant="rose">{String(c.roas)}x ROAS</Badge>}
                        {'spend' in c && <span>Spend: {formatCurrency(Number(c.spend), data.currency)}</span>}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          {data.campaigns.length > 0 && (
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-4">Spend vs Revenue by Campaign</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.campaigns.slice(0, 10)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="spend" name="Spend" fill="#94A3B8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="revenue" name="Revenue" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}

          <Card className="p-5 overflow-x-auto">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Campaign Efficiency Breakdown</h2>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                <tr>
                  <th className="py-2 px-3">Campaign</th>
                  <th className="py-2 px-3">Spend</th>
                  <th className="py-2 px-3">Budget Share</th>
                  <th className="py-2 px-3">Conversions</th>
                  <th className="py-2 px-3">CPA</th>
                  <th className="py-2 px-3">Revenue</th>
                  <th className="py-2 px-3">ROAS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {data.campaigns.map((c, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    <td className="py-2 px-3 font-medium text-slate-900">{String(c.name)}</td>
                    <td className="py-2 px-3">{c.spend !== undefined ? formatCurrency(Number(c.spend), data.currency) : '—'}</td>
                    <td className="py-2 px-3">{c.budget_share_pct !== undefined && c.budget_share_pct !== null ? `${c.budget_share_pct}%` : '—'}</td>
                    <td className="py-2 px-3">{c.conversions !== undefined ? String(c.conversions) : '—'}</td>
                    <td className="py-2 px-3">{c.cpa !== undefined ? formatCurrency(Number(c.cpa), data.currency) : '—'}</td>
                    <td className="py-2 px-3">{c.revenue !== undefined ? formatCurrency(Number(c.revenue), data.currency) : '—'}</td>
                    <td className="py-2 px-3 font-semibold">{c.roas !== undefined ? `${c.roas}x` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="p-5 bg-indigo-50/50 border-indigo-200">
            <h2 className="text-sm font-semibold text-indigo-950 mb-2">Data-Backed Campaign Recommendations</h2>
            <ul className="text-xs text-indigo-900 space-y-1 list-disc list-inside">
              {data.recommendations.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </Card>

          <ModuleAIAssistant
            module="campaigns"
            title="AI Campaign Optimization Assistant"
            subtitle="Compare campaign ROAS, CPC, and conversion efficiency, or create an optimization task."
            datasetId={activeDataset.id}
            suggestedPrompts={[
              'Which campaign should receive more budget?',
              'Which campaigns are wasting spend without enough conversions?',
              'How can I improve conversion performance across channels?',
              'Which campaigns require further investigation or A/B testing?',
            ]}
            renderAction={(res) =>
              res.proposed_task && activeWorkspace ? (
                <div className="pt-1">
                  <button
                    onClick={async () => {
                      await api.createCampaignTask({
                        workspace_id: activeWorkspace.id,
                        title: res.proposed_task!.title,
                        description: res.proposed_task!.description,
                        priority: res.proposed_task!.priority || 'high',
                      });
                      notify('success', `Optimization task created: "${res.proposed_task!.title}"`);
                    }}
                    className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
                  >
                    Create Optimization Task: {res.proposed_task.title}
                  </button>
                </div>
              ) : null
            }
          />
        </>
      )}
    </div>
  );
}
