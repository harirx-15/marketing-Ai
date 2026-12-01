import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  Filter,
  Info,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, LoadingState, MetricCard, NoDatasetNotice } from '../components/ui/Common';
import { AnalyticsResponse } from '../types';
import { formatMetricValue } from '../utils/formatters';

export function AnalyticsPage() {
  const { activeDataset, notify } = useApp();
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [filters, setFilters] = useState<Record<string, string>>({});

  const fetchAnalytics = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    try {
      const res = await api.runAnalytics(activeDataset.id, {
        date_from: dateFrom || null,
        date_to: dateTo || null,
        filters,
        use_cleaned: true,
      });
      setData(res);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Analytics failed.');
    } finally {
      setLoading(false);
    }
  }, [activeDataset, dateFrom, dateTo, filters, notify]);

  useEffect(() => {
    setDateFrom('');
    setDateTo('');
    setFilters({});
  }, [activeDataset?.id]);

  useEffect(() => {
    if (activeDataset) fetchAnalytics();
  }, [activeDataset, fetchAnalytics]);

  if (!activeDataset) return <NoDatasetNotice feature="Marketing Analytics" />;

  const trendKeys = data?.trends?.[0]
    ? Object.keys(data.trends[0]).filter((k) => k !== 'date').slice(0, 3)
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900">Marketing Analytics</h1>
            {activeDataset.is_demo && <Badge variant="amber">DEMO DATA</Badge>}
          </div>
          <p className="text-sm text-slate-600 mt-0.5">
            Adaptive analytics for <span className="font-medium text-slate-800">{activeDataset.name}</span>. Metrics are computed strictly from mapped columns.
          </p>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 mr-2 self-center">
            <Filter className="w-4 h-4 text-indigo-600" /> Filters
          </div>
          <div>
            <label className="block text-[11px] text-slate-500 mb-1">From Date</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-[11px] text-slate-500 mb-1">To Date</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
            />
          </div>
          {data &&
            Object.entries(data.available_filters).slice(0, 4).map(([col, vals]) => (
              <div key={col}>
                <label className="block text-[11px] text-slate-500 mb-1">{col}</label>
                <select
                  value={filters[col] || 'ALL'}
                  onChange={(e) => setFilters({ ...filters, [col]: e.target.value })}
                  className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white max-w-[160px]"
                >
                  <option value="ALL">All</option>
                  {vals.map((v) => (
                    <option key={v} value={v}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          <button
            onClick={() => {
              setDateFrom('');
              setDateTo('');
              setFilters({});
            }}
            className="px-3 py-1.5 text-xs font-medium text-slate-600 border border-slate-300 rounded-lg hover:bg-slate-50"
          >
            Reset
          </button>
        </div>
      </Card>

      {loading && <LoadingState message="Calculating marketing KPIs and statistical trends..." />}

      {data && !loading && (
        <>
          {/* Supported KPIs */}
          {data.kpis.length > 0 && (
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
              {data.kpis.map((kpi) => (
                <MetricCard
                  key={kpi.key}
                  label={kpi.label}
                  value={formatMetricValue(kpi.value, kpi.format, data.currency)}
                  accent={kpi.key.includes('roas') || kpi.key.includes('revenue') ? 'emerald' : 'indigo'}
                />
              ))}
            </div>
          )}

          {/* Evidence-Backed Insights */}
          {data.insights.length > 0 && (
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-3 flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-indigo-600" /> Evidence-Backed Analytical Insights
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {data.insights.map((ins, i) => (
                  <div
                    key={i}
                    className={`p-3.5 rounded-lg border text-xs space-y-1 ${
                      ins.type === 'warning'
                        ? 'bg-amber-50/70 border-amber-200'
                        : ins.type === 'positive'
                        ? 'bg-emerald-50/70 border-emerald-200'
                        : 'bg-slate-50 border-slate-200'
                    }`}
                  >
                    <p className="font-semibold text-slate-900">{ins.title}</p>
                    <p className="text-slate-700">
                      <span className="font-medium">Evidence:</span> {ins.evidence}
                    </p>
                    <p className="text-indigo-700">
                      <span className="font-medium">Action:</span> {ins.recommendation}
                    </p>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Performance Trend Chart */}
          {data.trends.length > 0 && trendKeys.length > 0 && (
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-4">Performance Trend Over Time</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    {trendKeys.map((key, idx) => (
                      <Line
                        key={key}
                        type="monotone"
                        dataKey={key}
                        stroke={['#4F46E5', '#10B981', '#F59E0B'][idx]}
                        strokeWidth={2}
                        dot={false}
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}

          {/* Channel / Campaign Charts & Funnel */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {data.channel_comparison.length > 0 && (
              <Card className="p-5">
                <h2 className="text-sm font-semibold text-slate-900 mb-4">Channel / Category Comparison</h2>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.channel_comparison.slice(0, 8)}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      {'revenue' in data.channel_comparison[0] && <Bar dataKey="revenue" fill="#4F46E5" radius={[4, 4, 0, 0]} />}
                      {'spend' in data.channel_comparison[0] && <Bar dataKey="spend" fill="#94A3B8" radius={[4, 4, 0, 0]} />}
                      {!('revenue' in data.channel_comparison[0]) && 'records' in data.channel_comparison[0] && (
                        <Bar dataKey="records" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                      )}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            )}

            {data.funnel.length > 0 && (
              <Card className="p-5">
                <h2 className="text-sm font-semibold text-slate-900 mb-4">Conversion Funnel</h2>
                <div className="space-y-3">
                  {data.funnel.map((stage) => (
                    <div key={stage.stage} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="font-medium text-slate-800">{stage.stage}</span>
                        <span className="text-slate-600 tabular-nums">
                          {stage.value.toLocaleString()} ({stage.pct_of_top}% of top
                          {stage.step_rate_pct !== undefined ? ` · ${stage.step_rate_pct}% step` : ''})
                        </span>
                      </div>
                      <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-indigo-600 rounded-full"
                          style={{ width: `${Math.max(4, stage.pct_of_top)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>

          {/* Period-over-period & Anomalies */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {data.period_comparison && (
              <Card className="p-5">
                <h2 className="text-sm font-semibold text-slate-900 mb-1">Period-over-Period Comparison</h2>
                <p className="text-xs text-slate-500 mb-3">
                  {data.period_comparison.current_range} vs {data.period_comparison.previous_range}
                </p>
                <div className="space-y-2">
                  {Object.entries(data.period_comparison.metrics).map(([metric, vals]) => (
                    <div key={metric} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-slate-50">
                      <span className="font-medium capitalize text-slate-800">{metric}</span>
                      <div className="flex items-center gap-3 tabular-nums">
                        <span className="text-slate-500">
                          {vals.previous_period.toLocaleString()} → {vals.current_period.toLocaleString()}
                        </span>
                        {vals.change_pct !== null && (
                          <span
                            className={`inline-flex items-center gap-0.5 font-semibold ${
                              vals.change_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'
                            }`}
                          >
                            {vals.change_pct >= 0 ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                            {vals.change_pct > 0 ? '+' : ''}
                            {vals.change_pct}%
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            )}

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-3 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600" /> Anomaly &amp; Correlation Signals
              </h2>
              {data.anomalies.length > 0 ? (
                <ul className="space-y-2 text-xs mb-4">
                  {data.anomalies.slice(0, 5).map((a, idx) => (
                    <li key={idx} className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
                      {a.description}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-500 mb-4">No extreme statistical anomalies detected.</p>
              )}

              {data.correlations.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-slate-700 mb-2">Top Numeric Correlations</p>
                  <div className="space-y-1.5">
                    {data.correlations.slice(0, 4).map((c, idx) => (
                      <div key={idx} className="flex justify-between text-xs text-slate-700">
                        <span>
                          {c.metric_a} ↔ {c.metric_b}
                        </span>
                        <span className="font-semibold tabular-nums">
                          r = {c.correlation} ({c.strength})
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          </div>

          {/* General Numeric Profile & Unavailable Metrics Explanation */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {data.general_summary.numeric_columns && data.general_summary.numeric_columns.length > 0 && (
              <Card className="p-5 overflow-x-auto">
                <h2 className="text-sm font-semibold text-slate-900 mb-3">General Numeric Profiling</h2>
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                    <tr>
                      <th className="py-2 px-2">Column</th>
                      <th className="py-2 px-2">Sum</th>
                      <th className="py-2 px-2">Mean</th>
                      <th className="py-2 px-2">Median</th>
                      <th className="py-2 px-2">Range</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums">
                    {data.general_summary.numeric_columns.map((nc) => (
                      <tr key={nc.column}>
                        <td className="py-2 px-2 font-medium text-slate-800">{nc.column}</td>
                        <td className="py-2 px-2">{nc.sum.toLocaleString()}</td>
                        <td className="py-2 px-2">{nc.mean.toLocaleString()}</td>
                        <td className="py-2 px-2">{nc.median.toLocaleString()}</td>
                        <td className="py-2 px-2">
                          {nc.min.toLocaleString()} – {nc.max.toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}

            {data.unavailable_metrics.length > 0 && (
              <Card className="p-5">
                <h2 className="text-sm font-semibold text-slate-900 mb-2 flex items-center gap-2">
                  <Info className="w-4 h-4 text-slate-500" /> Metrics Not Calculated (Missing Required Columns)
                </h2>
                <p className="text-xs text-slate-500 mb-3">
                  MarketingFlow AI never fabricates unsupported KPIs. Map missing columns in Universal Data Lab if available.
                </p>
                <div className="space-y-1.5 text-xs">
                  {data.unavailable_metrics.map((u, idx) => (
                    <div key={idx} className="flex justify-between gap-2 py-1 border-b border-slate-100">
                      <span className="font-medium text-slate-700">{u.metric}</span>
                      <span className="text-slate-500 text-right">{u.reason}</span>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>
        </>
      )}
    </div>
  );
}
