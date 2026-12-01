import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  Bot,
  Briefcase,
  Database,
  FileSpreadsheet,
  Sparkles,
  TrendingUp,
  Workflow,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, MetricCard } from '../components/ui/Common';
import { AnalyticsResponse } from '../types';
import { formatMetricValue } from '../utils/formatters';

export function HomePage() {
  const { activeWorkspace, datasets, activeDataset, activateDemoMode } = useApp();
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!activeDataset) {
      setAnalytics(null);
      return;
    }
    setLoading(true);
    api
      .runAnalytics(activeDataset.id, { use_cleaned: true })
      .then(setAnalytics)
      .catch(() => setAnalytics(null))
      .finally(() => setLoading(false));
  }, [activeDataset]);

  return (
    <div className="space-y-6">
      <div className="bg-gradient-to-r from-navy-900 to-slate-800 rounded-2xl p-6 lg:p-8 text-white flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
        <div>
          <div className="flex items-center gap-2 text-indigo-300 text-xs font-semibold uppercase tracking-wider">
            <Sparkles className="w-4 h-4" />
            Universal Marketing Data Intelligence
          </div>
          <h1 className="mt-2 text-2xl lg:text-3xl font-bold tracking-tight">
            MarketingFlow AI
          </h1>
          <p className="mt-1.5 text-sm text-slate-300 max-w-2xl">
            Upload. Understand. Predict. Decide. Automate. Analyze any marketing dataset across client workspaces with statistical forecasting, explainable lead scoring, and configurable rule-based automation.
          </p>
        </div>
        <div className="flex flex-wrap gap-3 shrink-0">
          <Link
            to="/data-lab"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white transition"
          >
            <Database className="w-4 h-4" />
            Upload Dataset
          </Link>
          <button
            onClick={activateDemoMode}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-sm font-medium text-white transition"
          >
            <Sparkles className="w-4 h-4" />
            Explore Demo Workspace
          </button>
        </div>
      </div>

      {/* Workspace Status Row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <MetricCard
          label="Active Client Workspace"
          value={activeWorkspace?.name || 'None'}
          subtext={`Currency: ${activeWorkspace?.currency || 'INR'} · Industry: ${activeWorkspace?.industry || 'General'}`}
          accent="indigo"
        />
        <MetricCard
          label="Workspace Datasets"
          value={String(datasets.length)}
          subtext={activeDataset ? `Selected: ${activeDataset.name}` : 'Upload CSV, XLSX, XLS, or JSON'}
          accent="emerald"
        />
        <MetricCard
          label="Core Pipeline"
          value={activeDataset ? (activeDataset.is_confirmed ? 'Ready' : 'Needs Confirmation') : 'Awaiting Data'}
          subtext="Data → Intelligence → Forecast → Automation"
          accent="amber"
        />
      </div>

      {/* Live Snapshot of Active Dataset */}
      {activeDataset && analytics && !loading && (
        <Card className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-slate-900">
                  Live Snapshot: {activeDataset.name}
                </h2>
                {activeDataset.is_demo && <Badge variant="amber">SYNTHETIC DEMO DATA</Badge>}
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                Calculated from {analytics.row_count.toLocaleString()} actual records in this dataset.
              </p>
            </div>
            <Link
              to="/analytics"
              className="text-xs font-medium text-indigo-600 hover:text-indigo-700 inline-flex items-center gap-1"
            >
              Open Full Analytics <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {analytics.kpis.length > 0 ? (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {analytics.kpis.slice(0, 4).map((k) => (
                <div key={k.key} className="p-3.5 rounded-lg bg-slate-50 border border-slate-200">
                  <p className="text-xs text-slate-500">{k.label}</p>
                  <p className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">
                    {formatMetricValue(k.value, k.format, analytics.currency)}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-600">
              General-purpose profile computed. Map marketing columns in Universal Data Lab to unlock ROI/CTR metrics.
            </p>
          )}
        </Card>
      )}

      {/* Quick Navigation Workflow Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {[
          {
            to: '/data-lab',
            icon: Database,
            title: '1. Universal Data Lab',
            desc: 'Upload CSV, Excel, or JSON, inspect data quality, map columns, and apply safe cleaning.',
          },
          {
            to: '/analytics',
            icon: BarChart3,
            title: '2. Marketing Analytics',
            desc: 'Automatic KPIs, funnels, channel comparisons, correlations, and anomaly alerts.',
          },
          {
            to: '/ai-analyst',
            icon: Bot,
            title: '3. AI Marketing Analyst',
            desc: 'Ask natural-language questions grounded strictly in verified dataset statistics.',
          },
          {
            to: '/forecasting',
            icon: TrendingUp,
            title: '4. Predictive Forecasting',
            desc: 'Chronological backtesting across statistical models with prediction intervals.',
          },
          {
            to: '/automation',
            icon: Workflow,
            title: '5. Automation Studio',
            desc: 'Trigger → Condition → Action workflows with dry-run testing & approval queues.',
          },
          {
            to: '/reports',
            icon: FileSpreadsheet,
            title: '6. Report Generator',
            desc: 'Compile executive intelligence reports and export cleanly to PDF or Excel.',
          },
        ].map((tile) => {
          const Icon = tile.icon;
          return (
            <Link
              key={tile.to}
              to={tile.to}
              className="group bg-white rounded-xl border border-slate-200 p-5 hover:border-indigo-300 hover:shadow-md transition"
            >
              <div className="flex items-center justify-between">
                <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
                  <Icon className="w-5 h-5" />
                </div>
                <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-indigo-600 transition" />
              </div>
              <h3 className="mt-3 text-sm font-semibold text-slate-900">{tile.title}</h3>
              <p className="mt-1 text-xs text-slate-600 leading-relaxed">{tile.desc}</p>
            </Link>
          );
        })}
      </div>

      <Card className="p-4 flex flex-wrap items-center justify-between gap-3 bg-slate-50">
        <div className="flex items-center gap-2.5 text-xs text-slate-600">
          <Briefcase className="w-4 h-4 text-slate-500" />
          <span>Managing multiple agency clients? Isolate each client&apos;s datasets, forecasts, and automations in dedicated workspaces.</span>
        </div>
        <Link to="/workspaces" className="text-xs font-semibold text-indigo-600 hover:text-indigo-700">
          Manage Workspaces →
        </Link>
      </Card>
    </div>
  );
}
