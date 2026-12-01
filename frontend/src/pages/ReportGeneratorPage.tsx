import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText, Plus } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card } from '../components/ui/Common';
import { formatMetricValue } from '../utils/formatters';

export function ReportGeneratorPage() {
  const { activeWorkspace, activeDataset, notify } = useApp();
  const [title, setTitle] = useState('Executive Marketing Intelligence Report');
  const [reportType, setReportType] = useState('overall');
  const [period, setPeriod] = useState('All available dates');
  const [generating, setGenerating] = useState(false);
  const [reports, setReports] = useState<Record<string, unknown>[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);

  const loadReports = useCallback(async () => {
    if (!activeWorkspace) return;
    const list = await api.listReports(activeWorkspace.id);
    setReports(list);
    if (list.length > 0 && !selected) setSelected(list[0]);
  }, [activeWorkspace, selected]);

  useEffect(() => {
    setSelected(null);
    loadReports().catch(() => {});
  }, [activeWorkspace?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    setGenerating(true);
    try {
      const rep = await api.createReport({
        workspace_id: activeWorkspace.id,
        dataset_id: activeDataset?.id ?? null,
        title,
        report_type: reportType,
        reporting_period: period,
      });
      setSelected(rep);
      await loadReports();
      notify('success', 'Report generated from verified dataset analytics.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Report generation failed.');
    } finally {
      setGenerating(false);
    }
  };

  const content = (selected?.content || {}) as Record<string, unknown>;
  const kpis = (content.kpis || []) as { key: string; label: string; value: number; format: string }[];
  const problems = (content.problems || []) as string[];
  const recs = (content.recommendations || []) as string[];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Marketing Report Generator</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Compile executive reports from analyzed workspace data and export to PDF, Excel, or Word.
          </p>
        </div>
        <a
          href="/api/reports/documentation/download"
          download="MarketingFlow_AI_Project_Documentation.docx"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-sm transition"
        >
          <FileText className="w-4 h-4" /> Download Mentor Project Documentation (.docx)
        </a>
      </div>

      <Card className="p-5">
        <form onSubmit={handleGenerate} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Report Title</label>
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Report Focus</label>
            <select
              value={reportType}
              onChange={(e) => setReportType(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="overall">Overall Marketing Intelligence</option>
              <option value="performance">Marketing Performance</option>
              <option value="campaign">Campaign Performance</option>
              <option value="lead_generation">Lead Generation</option>
              <option value="segmentation">Customer Segmentation</option>
              <option value="forecasting">Forecasting</option>
              <option value="roi">Marketing ROI</option>
              <option value="data_quality">Data Quality</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Reporting Period Label</label>
            <input
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <button
            type="submit"
            disabled={generating}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" />
            {generating ? 'Generating...' : 'Generate Report'}
          </button>
        </form>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-4 lg:col-span-1 h-fit">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Report History ({reports.length})</h2>
          {reports.length === 0 ? (
            <p className="text-xs text-slate-500">No reports generated yet in this workspace.</p>
          ) : (
            <div className="space-y-2">
              {reports.map((r) => (
                <button
                  key={String(r.id)}
                  onClick={() => setSelected(r)}
                  className={`w-full text-left p-3 rounded-lg border text-xs transition ${
                    selected?.id === r.id
                      ? 'bg-indigo-50 border-indigo-400'
                      : 'bg-slate-50 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  <p className="font-semibold text-slate-900 truncate">{String(r.title)}</p>
                  <p className="text-slate-500 mt-0.5">
                    {String(r.report_type)} · {String(r.reporting_period)}
                  </p>
                </button>
              ))}
            </div>
          )}
        </Card>

        <div className="lg:col-span-2">
          {selected ? (
            <Card className="p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">{String(selected.title)}</h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Dataset: {String(content.dataset_name)} · Generated: {String(content.analysis_date)} · Period: {String(content.reporting_period)}
                  </p>
                </div>
                <div className="flex gap-2">
                  <a
                    href={`/api/reports/${selected.id}/export/pdf`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
                  >
                    <FileText className="w-3.5 h-3.5" /> Export PDF
                  </a>
                  <a
                    href={`/api/reports/${selected.id}/export/excel`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-slate-700 text-xs font-medium hover:bg-slate-50"
                  >
                    <FileSpreadsheet className="w-3.5 h-3.5" /> Export Excel
                  </a>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">Executive Summary</h3>
                <p className="text-sm text-slate-800 leading-relaxed">{String(content.executive_summary || '')}</p>
              </div>

              {kpis.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">Key Performance Indicators</h3>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                    {kpis.map((k) => (
                      <div key={k.key} className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                        <p className="text-[11px] text-slate-500">{k.label}</p>
                        <p className="text-sm font-semibold text-slate-900 tabular-nums mt-0.5">
                          {formatMetricValue(k.value, k.format, String(content.currency || 'INR'))}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {Boolean(content.forecast_results) && (
                <div className="p-3.5 rounded-lg bg-indigo-50 border border-indigo-200 text-xs space-y-1">
                  <p className="font-semibold text-indigo-950">Forecasting Summary</p>
                  <p className="text-indigo-900">
                    {String((content.forecast_results as Record<string, unknown>).explanation || '')}
                  </p>
                </div>
              )}

              {problems.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">Marketing Problems &amp; Risks</h3>
                  <ul className="text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-lg p-3 space-y-1 list-disc list-inside">
                    {problems.map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                </div>
              )}

              {recs.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">Recommendations</h3>
                  <ul className="text-xs text-slate-700 space-y-1 list-disc list-inside">
                    {recs.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="pt-3 border-t border-slate-200 text-[11px] text-slate-500 flex items-center justify-between">
                <span>{String(content.methodology || '')}</span>
                <Badge variant="slate">Verified Data Export</Badge>
              </div>
            </Card>
          ) : (
            <Card className="p-10 text-center text-sm text-slate-500">
              <Download className="w-7 h-7 mx-auto mb-2 text-slate-400" />
              Generate a report above to preview and export as PDF or Excel.
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
