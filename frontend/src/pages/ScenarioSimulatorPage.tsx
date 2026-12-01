import React, { useCallback, useEffect, useState } from 'react';
import { Calculator, Info, Save, Trash2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card } from '../components/ui/Common';
import { formatCurrency } from '../utils/formatters';

interface SimInputs {
  monthly_spend: number;
  cost_per_lead: number;
  conversion_rate_pct: number;
  average_order_value: number;
  follow_up_capacity: number;
}

const DEFAULT_BASE: SimInputs = {
  monthly_spend: 100000,
  cost_per_lead: 200,
  conversion_rate_pct: 5,
  average_order_value: 12000,
  follow_up_capacity: 600,
};

const DEFAULT_ADJUSTED: SimInputs = {
  monthly_spend: 140000,
  cost_per_lead: 190,
  conversion_rate_pct: 6,
  average_order_value: 12500,
  follow_up_capacity: 800,
};

export function ScenarioSimulatorPage() {
  const { activeWorkspace, notify } = useApp();
  const currency = activeWorkspace?.currency || 'INR';

  const [scenarioName, setScenarioName] = useState('Q4 Growth Scenario');
  const [baseInputs, setBaseInputs] = useState<SimInputs>(DEFAULT_BASE);
  const [adjInputs, setAdjInputs] = useState<SimInputs>(DEFAULT_ADJUSTED);
  const [result, setResult] = useState<{
    simulation_disclaimer: string;
    base_outputs: Record<string, unknown>;
    adjusted_outputs: Record<string, unknown>;
    deltas: Record<string, number>;
  } | null>(null);
  const [savedList, setSavedList] = useState<Record<string, unknown>[]>([]);

  const recalculate = useCallback(
    async (save = false) => {
      try {
        const res = await api.calculateScenario({
          workspace_id: activeWorkspace?.id,
          name: scenarioName,
          base_inputs: baseInputs,
          adjusted_inputs: adjInputs,
          save,
        });
        setResult(res);
        if (save && activeWorkspace) {
          const list = await api.listScenarios(activeWorkspace.id);
          setSavedList(list);
          notify('success', `Scenario "${scenarioName}" saved.`);
        }
      } catch (err) {
        notify('error', err instanceof Error ? err.message : 'Simulation error.');
      }
    },
    [activeWorkspace, adjInputs, baseInputs, notify, scenarioName]
  );

  useEffect(() => {
    recalculate(false);
  }, [recalculate]);

  useEffect(() => {
    if (activeWorkspace) {
      api.listScenarios(activeWorkspace.id).then(setSavedList).catch(() => {});
    }
  }, [activeWorkspace]);

  const inputFields: { key: keyof SimInputs; label: string; step: number }[] = [
    { key: 'monthly_spend', label: `Monthly Spend (${currency})`, step: 5000 },
    { key: 'cost_per_lead', label: `Cost Per Lead (${currency})`, step: 10 },
    { key: 'conversion_rate_pct', label: 'Lead-to-Customer Conv. Rate (%)', step: 0.5 },
    { key: 'average_order_value', label: `Average Order / Deal Value (${currency})`, step: 500 },
    { key: 'follow_up_capacity', label: 'Monthly Follow-Up Capacity (Leads)', step: 50 },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Marketing Scenario Simulator</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Compare baseline vs adjusted marketing assumptions side by side.
          </p>
        </div>
        <Badge variant="amber">What-If Simulation (Assumption-Based)</Badge>
      </div>

      <div className="p-3.5 rounded-lg bg-indigo-50 border border-indigo-200 text-xs text-indigo-900 flex items-center gap-2">
        <Info className="w-4 h-4 shrink-0" />
        <span>
          {result?.simulation_disclaimer ||
            'Scenario Simulation outputs reflect user-configured what-if assumptions, not historical results or statistical AI forecasts.'}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Baseline Scenario Inputs</h2>
          {inputFields.map((f) => (
            <div key={f.key} className="flex items-center justify-between gap-3">
              <label className="text-xs text-slate-700">{f.label}</label>
              <input
                type="number"
                step={f.step}
                min={0}
                value={baseInputs[f.key]}
                onChange={(e) => setBaseInputs({ ...baseInputs, [f.key]: Number(e.target.value) })}
                className="w-36 px-3 py-1.5 text-sm border border-slate-300 rounded-lg text-right tabular-nums"
              />
            </div>
          ))}
        </Card>

        <Card className="p-5 space-y-3 border-indigo-200">
          <h2 className="text-sm font-semibold text-indigo-950">Adjusted What-If Scenario Inputs</h2>
          {inputFields.map((f) => (
            <div key={f.key} className="flex items-center justify-between gap-3">
              <label className="text-xs text-slate-700">{f.label}</label>
              <input
                type="number"
                step={f.step}
                min={0}
                value={adjInputs[f.key]}
                onChange={(e) => setAdjInputs({ ...adjInputs, [f.key]: Number(e.target.value) })}
                className="w-36 px-3 py-1.5 text-sm border border-indigo-300 rounded-lg text-right tabular-nums"
              />
            </div>
          ))}
        </Card>
      </div>

      {result && (
        <Card className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Calculator className="w-4 h-4 text-indigo-600" /> Side-by-Side Comparison
            </h2>
            <div className="flex items-center gap-2">
              <input
                value={scenarioName}
                onChange={(e) => setScenarioName(e.target.value)}
                className="px-3 py-1.5 text-xs border border-slate-300 rounded-lg"
                placeholder="Scenario name..."
              />
              <button
                onClick={() => recalculate(true)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
              >
                <Save className="w-3.5 h-3.5" /> Save Scenario
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                <tr>
                  <th className="py-2.5 px-3">Projected Output</th>
                  <th className="py-2.5 px-3">Baseline</th>
                  <th className="py-2.5 px-3">Adjusted Scenario</th>
                  <th className="py-2.5 px-3">Difference</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {[
                  { key: 'effective_leads_worked', label: 'Effective Leads Worked', fmt: 'num' },
                  { key: 'unhandled_leads_capacity_gap', label: 'Leads Unhandled (Capacity Gap)', fmt: 'num' },
                  { key: 'estimated_conversions', label: 'Estimated Customers / Conversions', fmt: 'num' },
                  { key: 'estimated_revenue', label: 'Estimated Revenue', fmt: 'curr' },
                  { key: 'estimated_cac', label: 'Estimated CAC', fmt: 'curr' },
                  { key: 'estimated_roas', label: 'Estimated ROAS', fmt: 'mult' },
                  { key: 'estimated_roi_pct', label: 'Estimated ROI (%)', fmt: 'pct' },
                ].map((row) => {
                  const b = Number(result.base_outputs[row.key] ?? 0);
                  const a = Number(result.adjusted_outputs[row.key] ?? 0);
                  const diff = a - b;
                  const fmtVal = (v: number) =>
                    row.fmt === 'curr'
                      ? formatCurrency(v, currency)
                      : row.fmt === 'mult'
                      ? `${v.toFixed(2)}x`
                      : row.fmt === 'pct'
                      ? `${v.toFixed(1)}%`
                      : v.toLocaleString();
                  return (
                    <tr key={row.key}>
                      <td className="py-2.5 px-3 font-medium text-slate-900">{row.label}</td>
                      <td className="py-2.5 px-3">{fmtVal(b)}</td>
                      <td className="py-2.5 px-3 font-semibold text-indigo-700">{fmtVal(a)}</td>
                      <td className={`py-2.5 px-3 font-semibold ${diff >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                        {diff > 0 ? '+' : ''}
                        {fmtVal(diff)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {savedList.length > 0 && (
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Saved Workspace Scenarios ({savedList.length})</h2>
          <div className="space-y-2">
            {savedList.map((sc) => (
              <div key={String(sc.id)} className="flex items-center justify-between p-3 rounded-lg border border-slate-200 text-xs">
                <div>
                  <p className="font-semibold text-slate-900">{String(sc.name)}</p>
                  <p className="text-slate-500">
                    Adjusted Revenue: {formatCurrency(Number((sc.adjusted_outputs as Record<string, unknown>)?.estimated_revenue ?? 0), currency)} ·
                    ROAS: {String((sc.adjusted_outputs as Record<string, unknown>)?.estimated_roas ?? 0)}x
                  </p>
                </div>
                <button
                  onClick={async () => {
                    await api.deleteScenario(Number(sc.id));
                    if (activeWorkspace) setSavedList(await api.listScenarios(activeWorkspace.id));
                  }}
                  className="p-1.5 text-rose-600 hover:bg-rose-50 rounded"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
