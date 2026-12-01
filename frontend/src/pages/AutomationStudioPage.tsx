import React, { useCallback, useEffect, useState } from 'react';
import { Check, FlaskConical, Play, Plus, Power, Trash2, X } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card } from '../components/ui/Common';
import { ModuleAIAssistant } from '../components/ai/ModuleAIAssistant';
import { AutomationWorkflow, TaskItem, WorkflowExecution } from '../types';

export function AutomationStudioPage() {
  const { activeWorkspace, activeDataset, notify } = useApp();
  const [workflows, setWorkflows] = useState<AutomationWorkflow[]>([]);
  const [executions, setExecutions] = useState<WorkflowExecution[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);

  // New workflow form
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [triggerType, setTriggerType] = useState('lead_score_threshold');
  const [condField, setCondField] = useState('score');
  const [condOp, setCondOp] = useState('gte');
  const [condVal, setCondVal] = useState('80');
  const [actionType, setActionType] = useState('generate_email_draft');
  const [requireApproval, setRequireApproval] = useState(true);

  const loadAll = useCallback(async () => {
    if (!activeWorkspace) return;
    const [wfs, execs, tks] = await Promise.all([
      api.listWorkflows(activeWorkspace.id),
      api.listExecutions(activeWorkspace.id),
      api.listTasks(activeWorkspace.id),
    ]);
    setWorkflows(wfs);
    setExecutions(execs);
    setTasks(tks);
  }, [activeWorkspace]);

  useEffect(() => {
    loadAll().catch(() => {});
  }, [loadAll]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !name.trim()) return;
    try {
      const numVal = Number(condVal);
      await api.createWorkflow({
        workspace_id: activeWorkspace.id,
        name,
        description,
        trigger_type: triggerType,
        trigger_config: {},
        conditions: [{ field: condField, operator: condOp, value: Number.isNaN(numVal) ? condVal : numVal }],
        actions: [{ type: actionType, config: { priority: 'high' } }],
        require_approval: requireApproval,
        is_enabled: true,
      });
      setName('');
      setDescription('');
      await loadAll();
      notify('success', 'Automation workflow created.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create workflow.');
    }
  };

  const handleToggle = async (wf: AutomationWorkflow) => {
    await api.updateWorkflow(wf.id, { is_enabled: !wf.is_enabled });
    await loadAll();
  };

  const handleRun = async (wf: AutomationWorkflow, dryRun: boolean) => {
    try {
      const res = await api.runWorkflow(wf.id, {
        dataset_id: activeDataset?.id ?? null,
        dry_run: dryRun,
      });
      await loadAll();
      notify(
        'success',
        `${dryRun ? 'Dry-run test' : 'Workflow executed'}: ${res.matched_count} match(es) (${res.status}).`
      );
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Workflow run failed.');
    }
  };

  const handleDelete = async (id: number) => {
    await api.deleteWorkflow(id);
    await loadAll();
    notify('success', 'Workflow deleted.');
  };

  const handleTaskAction = async (taskId: number, status: string) => {
    await api.updateTaskStatus(taskId, status);
    await loadAll();
    notify('success', `Task marked ${status}.`);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Automation Studio</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Real backend rule evaluation engine: <span className="font-mono text-xs bg-slate-100 px-1.5 py-0.5 rounded">TRIGGER → CONDITION → ACTION → EXECUTION LOG</span>. Evaluates against {activeDataset ? `"${activeDataset.name}"` : 'workspace datasets'}.
        </p>
      </div>

      <ModuleAIAssistant
        module="automation"
        title="AI Workflow Assistant"
        subtitle="Describe an automation rule in plain English. AI proposes a validated configuration for you to review, test, and approve."
        datasetId={activeDataset?.id}
        suggestedPrompts={[
          'Whenever a new lead is uploaded with a score above 80, create a high-priority follow-up task and prepare a personalized email.',
          'Alert the marketing team when any campaign ROAS drops below 1.5.',
          'Prepare follow-up email drafts for leads with overdue follow-ups and score >= 60.',
        ]}
        renderAction={(res) => {
          const pw = res.proposed_workflow;
          if (!pw || !activeWorkspace) return null;
          return (
            <div className="p-3 rounded-lg bg-slate-50 border border-indigo-200 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-indigo-950">Proposed Rule: {pw.name}</span>
                <Badge variant="amber">Approval Gate Enforced</Badge>
              </div>
              <p className="text-[11px] text-slate-600">
                <strong>Trigger:</strong> <code>{pw.trigger_type}</code> · <strong>Conditions:</strong>{' '}
                {pw.conditions.map((c) => `${c.field} ${c.operator} ${c.value}`).join(' AND ') || 'None'} ·{' '}
                <strong>Actions:</strong> {pw.actions.map((a) => a.type).join(', ')}
              </p>
              {pw.missing_conditions.length > 0 && (
                <p className="text-[11px] text-amber-800"><strong>Check Conditions:</strong> {pw.missing_conditions.join(' ')}</p>
              )}
              {pw.conflict_warnings.length > 0 && (
                <p className="text-[11px] text-rose-700"><strong>Conflict Warning:</strong> {pw.conflict_warnings.join(' ')}</p>
              )}
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => {
                    setName(pw.name);
                    setDescription(pw.description || pw.logic_explanation);
                    setTriggerType(pw.trigger_type);
                    if (pw.conditions[0]) {
                      setCondField(pw.conditions[0].field);
                      setCondOp(pw.conditions[0].operator);
                      setCondVal(String(pw.conditions[0].value));
                    }
                    if (pw.actions[0]) setActionType(pw.actions[0].type);
                    setRequireApproval(true);
                    notify('info', 'Loaded proposed workflow into editor. Review and click Save Workflow.');
                  }}
                  className="px-3 py-1.5 rounded-lg border border-indigo-300 bg-white text-indigo-700 font-medium"
                >
                  Load into Editor
                </button>
                <button
                  onClick={async () => {
                    await api.createWorkflow({
                      workspace_id: activeWorkspace.id,
                      name: pw.name,
                      description: pw.description || pw.logic_explanation,
                      trigger_type: pw.trigger_type,
                      trigger_config: {},
                      conditions: pw.conditions,
                      actions: pw.actions,
                      require_approval: true,
                      is_enabled: false, // Saved disabled until user tests & enables explicitly
                    });
                    await loadAll();
                    notify('success', `Saved "${pw.name}" (disabled pending your test & activation).`);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white font-medium"
                >
                  Save Proposed Workflow (Pending Activation)
                </button>
              </div>
            </div>
          );
        }}
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Create Workflow */}
        <Card className="p-5 lg:col-span-1 h-fit">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2 mb-3">
            <Plus className="w-4 h-4 text-indigo-600" /> Create Automation Rule
          </h2>
          <form onSubmit={handleCreate} className="space-y-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Workflow Name</label>
              <input
                required
                placeholder="e.g., High Spend Low ROAS Alert"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Trigger</label>
              <select
                value={triggerType}
                onChange={(e) => {
                  const t = e.target.value;
                  setTriggerType(t);
                  if (t === 'lead_score_threshold' || t === 'follow_up_overdue') {
                    setCondField('score');
                    setCondOp('gte');
                    setCondVal('80');
                  } else if (t === 'spend_limit_exceeded') {
                    setCondField('spend');
                    setCondOp('gt');
                    setCondVal('50000');
                  } else if (t === 'roas_below_target') {
                    setCondField('roas');
                    setCondOp('lt');
                    setCondVal('1.5');
                  }
                }}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
              >
                <option value="lead_score_threshold">Lead Score Crosses Threshold</option>
                <option value="follow_up_overdue">Lead Follow-Up Overdue</option>
                <option value="spend_limit_exceeded">Marketing Spend Exceeds Limit</option>
                <option value="roas_below_target">ROAS Below Target</option>
                <option value="conversion_rate_drop">Conversion Rate Below Target</option>
                <option value="dataset_uploaded">New Dataset Uploaded</option>
              </select>
            </div>
            <div className="grid grid-cols-3 gap-1.5">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Field</label>
                <input
                  value={condField}
                  onChange={(e) => setCondField(e.target.value)}
                  className="w-full px-2 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Op</label>
                <select
                  value={condOp}
                  onChange={(e) => setCondOp(e.target.value)}
                  className="w-full px-2 py-1.5 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="gt">&gt;</option>
                  <option value="gte">&ge;</option>
                  <option value="lt">&lt;</option>
                  <option value="lte">&le;</option>
                  <option value="eq">=</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Threshold</label>
                <input
                  value={condVal}
                  onChange={(e) => setCondVal(e.target.value)}
                  className="w-full px-2 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Action</label>
              <select
                value={actionType}
                onChange={(e) => setActionType(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
              >
                <option value="generate_email_draft">Generate Email Draft (Approval Required)</option>
                <option value="assign_priority">Assign High Priority Task</option>
                <option value="create_alert">Create Marketing Alert</option>
                <option value="generate_recommendation">Generate Recommendation</option>
                <option value="record_event">Record Workflow Event</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={requireApproval}
                onChange={(e) => setRequireApproval(e.target.checked)}
              />
              Require human approval before external actions
            </label>
            <button
              type="submit"
              className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
            >
              Save Workflow
            </button>
          </form>
        </Card>

        {/* Configured Workflows */}
        <div className="lg:col-span-2 space-y-3">
          {workflows.length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500">
              No workflows in this workspace yet. Create a rule on the left or load Demo Mode to explore prebuilt workflows.
            </Card>
          ) : (
            workflows.map((wf) => (
              <Card key={wf.id} className="p-4 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">{wf.name}</h3>
                      <Badge variant={wf.is_enabled ? 'emerald' : 'slate'}>
                        {wf.is_enabled ? 'Enabled' : 'Disabled'}
                      </Badge>
                      {wf.require_approval && <Badge variant="amber">Approval Gate</Badge>}
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Trigger: <span className="font-mono">{wf.trigger_type}</span> · Conditions:{' '}
                      {wf.conditions.map((c) => `${c.field} ${c.operator} ${c.value}`).join(' AND ') || 'None'}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      onClick={() => handleRun(wf, true)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
                      title="Dry-run test without saving tasks"
                    >
                      <FlaskConical className="w-3.5 h-3.5" /> Test
                    </button>
                    <button
                      onClick={() => handleRun(wf, false)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
                    >
                      <Play className="w-3.5 h-3.5" /> Execute
                    </button>
                    <button
                      onClick={() => handleToggle(wf)}
                      className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                      title="Enable / Disable"
                    >
                      <Power className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => handleDelete(wf.id)}
                      className="p-1.5 rounded-lg border border-rose-200 text-rose-600 hover:bg-rose-50"
                      title="Delete workflow"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </Card>
            ))
          )}
        </div>
      </div>

      {/* Approval Queue & Execution Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">
            Action &amp; Approval Queue ({tasks.length})
          </h2>
          <div className="space-y-2.5 max-h-96 overflow-y-auto">
            {tasks.length === 0 ? (
              <p className="text-xs text-slate-500">Execute a workflow to generate tasks or reviewable outreach drafts.</p>
            ) : (
              tasks.map((t) => (
                <div key={t.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50 text-xs space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{t.title}</span>
                    <Badge
                      variant={
                        t.status === 'approved' || t.status === 'completed'
                          ? 'emerald'
                          : t.status === 'rejected'
                          ? 'rose'
                          : 'amber'
                      }
                    >
                      {t.status}
                    </Badge>
                  </div>
                  <p className="text-slate-600">{t.description}</p>
                  {t.draft_content && (
                    <pre className="p-2 rounded bg-white border border-slate-200 text-[11px] whitespace-pre-wrap font-sans text-slate-700">
                      {t.draft_content}
                    </pre>
                  )}
                  {t.status === 'pending_approval' && (
                    <div className="flex gap-2 pt-1">
                      <button
                        onClick={() => handleTaskAction(t.id, 'approved')}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 text-white font-medium"
                      >
                        <Check className="w-3 h-3" /> Approve
                      </button>
                      <button
                        onClick={() => handleTaskAction(t.id, 'rejected')}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-rose-600 text-white font-medium"
                      >
                        <X className="w-3 h-3" /> Reject
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">
            Workflow Execution History ({executions.length})
          </h2>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {executions.length === 0 ? (
              <p className="text-xs text-slate-500">No workflow executions recorded yet.</p>
            ) : (
              executions.map((ex) => (
                <div key={ex.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{ex.workflow_name}</span>
                    <Badge variant={ex.status === 'failed' ? 'rose' : ex.status === 'dry_run' ? 'indigo' : 'emerald'}>
                      {ex.status} · {ex.matched_count} matched
                    </Badge>
                  </div>
                  <p className="text-slate-600">{ex.trigger_summary}</p>
                  {ex.error_message && <p className="text-rose-600">{ex.error_message}</p>}
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
