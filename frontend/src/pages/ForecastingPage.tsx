import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Play, TrendingUp } from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, LoadingState, NoDatasetNotice } from '../components/ui/Common';
import { ModuleAIAssistant } from '../components/ai/ModuleAIAssistant';
import { ForecastResult } from '../types';

export function ForecastingPage() {
  const { activeDataset, notify } = useApp();
  const [eligibility, setEligibility] = useState<{
    eligible: boolean;
    reason: string;
    date_columns: string[];
    target_metrics: { column_name: string; mapped_metric: string | null; label: string }[];
    detected_frequency: string | null;
    observation_count: number;
  } | null>(null);
  const [targetMetric, setTargetMetric] = useState('');
  const [dateColumn, setDateColumn] = useState('');
  const [horizonDays, setHorizonDays] = useState(30);
  const [customHorizon, setCustomHorizon] = useState(45);
  const [useCustom, setUseCustom] = useState(false);

  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<ForecastResult | null>(null);
  const [history, setHistory] = useState<ForecastResult[]>([]);

  useEffect(() => {
    if (!activeDataset) return;
    setLoading(true);
    setResult(null);
    Promise.all([
      api.getForecastEligibility(activeDataset.id),
      api.getForecastHistory(activeDataset.id),
    ])
      .then(([elig, hist]) => {
        setEligibility(elig);
        setDateColumn(elig.date_columns[0] || '');
        setTargetMetric(elig.target_metrics[0]?.column_name || '');
        setHistory(hist);
        if (hist.length > 0) setResult(hist[0]);
      })
      .catch((err) => notify('error', err.message))
      .finally(() => setLoading(false));
  }, [activeDataset, notify]);

  if (!activeDataset) return <NoDatasetNotice feature="Predictive Forecasting Center" />;

  const handleRunForecast = async () => {
    if (!targetMetric) return;
    setRunning(true);
    try {
      const h = useCustom ? customHorizon : horizonDays;
      const res = await api.runForecast({
        dataset_id: activeDataset.id,
        target_metric: targetMetric,
        date_column: dateColumn || undefined,
        horizon_days: h,
      });
      setResult(res);
      const hist = await api.getForecastHistory(activeDataset.id);
      setHistory(hist);
      notify('success', `Forecast generated using ${res.best_model}.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Forecasting failed.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Predictive Forecasting Center</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Chronological train/test backtesting across statistical time-series models with confidence intervals and honest safeguards.
        </p>
      </div>

      {loading && <LoadingState message="Checking time-series eligibility..." />}

      {eligibility && !loading && (
        <>
          <Card className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-start gap-2.5">
                {eligibility.eligible ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 mt-0.5" />
                ) : (
                  <AlertCircle className="w-5 h-5 text-amber-600 mt-0.5" />
                )}
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    {eligibility.eligible ? 'Time-Series Forecasting Available' : 'Forecasting Unavailable for This Dataset'}
                  </h2>
                  <p className="text-xs text-slate-600 mt-0.5">{eligibility.reason}</p>
                </div>
              </div>
              {eligibility.detected_frequency && (
                <Badge variant="indigo">
                  {eligibility.detected_frequency} · {eligibility.observation_count} periods
                </Badge>
              )}
            </div>

            {eligibility.eligible && (
              <div className="mt-4 pt-4 border-t border-slate-200 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Target Metric</label>
                  <select
                    value={targetMetric}
                    onChange={(e) => setTargetMetric(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                  >
                    {eligibility.target_metrics.map((m) => (
                      <option key={m.column_name} value={m.column_name}>
                        {m.column_name} {m.mapped_metric ? `(${m.mapped_metric})` : ''}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Date Column</label>
                  <select
                    value={dateColumn}
                    onChange={(e) => setDateColumn(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                  >
                    {eligibility.date_columns.map((dc) => (
                      <option key={dc} value={dc}>
                        {dc}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Forecast Horizon</label>
                  <div className="flex gap-2">
                    <select
                      value={useCustom ? 'custom' : String(horizonDays)}
                      onChange={(e) => {
                        if (e.target.value === 'custom') setUseCustom(true);
                        else {
                          setUseCustom(false);
                          setHorizonDays(Number(e.target.value));
                        }
                      }}
                      className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                    >
                      <option value="7">7 days</option>
                      <option value="30">30 days</option>
                      <option value="60">60 days</option>
                      <option value="90">90 days</option>
                      <option value="custom">Custom days</option>
                    </select>
                    {useCustom && (
                      <input
                        type="number"
                        min={1}
                        max={365}
                        value={customHorizon}
                        onChange={(e) => setCustomHorizon(Number(e.target.value))}
                        className="w-20 px-2.5 py-2 text-sm border border-slate-300 rounded-lg"
                      />
                    )}
                  </div>
                </div>
                <button
                  onClick={handleRunForecast}
                  disabled={running}
                  className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium transition disabled:opacity-50"
                >
                  <Play className="w-4 h-4" />
                  {running ? 'Backtesting & Forecasting...' : 'Run Forecast'}
                </button>
              </div>
            )}
          </Card>

          {result && (
            <>
              <Card className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                      <TrendingUp className="w-4 h-4 text-indigo-600" />
                      Actual vs Predicted: {result.target_metric} ({result.horizon_days}d horizon)
                    </h2>
                    <p className="text-xs text-slate-500 mt-0.5">{result.eligibility_notes}</p>
                  </div>
                  <Badge variant="emerald">Best Model: {result.best_model}</Badge>
                </div>

                <div className="h-80 mt-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={result.forecast_points}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Area
                        type="monotone"
                        dataKey="upper"
                        name="Upper Interval"
                        stroke="none"
                        fill="#C7D2FE"
                        fillOpacity={0.45}
                      />
                      <Area
                        type="monotone"
                        dataKey="lower"
                        name="Lower Interval"
                        stroke="none"
                        fill="#FFFFFF"
                        fillOpacity={1}
                      />
                      <Line type="monotone" dataKey="actual" name="Historical Actual" stroke="#0F172A" strokeWidth={2} dot={false} />
                      <Line
                        type="monotone"
                        dataKey="predicted"
                        name="Forecast Predicted"
                        stroke="#4F46E5"
                        strokeWidth={2.5}
                        strokeDasharray="5 5"
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>

                <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5">
                    <p className="font-semibold text-slate-900">Plain-English Forecast Explanation</p>
                    <p className="text-slate-700 leading-relaxed">{result.explanation}</p>
                  </div>
                  <div className="p-4 rounded-lg bg-indigo-50/70 border border-indigo-200 text-xs space-y-1.5">
                    <p className="font-semibold text-indigo-900">Recommended Marketing Actions</p>
                    <ul className="list-disc list-inside text-indigo-800 space-y-1">
                      {result.recommendations.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </Card>

              <ModuleAIAssistant
                module="forecasting"
                title="AI Forecasting Advisor"
                subtitle="Ask about target metrics, model accuracy (MAE/RMSE/MAPE), prediction intervals, or next marketing actions."
                datasetId={activeDataset.id}
                suggestedPrompts={[
                  'What should I forecast in this dataset?',
                  'Why is my forecasted metric trending this way?',
                  'How accurate is the selected forecasting model?',
                  'What marketing actions should I take based on this forecast?',
                ]}
              />

              <Card className="p-5 overflow-x-auto">
                <h2 className="text-sm font-semibold text-slate-900 mb-3">
                  Model Evaluation Comparison (Chronological Holdout)
                </h2>
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                    <tr>
                      <th className="py-2 px-3">Model</th>
                      <th className="py-2 px-3">MAE</th>
                      <th className="py-2 px-3">RMSE</th>
                      <th className="py-2 px-3">MAPE (%)</th>
                      <th className="py-2 px-3">Status / Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums">
                    {result.model_comparisons.map((m) => (
                      <tr key={m.model_name} className={m.is_best ? 'bg-emerald-50/60 font-medium' : ''}>
                        <td className="py-2 px-3 text-slate-900">
                          {m.model_name} {m.is_best && <Badge variant="emerald">Selected</Badge>}
                        </td>
                        <td className="py-2 px-3">{m.mae !== null ? m.mae.toLocaleString() : '—'}</td>
                        <td className="py-2 px-3">{m.rmse !== null ? m.rmse.toLocaleString() : '—'}</td>
                        <td className="py-2 px-3">{m.mape !== null ? `${m.mape}%` : '—'}</td>
                        <td className="py-2 px-3 text-slate-600">{m.notes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </>
          )}

          {history.length > 1 && (
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-2">Saved Forecast Runs ({history.length})</h2>
              <div className="flex flex-wrap gap-2">
                {history.map((h) => (
                  <button
                    key={h.id}
                    onClick={() => setResult(h)}
                    className={`px-3 py-1.5 rounded-lg border text-xs ${
                      result?.id === h.id
                        ? 'bg-indigo-50 border-indigo-400 text-indigo-900 font-medium'
                        : 'bg-slate-50 border-slate-200 text-slate-700'
                    }`}
                  >
                    {h.target_metric} · {h.horizon_days}d ({h.best_model})
                  </button>
                ))}
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
