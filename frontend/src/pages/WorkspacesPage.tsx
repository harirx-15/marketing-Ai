import React, { useState } from 'react';
import { Briefcase, Check, Pencil, Plus, Trash2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, ConfirmDialog } from '../components/ui/Common';
import { Workspace } from '../types';

export function WorkspacesPage() {
  const {
    workspaces,
    activeWorkspace,
    setActiveWorkspaceId,
    refreshWorkspaces,
    notify,
  } = useApp();

  const [name, setName] = useState('');
  const [industry, setIndustry] = useState('E-commerce');
  const [currency, setCurrency] = useState('INR');
  const [description, setDescription] = useState('');
  const [creating, setCreating] = useState(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editName, setEditName] = useState('');
  const [editIndustry, setEditIndustry] = useState('');
  const [editCurrency, setEditCurrency] = useState('INR');

  const [deleteTarget, setDeleteTarget] = useState<Workspace | null>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    try {
      const ws = await api.createWorkspace({ name, industry, description, currency });
      await refreshWorkspaces();
      setActiveWorkspaceId(ws.id);
      setName('');
      setDescription('');
      notify('success', `Workspace "${ws.name}" created.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create workspace.');
    } finally {
      setCreating(false);
    }
  };

  const handleSaveEdit = async (id: number) => {
    try {
      await api.updateWorkspace(id, {
        name: editName,
        industry: editIndustry,
        currency: editCurrency,
      });
      await refreshWorkspaces();
      setEditingId(null);
      notify('success', 'Workspace updated.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to update workspace.');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteWorkspace(deleteTarget.id);
      await refreshWorkspaces();
      notify('success', `Workspace "${deleteTarget.name}" deleted.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to delete workspace.');
    } finally {
      setDeleteTarget(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Client Workspaces</h1>
        <p className="text-sm text-slate-600 mt-1">
          Isolate datasets, analyses, forecasts, automation rules, and reports per client. Note: local workspace separation is designed for single-agency desktop/local deployment.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 lg:col-span-1 h-fit">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Plus className="w-4 h-4 text-indigo-600" /> Create Client Workspace
          </h2>
          <form onSubmit={handleCreate} className="mt-4 space-y-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Workspace / Client Name</label>
              <input
                type="text"
                required
                placeholder="e.g., Client B — E-commerce"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Industry</label>
                <input
                  type="text"
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Currency</label>
                <select
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="INR">INR (₹)</option>
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
              <textarea
                rows={2}
                placeholder="Channels, campaign scope, or notes..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <button
              type="submit"
              disabled={creating}
              className="w-full py-2 px-4 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 transition disabled:opacity-50"
            >
              {creating ? 'Creating...' : 'Create Workspace'}
            </button>
          </form>
        </Card>

        <div className="lg:col-span-2 space-y-3">
          {workspaces.map((ws) => {
            const isActive = activeWorkspace?.id === ws.id;
            const isEditing = editingId === ws.id;
            return (
              <Card
                key={ws.id}
                className={`p-4 transition ${isActive ? 'ring-2 ring-indigo-500 border-indigo-300' : ''}`}
              >
                {isEditing ? (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                      <input
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                        className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
                      />
                      <input
                        value={editIndustry}
                        onChange={(e) => setEditIndustry(e.target.value)}
                        className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
                      />
                      <select
                        value={editCurrency}
                        onChange={(e) => setEditCurrency(e.target.value)}
                        className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
                      >
                        <option value="INR">INR</option>
                        <option value="USD">USD</option>
                        <option value="EUR">EUR</option>
                        <option value="GBP">GBP</option>
                      </select>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleSaveEdit(ws.id)}
                        className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium"
                      >
                        Save
                      </button>
                      <button
                        onClick={() => setEditingId(null)}
                        className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <div className="p-2 rounded-lg bg-slate-100 text-slate-700 mt-0.5">
                        <Briefcase className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-900">{ws.name}</h3>
                          {isActive && <Badge variant="indigo">Active</Badge>}
                          {ws.is_demo && <Badge variant="amber">Demo</Badge>}
                        </div>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {ws.industry} · {ws.currency} · {ws.dataset_count} dataset(s)
                        </p>
                        {ws.description && <p className="text-xs text-slate-600 mt-1">{ws.description}</p>}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {!isActive && (
                        <button
                          onClick={() => setActiveWorkspaceId(ws.id)}
                          className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 flex items-center gap-1"
                        >
                          <Check className="w-3.5 h-3.5" /> Switch
                        </button>
                      )}
                      <button
                        onClick={() => {
                          setEditingId(ws.id);
                          setEditName(ws.name);
                          setEditIndustry(ws.industry);
                          setEditCurrency(ws.currency);
                        }}
                        className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                        title="Rename / edit workspace"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                      {workspaces.length > 1 && (
                        <button
                          onClick={() => setDeleteTarget(ws)}
                          className="p-1.5 rounded-lg border border-rose-200 text-rose-600 hover:bg-rose-50"
                          title="Delete workspace"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={`Delete workspace "${deleteTarget?.name}"?`}
        message="This will permanently delete this workspace along with its uploaded datasets, forecasts, workflows, and reports. This cannot be undone."
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
