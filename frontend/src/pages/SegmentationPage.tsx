import React, { useEffect, useState } from 'react';
import { Download, Play, Users } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, LoadingState, NoDatasetNotice } from '../components/ui/Common';

export function SegmentationPage() {
  const { activeDataset, notify } = useApp();
  const [options, setOptions] = useState<{
    eligible: boolean;
    recommended_method: string | null;
    methods: { key: string; label: string; reason: string }[];
  } | null>(null);
  const [method, setMethod] = useState('auto');
  const [nClusters, setNClusters] = useState(4);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{
    method: string;
    message: string;
    segments: {
      segment_name: string;
      segment_size: number;
      pct_of_total: number;
      characteristics: Record<string, number>;
      interpretation: string;
      recommended_actions: string[];
    }[];
  } | null>(null);

  useEffect(() => {
    if (!activeDataset) return;
    setResult(null);
    api
      .getSegmentationOptions(activeDataset.id)
      .then((opts) => {
        setOptions(opts);
        setMethod(opts.recommended_method || 'auto');
      })
      .catch(() => {});
  }, [activeDataset]);

  if (!activeDataset) return <NoDatasetNotice feature="Customer Segmentation" />;

  const handleRun = async () => {
    setLoading(true);
    try {
      const res = await api.runSegmentation({
        dataset_id: activeDataset.id,
        method,
        n_clusters: nClusters,
      });
      setResult(res);
      notify('success', res.message);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Segmentation failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Customer Segmentation Engine</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Automatically chooses RFM, K-Means behavioral clustering, or attribute grouping based on the structure of <span className="font-medium">{activeDataset.name}</span>.
        </p>
      </div>

      <Card className="p-5">
        <div className="flex flex-wrap items-end gap-4">
          <div className="flex-1 min-w-[220px]">
            <label className="block text-xs font-medium text-slate-700 mb-1">Segmentation Method</label>
            <select
              value={method}
              onChange={(e) => setMethod(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              {options?.methods.map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label} — {m.reason}
                </option>
              ))}
              {(!options || options.methods.length === 0) && <option value="auto">Auto</option>}
            </select>
          </div>
          {method === 'kmeans' && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Clusters (k)</label>
              <input
                type="number"
                min={2}
                max={8}
                value={nClusters}
                onChange={(e) => setNClusters(Number(e.target.value))}
                className="w-24 px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
          )}
          <button
            onClick={handleRun}
            disabled={loading || !options?.eligible}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {loading ? 'Segmenting...' : 'Run Segmentation'}
          </button>
          {result && result.segments.length > 0 && (
            <a
              href={`/api/segmentation/${activeDataset.id}/export?method=${method}&n_clusters=${nClusters}`}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50 text-sm font-medium"
            >
              <Download className="w-4 h-4" /> Export Segment CSV
            </a>
          )}
        </div>
      </Card>

      {loading && <LoadingState message="Computing segments..." />}

      {result && !loading && (
        <>
          <Card className="p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <Users className="w-4 h-4 text-indigo-600" /> Segment Distribution ({result.method.toUpperCase()})
              </h2>
              <span className="text-xs text-slate-500">{result.message}</span>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={result.segments}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="segment_name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="segment_size" name="Records / Customers" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {result.segments.map((seg) => (
              <Card key={seg.segment_name} className="p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">{seg.segment_name}</h3>
                  <Badge variant="indigo">
                    {seg.segment_size} ({seg.pct_of_total}%)
                  </Badge>
                </div>
                <p className="text-xs text-slate-600">{seg.interpretation}</p>
                <div className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
                  {Object.entries(seg.characteristics).map(([k, v]) => (
                    <div key={k}>
                      <span className="text-slate-500 block">{k.replace(/_/g, ' ')}</span>
                      <span className="font-semibold text-slate-900 tabular-nums">{v.toLocaleString()}</span>
                    </div>
                  ))}
                </div>
                <div>
                  <p className="text-xs font-semibold text-slate-700 mb-1">Recommended Actions</p>
                  <ul className="text-xs text-indigo-700 space-y-0.5 list-disc list-inside">
                    {seg.recommended_actions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
