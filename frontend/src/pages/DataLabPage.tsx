import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileUp,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wrench,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, ConfirmDialog, LoadingState } from '../components/ui/Common';
import { DatasetDetail } from '../types';
import { CATEGORY_LABELS, formatBytes } from '../utils/formatters';

export function DataLabPage() {
  const {
    activeWorkspace,
    datasets,
    activeDataset,
    setActiveDatasetId,
    refreshDatasets,
    notify,
  } = useApp();

  const [detail, setDetail] = useState<DatasetDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [customName, setCustomName] = useState('');
  const [metaOptions, setMetaOptions] = useState<{ categories: { key: string; label: string }[]; canonical_metrics: string[] }>({
    categories: [],
    canonical_metrics: [],
  });
  const [sampleCatalog, setSampleCatalog] = useState<{ key: string; title: string; format: string }[]>([]);

  const [categoryOverride, setCategoryOverride] = useState('');
  const [mappings, setMappings] = useState<Record<string, string>>({});
  const [savingMap, setSavingMap] = useState(false);

  const [cleanOpts, setCleanOpts] = useState({
    remove_duplicates: true,
    trim_whitespace: true,
    standardize_dates: true,
    numeric_fill_strategy: 'median',
    categorical_fill_value: 'Unknown',
  });
  const [cleaning, setCleaning] = useState(false);
  const [deleteId, setDeleteId] = useState<number | null>(null);

  useEffect(() => {
    api.getDatasetMetaOptions().then(setMetaOptions).catch(() => {});
    api.getDemoCatalog().then(setSampleCatalog).catch(() => {});
  }, []);

  useEffect(() => {
    if (!activeDataset) {
      setDetail(null);
      return;
    }
    setLoading(true);
    api
      .getDatasetDetail(activeDataset.id, true)
      .then((d) => {
        setDetail(d);
        setCategoryOverride(d.confirmed_category);
        const initMap: Record<string, string> = {};
        d.columns.forEach((c) => {
          initMap[c.column_name] = c.mapped_metric || '';
        });
        setMappings(initMap);
      })
      .catch((err) => notify('error', err.message))
      .finally(() => setLoading(false));
  }, [activeDataset, notify]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeWorkspace) return;
    setUploading(true);
    try {
      const uploaded = await api.uploadDataset(activeWorkspace.id, file, customName || undefined);
      setCustomName('');
      await refreshDatasets(activeWorkspace.id);
      setActiveDatasetId(uploaded.id);
      notify('success', `Uploaded "${uploaded.name}" (${uploaded.row_count} rows).`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const handleLoadSample = async (sampleKey: string) => {
    if (!activeWorkspace) return;
    setUploading(true);
    try {
      const res = await api.loadSampleIntoWorkspace(sampleKey, activeWorkspace.id);
      await refreshDatasets(activeWorkspace.id);
      setActiveDatasetId(res.dataset_id);
      notify('success', `Loaded synthetic sample: ${res.name}`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to load sample.');
    } finally {
      setUploading(false);
    }
  };

  const handleSaveMapping = async () => {
    if (!detail) return;
    setSavingMap(true);
    try {
      const payloadMap: Record<string, string | null> = {};
      Object.entries(mappings).forEach(([k, v]) => {
        payloadMap[k] = v || null;
      });
      const updated = await api.updateMapping(detail.id, {
        confirmed_category: categoryOverride,
        mappings: payloadMap,
        confirm_dataset: true,
      });
      setDetail(updated);
      await refreshDatasets(detail.workspace_id);
      notify('success', 'Column mappings and dataset classification confirmed.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to save mapping.');
    } finally {
      setSavingMap(false);
    }
  };

  const handleClean = async () => {
    if (!detail) return;
    setCleaning(true);
    try {
      const updated = await api.cleanDataset(detail.id, { ...cleanOpts, approve_save: true });
      setDetail(updated);
      await refreshDatasets(detail.workspace_id);
      notify('success', 'Safe cleaned copy generated (original uploaded file preserved).');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Cleaning failed.');
    } finally {
      setCleaning(false);
    }
  };

  const handleDeleteDataset = async () => {
    if (!deleteId) return;
    try {
      await api.deleteDataset(deleteId);
      await refreshDatasets(activeWorkspace?.id);
      notify('success', 'Dataset and associated files deleted.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Delete failed.');
    } finally {
      setDeleteId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Universal Data Lab</h1>
        <p className="text-sm text-slate-600 mt-1">
          Upload any marketing dataset (CSV, XLSX, XLS, JSON). MarketingFlow AI inspects schema, classifies dataset type, maps metrics intelligently, scores data quality, and offers non-destructive cleaning.
        </p>
      </div>

      {/* Upload & Sample Loader */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <FileUp className="w-4 h-4 text-indigo-600" /> Upload Dataset to {activeWorkspace?.name}
          </h2>
          <div className="mt-3 flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              placeholder="Optional dataset display name..."
              value={customName}
              onChange={(e) => setCustomName(e.target.value)}
              className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <label className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium cursor-pointer transition">
              <FileUp className="w-4 h-4" />
              {uploading ? 'Uploading...' : 'Select CSV / Excel / JSON'}
              <input
                type="file"
                accept=".csv,.xlsx,.xls,.json"
                onChange={handleFileUpload}
                disabled={uploading}
                className="hidden"
              />
            </label>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Supported: .csv, .xlsx, .xls, .json (max 50 MB). Original files are stored safely and never overwritten.
          </p>

          {datasets.length > 0 && (
            <div className="mt-4 pt-4 border-t border-slate-200">
              <p className="text-xs font-semibold text-slate-700 mb-2">Datasets in Workspace ({datasets.length})</p>
              <div className="flex flex-wrap gap-2">
                {datasets.map((d) => (
                  <div
                    key={d.id}
                    className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs cursor-pointer ${
                      activeDataset?.id === d.id
                        ? 'bg-indigo-50 border-indigo-400 text-indigo-900 font-medium'
                        : 'bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100'
                    }`}
                    onClick={() => setActiveDatasetId(d.id)}
                  >
                    <span>{d.name}</span>
                    {d.is_demo && <span className="text-[10px] px-1 rounded bg-amber-100 text-amber-800">DEMO</span>}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeleteId(d.id);
                      }}
                      className="text-slate-400 hover:text-rose-600"
                      title="Delete dataset"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-600" /> Load Synthetic Sample Dataset
          </h2>
          <p className="text-xs text-slate-500 mt-1">Clearly labeled synthetic datasets for testing.</p>
          <div className="mt-3 space-y-1.5 max-h-52 overflow-y-auto pr-1">
            {sampleCatalog.map((s) => (
              <button
                key={s.key}
                disabled={uploading}
                onClick={() => handleLoadSample(s.key)}
                className="w-full text-left px-3 py-2 rounded-lg border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/40 text-xs flex items-center justify-between transition"
              >
                <span className="font-medium text-slate-800 truncate">{s.title.replace('Demo: ', '')}</span>
                <span className="text-[10px] uppercase text-slate-500 ml-2">{s.format}</span>
              </button>
            ))}
          </div>
        </Card>
      </div>

      {loading && <LoadingState message="Inspecting dataset schema and data quality..." />}

      {detail && !loading && (
        <>
          {/* Classification + Data Quality Overview */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card className="p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Dataset Classification &amp; Confirmation</h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {detail.original_filename} · {formatBytes(detail.file_size_bytes)} · {detail.row_count} rows × {detail.column_count} cols
                  </p>
                </div>
                <Badge variant={detail.is_confirmed ? 'emerald' : 'amber'}>
                  {detail.is_confirmed ? 'Confirmed' : 'Pending Confirmation'}
                </Badge>
              </div>

              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700 space-y-1">
                <p>
                  <span className="font-semibold">Auto-Detected:</span>{' '}
                  {CATEGORY_LABELS[detail.detected_category] || detail.detected_category} ({Math.round(detail.classification_confidence * 100)}% confidence)
                </p>
                <p className="text-slate-600">{detail.classification_rationale}</p>
              </div>

              <div className="flex flex-col sm:flex-row gap-3 items-end">
                <div className="flex-1 w-full">
                  <label className="block text-xs font-medium text-slate-700 mb-1">Confirm / Override Category</label>
                  <select
                    value={categoryOverride}
                    onChange={(e) => setCategoryOverride(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                  >
                    {metaOptions.categories.map((c) => (
                      <option key={c.key} value={c.key}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  onClick={handleSaveMapping}
                  disabled={savingMap}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-medium flex items-center gap-1.5 shrink-0"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {savingMap ? 'Saving...' : 'Confirm Mapping & Category'}
                </button>
              </div>
            </Card>

            {detail.quality_report && (
              <Card className="p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-indigo-600" /> Data Quality Report
                  </h2>
                  <Badge variant={detail.quality_report.completeness_pct >= 95 ? 'emerald' : 'amber'}>
                    {detail.quality_report.completeness_pct}% Complete
                  </Badge>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <p className="text-[11px] text-slate-500">Missing Cells</p>
                    <p className="text-base font-semibold text-slate-900 tabular-nums">{detail.quality_report.missing_cells}</p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <p className="text-[11px] text-slate-500">Duplicate Rows</p>
                    <p className="text-base font-semibold text-slate-900 tabular-nums">{detail.quality_report.duplicate_rows}</p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <p className="text-[11px] text-slate-500">Invalid Dates</p>
                    <p className="text-base font-semibold text-slate-900 tabular-nums">{detail.quality_report.invalid_dates_count}</p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <p className="text-[11px] text-slate-500">Outlier Cols</p>
                    <p className="text-base font-semibold text-slate-900 tabular-nums">
                      {Object.keys(detail.quality_report.outlier_columns).length}
                    </p>
                  </div>
                </div>

                {detail.quality_report.warnings.length > 0 ? (
                  <ul className="space-y-1 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-3">
                    {detail.quality_report.warnings.map((w, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                        <span>{w}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg p-3">
                    No major quality warnings detected.
                  </p>
                )}
              </Card>
            )}
          </div>

          {/* Safe Cleaning Studio */}
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                  <Wrench className="w-4 h-4 text-indigo-600" /> Safe Data Cleaning (Non-Destructive)
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Creates a separate cleaned copy while keeping your original uploaded file intact.
                </p>
              </div>
              {detail.has_cleaned_version && <Badge variant="emerald">Cleaned Version Active</Badge>}
            </div>

            <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-center">
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={cleanOpts.remove_duplicates}
                  onChange={(e) => setCleanOpts({ ...cleanOpts, remove_duplicates: e.target.checked })}
                />
                Remove Duplicate Rows
              </label>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={cleanOpts.trim_whitespace}
                  onChange={(e) => setCleanOpts({ ...cleanOpts, trim_whitespace: e.target.checked })}
                />
                Trim Whitespace
              </label>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={cleanOpts.standardize_dates}
                  onChange={(e) => setCleanOpts({ ...cleanOpts, standardize_dates: e.target.checked })}
                />
                Standardize Dates (ISO)
              </label>
              <select
                value={cleanOpts.numeric_fill_strategy}
                onChange={(e) => setCleanOpts({ ...cleanOpts, numeric_fill_strategy: e.target.value })}
                className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
              >
                <option value="median">Fill missing numeric: Median</option>
                <option value="zero">Fill missing numeric: Zero</option>
                <option value="drop">Drop rows with missing values</option>
              </select>
              <button
                onClick={handleClean}
                disabled={cleaning}
                className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium transition"
              >
                {cleaning ? 'Cleaning...' : 'Apply Safe Cleaning'}
              </button>
            </div>

            {detail.cleaning_operations.length > 0 && (
              <div className="mt-4 pt-3 border-t border-slate-200">
                <p className="text-xs font-semibold text-slate-700 mb-1.5">Cleaning Audit Log</p>
                <div className="space-y-1">
                  {detail.cleaning_operations.slice(0, 6).map((op) => (
                    <p key={op.id} className="text-xs text-slate-600">
                      • <span className="font-medium">{op.operation_type}:</span> {op.summary}
                    </p>
                  ))}
                </div>
              </div>
            )}
          </Card>

          {/* Intelligent Column Mapping Table */}
          <Card className="p-5 overflow-hidden">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">Intelligent Column Detection &amp; Metric Mapping</h2>
              <button
                onClick={handleSaveMapping}
                disabled={savingMap}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
              >
                Save Mappings
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-y border-slate-200 text-slate-600">
                  <tr>
                    <th className="py-2.5 px-3 font-semibold">Column Name</th>
                    <th className="py-2.5 px-3 font-semibold">Role / Type</th>
                    <th className="py-2.5 px-3 font-semibold">Nulls</th>
                    <th className="py-2.5 px-3 font-semibold">Unique</th>
                    <th className="py-2.5 px-3 font-semibold">Sample Values</th>
                    <th className="py-2.5 px-3 font-semibold">Mapped Marketing Metric</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {detail.columns.map((col) => (
                    <tr key={col.id} className="hover:bg-slate-50/70">
                      <td className="py-2.5 px-3 font-medium text-slate-900">{col.column_name}</td>
                      <td className="py-2.5 px-3">
                        <Badge variant="slate">{col.inferred_role}</Badge>
                      </td>
                      <td className="py-2.5 px-3 tabular-nums">{col.null_count}</td>
                      <td className="py-2.5 px-3 tabular-nums">{col.unique_count}</td>
                      <td className="py-2.5 px-3 text-slate-500 max-w-xs truncate">
                        {col.sample_values.join(', ')}
                      </td>
                      <td className="py-2.5 px-3">
                        <select
                          value={mappings[col.column_name] ?? ''}
                          onChange={(e) => setMappings({ ...mappings, [col.column_name]: e.target.value })}
                          className="px-2 py-1 border border-slate-300 rounded bg-white text-xs"
                        >
                          <option value="">-- Unmapped / Custom --</option>
                          {metaOptions.canonical_metrics.map((m) => (
                            <option key={m} value={m}>
                              {m}
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Data Preview Table */}
          <Card className="p-5 overflow-hidden">
            <h2 className="text-base font-semibold text-slate-900 mb-3">
              Dataset Preview (First {detail.preview_rows.length} rows)
            </h2>
            <div className="overflow-x-auto max-h-96">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-y border-slate-200 text-slate-600 sticky top-0">
                  <tr>
                    {detail.columns.map((c) => (
                      <th key={c.id} className="py-2 px-3 font-semibold whitespace-nowrap">
                        {c.column_name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {detail.preview_rows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-slate-50">
                      {detail.columns.map((c) => (
                        <td key={c.id} className="py-2 px-3 whitespace-nowrap text-slate-700 max-w-[200px] truncate">
                          {row[c.column_name] === null || row[c.column_name] === undefined
                            ? <span className="text-slate-300 italic">null</span>
                            : String(row[c.column_name])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}

      <ConfirmDialog
        open={deleteId !== null}
        title="Delete dataset?"
        message="This permanently removes the dataset record, uploaded file, cleaned file, and derived analyses."
        onConfirm={handleDeleteDataset}
        onCancel={() => setDeleteId(null)}
      />
    </div>
  );
}
