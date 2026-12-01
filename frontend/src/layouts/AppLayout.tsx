import React, { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  Briefcase,
  Calculator,
  Database,
  FileSpreadsheet,
  Home,
  LifeBuoy,
  MailCheck,
  Megaphone,
  Menu,
  Settings,
  Sparkles,
  TrendingUp,
  UserCheck,
  Users,
  Workflow,
  X,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { Badge } from '../components/ui/Common';
import { CATEGORY_LABELS } from '../utils/formatters';

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  leadOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/workspaces', label: 'Workspaces', icon: Briefcase },
  { to: '/data-lab', label: 'Universal Data Lab', icon: Database },
  { to: '/ai-analyst', label: 'AI Marketing Analyst', icon: Bot },
  { to: '/analytics', label: 'Marketing Analytics', icon: BarChart3 },
  { to: '/forecasting', label: 'Forecasting Center', icon: TrendingUp },
  { to: '/segmentation', label: 'Customer Segmentation', icon: Users },
  { to: '/lead-intelligence', label: 'Lead Intelligence', icon: UserCheck, leadOnly: true },
  { to: '/campaign-intelligence', label: 'Campaign Intelligence', icon: Megaphone },
  { to: '/ad-studio', label: 'AI Ad Studio', icon: Sparkles },
  { to: '/automation', label: 'Automation Studio', icon: Workflow },
  { to: '/communication', label: 'Personalized Communication', icon: MailCheck },
  { to: '/lead-rescue', label: 'Lead Rescue', icon: LifeBuoy, leadOnly: true },
  { to: '/simulator', label: 'Scenario Simulator', icon: Calculator },
  { to: '/reports', label: 'Report Generator', icon: FileSpreadsheet },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function AppLayout() {
  const {
    workspaces,
    activeWorkspace,
    setActiveWorkspaceId,
    datasets,
    activeDataset,
    setActiveDatasetId,
    activateDemoMode,
  } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const isLeadDataset = activeDataset?.confirmed_category === 'crm_leads';

  const handleDemo = async () => {
    setDemoLoading(true);
    try {
      await activateDemoMode();
    } finally {
      setDemoLoading(false);
    }
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-navy-900 text-slate-200">
      <div className="px-4 py-4 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white font-bold">
            <Activity className="w-4 h-4" />
          </div>
          <div>
            <p className="text-sm font-semibold text-white leading-tight">MarketingFlow AI</p>
            <p className="text-[11px] text-slate-400">Intelligence &amp; Automation</p>
          </div>
        </div>
        <button
          className="lg:hidden text-slate-400 hover:text-white"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const dimLeadItem = item.leadOnly && activeDataset && !isLeadDataset;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : dimLeadItem
                    ? 'text-slate-500 hover:bg-slate-800/60 hover:text-slate-300'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </span>
              {dimLeadItem && (
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">CRM</span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="p-3 border-t border-slate-800">
        <button
          onClick={handleDemo}
          disabled={demoLoading}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-indigo-300 border border-slate-700 transition disabled:opacity-60"
        >
          <Sparkles className="w-3.5 h-3.5" />
          {demoLoading ? 'Loading Demo Data...' : 'Load Synthetic Demo Mode'}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 bg-white border-b border-slate-200 px-4 lg:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-1.5 rounded-lg border border-slate-200 text-slate-700"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex flex-wrap items-center gap-2">
              <label className="text-xs font-medium text-slate-500">Workspace:</label>
              <select
                value={activeWorkspace?.id ?? ''}
                onChange={(e) => setActiveWorkspaceId(Number(e.target.value))}
                className="text-sm font-medium bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                {workspaces.map((ws) => (
                  <option key={ws.id} value={ws.id}>
                    {ws.name} ({ws.currency})
                  </option>
                ))}
              </select>
              {activeWorkspace?.is_demo && <Badge variant="amber">DEMO WORKSPACE</Badge>}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="text-xs font-medium text-slate-500">Active Dataset:</label>
            <select
              value={activeDataset?.id ?? ''}
              onChange={(e) => setActiveDatasetId(e.target.value ? Number(e.target.value) : null)}
              className="text-sm bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-slate-800 max-w-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {datasets.length === 0 ? (
                <option value="">No datasets in workspace</option>
              ) : (
                datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.name} ({ds.row_count} rows)
                  </option>
                ))
              )}
            </select>
            {activeDataset && (
              <>
                <Badge variant="indigo">
                  {CATEGORY_LABELS[activeDataset.confirmed_category] || activeDataset.confirmed_category}
                </Badge>
                {activeDataset.is_demo && <Badge variant="amber">SYNTHETIC DEMO</Badge>}
              </>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
