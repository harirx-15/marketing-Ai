import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, FileSpreadsheet, MailPlus, Search, Send, Trash2, Upload, UserCheck, Users } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { api } from '../../services/api';
import { commApi } from '../../services/communicationApi';
import { Badge, Card } from '../../components/ui/Common';

const MAPPABLE_FIELDS = [
  { key: 'lead_name', label: 'Customer Name' },
  { key: 'email', label: 'Email Address' },
  { key: 'phone', label: 'Mobile / Phone' },
  { key: 'company_name', label: 'Company / Org' },
  { key: 'location', label: 'Location / City' },
  { key: 'interest', label: 'Product Interest' },
  { key: 'lead_status', label: 'Customer / Lead Status' },
  { key: 'previous_interactions', label: 'Previous Interactions' },
  { key: 'purchase_history', label: 'Purchase History' },
  { key: 'last_purchase_date', label: 'Last Purchase Date' },
  { key: 'follow_up_date', label: 'Follow-up Date' },
  { key: 'email_consent', label: 'Email Consent' },
  { key: 'sms_consent', label: 'SMS Consent' },
  { key: 'whatsapp_opt_in', label: 'WhatsApp Opt-In' },
  { key: 'unsubscribe_status', label: 'Unsubscribe Status' },
];

export function ContactsTab({
  onImported,
  onComposeWithSelected,
}: {
  onImported?: () => void;
  onComposeWithSelected?: (contactIds: number[]) => void;
}) {
  const { activeWorkspace, datasets, activeDataset, refreshDatasets, notify } = useApp();
  const [entryMode, setEntryMode] = useState<'dataset' | 'manual'>('dataset');
  const [selectedDsId, setSelectedDsId] = useState<number | null>(activeDataset?.id ?? null);
  const [overrides, setOverrides] = useState<Record<string, string>>({});
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [importing, setImporting] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);

  const [defaultEmailConsent, setDefaultEmailConsent] = useState('unknown');
  const [jurisdiction, setJurisdiction] = useState('IN_DPDP_TRAI');

  const [contacts, setContacts] = useState<Record<string, unknown>[]>([]);
  const [search, setSearch] = useState('');
  const [selectedContactIds, setSelectedContactIds] = useState<number[]>([]);

  // Mode B: Manual recipient state
  const [manualRawEmails, setManualRawEmails] = useState('');
  const [manualName, setManualName] = useState('');
  const [manualCompany, setManualCompany] = useState('');
  const [manualInterest, setManualInterest] = useState('');
  const [manualConsent, setManualConsent] = useState('unknown');
  const [manualBusy, setManualBusy] = useState(false);
  const [manualResult, setManualResult] = useState<Awaited<ReturnType<typeof commApi.addManualRecipients>> | null>(null);

  useEffect(() => {
    if (activeDataset && !selectedDsId) setSelectedDsId(activeDataset.id);
  }, [activeDataset, selectedDsId]);

  const loadContacts = useCallback(async () => {
    if (!activeWorkspace) return;
    const list = await commApi.listContacts(activeWorkspace.id, search);
    setContacts(list);
  }, [activeWorkspace, search]);

  useEffect(() => {
    loadContacts().catch(() => {});
  }, [loadContacts]);

  const runPreview = async (dsId: number, ov: Record<string, string>) => {
    setLoadingPreview(true);
    try {
      const cleanOv: Record<string, string | null> = {};
      Object.entries(ov).forEach(([k, v]) => {
        if (v) cleanOv[k] = v;
      });
      const res = await commApi.previewDatasetContacts({ dataset_id: dsId, column_overrides: cleanOv, limit: 50 });
      setPreview(res);
      if (Object.keys(ov).length === 0 && res.detected_mapping) {
        setOverrides(res.detected_mapping as Record<string, string>);
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Preview failed.');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleImport = async () => {
    if (!selectedDsId) return;
    setImporting(true);
    try {
      const cleanOv: Record<string, string | null> = {};
      Object.entries(overrides).forEach(([k, v]) => {
        cleanOv[k] = v || null;
      });
      const res = await commApi.importContacts({
        dataset_id: selectedDsId,
        column_overrides: cleanOv,
        default_email_consent: defaultEmailConsent,
        jurisdiction,
      });
      notify(
        'success',
        `Imported ${res.imported} new contact(s), updated ${res.updated}, skipped ${res.duplicates_skipped} duplicate(s).`
      );
      await loadContacts();
      onImported?.();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Import failed.');
    } finally {
      setImporting(false);
    }
  };

  const availableCols = (preview?.available_columns as string[]) || [];
  const stats = (preview?.stats as Record<string, number>) || null;
  const previewRows = (preview?.preview_contacts as Record<string, unknown>[]) || [];

  const handleDirectUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeWorkspace) return;
    setUploadingFile(true);
    try {
      const ds = await api.uploadDataset(activeWorkspace.id, file);
      await refreshDatasets(activeWorkspace.id);
      setSelectedDsId(ds.id);
      setOverrides({});
      await runPreview(ds.id, {});
      notify('success', `Uploaded "${ds.name}" (${ds.row_count} rows). Review mappings and import — no emails were sent.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'File upload failed.');
    } finally {
      setUploadingFile(false);
      e.target.value = '';
    }
  };

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !manualRawEmails.trim()) return;
    setManualBusy(true);
    try {
      const res = await commApi.addManualRecipients({
        workspace_id: activeWorkspace.id,
        raw_emails: manualRawEmails,
        full_name: manualName,
        company_name: manualCompany,
        product_interest: manualInterest,
        email_consent: manualConsent,
        save_contacts: true,
      });
      setManualResult(res);
      const newEligibleIds = res.recipients
        .filter((r) => r.eligible && r.contact_id)
        .map((r) => Number(r.contact_id));
      if (newEligibleIds.length > 0) {
        setSelectedContactIds((prev) => Array.from(new Set([...prev, ...newEligibleIds])));
      }
      await loadContacts();
      onImported?.();
      notify(
        'success',
        `Parsed ${res.total_parsed} address(es): ${res.eligible_count} eligible, ${res.invalid_count} invalid, ${res.duplicate_count} duplicate(s), ${res.excluded_count} excluded.`
      );
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Manual recipient validation failed.');
    } finally {
      setManualBusy(false);
    }
  };

  const toggleContact = (id: number) => {
    setSelectedContactIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const selectAllEligible = () => {
    const eligibleIds = contacts
      .filter((c) => {
        const elig = (c.eligibility as Record<string, { eligible: boolean }>) || {};
        return Boolean(elig.email?.eligible);
      })
      .map((c) => Number(c.id));
    setSelectedContactIds(eligibleIds);
  };

  return (
    <div className="space-y-6">
      {/* Mode Switcher: Mode A (Excel/CSV) vs Mode B (Manual Entry) */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3 rounded-xl border border-slate-200 shadow-sm">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setEntryMode('dataset')}
            className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-medium transition ${
              entryMode === 'dataset' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <FileSpreadsheet className="w-4 h-4" />
            Mode A: Import Excel / CSV (.xlsx, .xls, .csv)
          </button>
          <button
            type="button"
            onClick={() => setEntryMode('manual')}
            className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-medium transition ${
              entryMode === 'manual' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <MailPlus className="w-4 h-4" />
            Mode B: Manual Email Entry
          </button>
        </div>

        {selectedContactIds.length > 0 && onComposeWithSelected && (
          <button
            type="button"
            onClick={() => onComposeWithSelected(selectedContactIds)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
          >
            <Send className="w-3.5 h-3.5" />
            Use {selectedContactIds.length} Selected Recipient(s) in Composer
          </button>
        )}
      </div>

      {entryMode === 'dataset' ? (
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Import &amp; Map Excel / CSV Recipients</h2>
            <p className="text-xs text-slate-500">
              Upload a CSV/XLSX/XLS file directly or choose a Universal Data Lab dataset, verify column mappings, inspect invalid/duplicate/unsubscribed exclusions, and import.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-indigo-300 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-medium cursor-pointer">
              <Upload className="w-3.5 h-3.5" />
              {uploadingFile ? 'Uploading...' : 'Upload Excel / CSV'}
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={handleDirectUpload}
                disabled={uploadingFile}
                className="hidden"
              />
            </label>
            <select
              value={selectedDsId ?? ''}
              onChange={(e) => {
                const id = Number(e.target.value);
                setSelectedDsId(id);
                setOverrides({});
                if (id) runPreview(id, {});
              }}
              className="px-3 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Dataset...</option>
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.row_count} rows)
                </option>
              ))}
            </select>
            <button
              disabled={!selectedDsId || loadingPreview}
              onClick={() => selectedDsId && runPreview(selectedDsId, overrides)}
              className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium disabled:opacity-50"
            >
              {loadingPreview ? 'Checking...' : 'Preview Mapping'}
            </button>
          </div>
        </div>

        {preview && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-2.5 pt-2 border-t border-slate-200">
              {MAPPABLE_FIELDS.map((f) => (
                <div key={f.key}>
                  <label className="block text-[11px] font-medium text-slate-600 mb-0.5">{f.label}</label>
                  <select
                    value={overrides[f.key] || ''}
                    onChange={(e) => setOverrides({ ...overrides, [f.key]: e.target.value })}
                    className="w-full px-2 py-1 text-xs border border-slate-300 rounded bg-white"
                  >
                    <option value="">-- Not mapped --</option>
                    {availableCols.map((col) => (
                      <option key={col} value={col}>
                        {col}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>

            {stats && (
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2 text-center text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
                <div><span className="text-slate-500 block">Rows</span><strong className="tabular-nums">{stats.total_rows}</strong></div>
                <div><span className="text-slate-500 block">Valid Emails</span><strong className="text-emerald-700 tabular-nums">{stats.valid_emails}</strong></div>
                <div><span className="text-slate-500 block">Invalid Emails</span><strong className="text-rose-600 tabular-nums">{stats.invalid_emails}</strong></div>
                <div><span className="text-slate-500 block">Duplicates</span><strong className="text-amber-700 tabular-nums">{stats.duplicate_contacts}</strong></div>
                <div><span className="text-slate-500 block">Email Eligible</span><strong className="text-indigo-700 tabular-nums">{stats.email_eligible}</strong></div>
                <div><span className="text-slate-500 block">SMS Eligible</span><strong className="text-indigo-700 tabular-nums">{stats.sms_eligible}</strong></div>
              </div>
            )}

            <div className="overflow-x-auto max-h-64 border border-slate-200 rounded-lg">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Customer</th>
                    <th className="py-2 px-3">Email</th>
                    <th className="py-2 px-3">Mobile</th>
                    <th className="py-2 px-3">Personalization</th>
                    <th className="py-2 px-3">Eligibility &amp; Issues</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {previewRows.map((r, i) => {
                    const elig = r.eligibility as Record<string, boolean>;
                    const issues = (r.missing_or_invalid_fields as string[]) || [];
                    const pers = (r.personalization as Record<string, string>) || {};
                    return (
                      <tr key={i}>
                        <td className="py-2 px-3 font-medium text-slate-900">{String(r.full_name || '—')}</td>
                        <td className="py-2 px-3">{String(r.email || '—')}</td>
                        <td className="py-2 px-3">{String(r.phone || '—')}</td>
                        <td className="py-2 px-3 text-slate-600 max-w-xs truncate">
                          {Object.entries(pers).map(([k, v]) => `${k}: ${v}`).join(' · ') || 'None'}
                        </td>
                        <td className="py-2 px-3">
                          {elig?.email ? (
                            <Badge variant="emerald">Email Eligible</Badge>
                          ) : (
                            <Badge variant="amber">{issues[0] || 'Ineligible'}</Badge>
                          )}
                          {Boolean(r.is_duplicate) && <Badge variant="rose">Duplicate</Badge>}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <label className="text-slate-600">If consent column missing:</label>
                <select
                  value={defaultEmailConsent}
                  onChange={(e) => setDefaultEmailConsent(e.target.value)}
                  className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="unknown">Keep Unknown (Recommended — Never Infer Consent)</option>
                  <option value="opted_in">Mark Imported Consent: Opted In (Only if verified offline)</option>
                </select>
                <select
                  value={jurisdiction}
                  onChange={(e) => setJurisdiction(e.target.value)}
                  className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="IN_DPDP_TRAI">India (DPDP / TRAI)</option>
                  <option value="GDPR">EU / UK (GDPR)</option>
                  <option value="CAN_SPAM">US (CAN-SPAM)</option>
                </select>
              </div>
              <button
                onClick={handleImport}
                disabled={importing}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium disabled:opacity-50"
              >
                <Upload className="w-3.5 h-3.5" />
                {importing ? 'Importing...' : 'Import Validated Contacts'}
              </button>
            </div>
          </>
        )}
      </Card>
      ) : (
      <Card className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Manual Email Entry</h2>
          <p className="text-xs text-slate-500">
            Enter a single address, comma/semicolon/newline-separated addresses, or paste a list. Duplicates, invalid addresses, and unsubscribed/DNC contacts are filtered automatically.
          </p>
        </div>

        <form onSubmit={handleManualSubmit} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            <input
              value={manualName}
              onChange={(e) => setManualName(e.target.value)}
              placeholder="Customer Name (optional, single entry)"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
            <input
              value={manualCompany}
              onChange={(e) => setManualCompany(e.target.value)}
              placeholder="Company Name (optional)"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
            <input
              value={manualInterest}
              onChange={(e) => setManualInterest(e.target.value)}
              placeholder="Product / Service Interest (optional)"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>

          <textarea
            rows={4}
            required
            value={manualRawEmails}
            onChange={(e) => setManualRawEmails(e.target.value)}
            placeholder="Paste emails separated by commas, semicolons, or new lines&#10;e.g. ananya@acmesupplies.example, rohan@nimbusretail.example"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg font-mono text-xs"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <select
              value={manualConsent}
              onChange={(e) => setManualConsent(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-xs"
            >
              <option value="unknown">Consent: Unknown (Transactional / Verify before Promotional)</option>
              <option value="opted_in">Consent: Opted In (Promotional Allowed Unless Suppressed)</option>
            </select>
            <button
              type="submit"
              disabled={manualBusy}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-medium disabled:opacity-50"
            >
              <MailPlus className="w-3.5 h-3.5" />
              {manualBusy ? 'Validating...' : 'Validate & Add Recipients'}
            </button>
          </div>
        </form>

        {manualResult && (
          <div className="space-y-3 pt-2 border-t border-slate-200">
            <div className="grid grid-cols-2 sm:grid-cols-6 gap-2 text-center text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
              <div><span className="text-slate-500 block">Parsed</span><strong className="tabular-nums">{manualResult.total_parsed}</strong></div>
              <div><span className="text-slate-500 block">Valid</span><strong className="text-emerald-700 tabular-nums">{manualResult.valid_count}</strong></div>
              <div><span className="text-slate-500 block">Invalid</span><strong className="text-rose-600 tabular-nums">{manualResult.invalid_count}</strong></div>
              <div><span className="text-slate-500 block">Duplicates</span><strong className="text-amber-700 tabular-nums">{manualResult.duplicate_count}</strong></div>
              <div><span className="text-slate-500 block">Eligible</span><strong className="text-indigo-700 tabular-nums">{manualResult.eligible_count}</strong></div>
              <div><span className="text-slate-500 block">Excluded</span><strong className="text-rose-700 tabular-nums">{manualResult.excluded_count}</strong></div>
            </div>

            {manualResult.invalid.length > 0 && (
              <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 px-3 py-2 rounded-lg">
                Invalid format skipped: {manualResult.invalid.join(', ')}
              </p>
            )}
            {manualResult.duplicates.length > 0 && (
              <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 px-3 py-2 rounded-lg">
                Duplicate entries ignored: {manualResult.duplicates.join(', ')}
              </p>
            )}

            <div className="overflow-x-auto max-h-52 border border-slate-200 rounded-lg">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                  <tr>
                    <th className="py-1.5 px-3">Email</th>
                    <th className="py-1.5 px-3">Name / Company</th>
                    <th className="py-1.5 px-3">Consent</th>
                    <th className="py-1.5 px-3">Eligibility</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {manualResult.recipients.map((rec, idx) => (
                    <tr key={`${rec.email}-${idx}`}>
                      <td className="py-1.5 px-3 font-medium text-slate-900">{rec.email}</td>
                      <td className="py-1.5 px-3 text-slate-600">
                        {rec.full_name || '—'} {rec.company_name ? `(${rec.company_name})` : ''}
                      </td>
                      <td className="py-1.5 px-3">{rec.consent_status}</td>
                      <td className="py-1.5 px-3">
                        <Badge variant={rec.eligible ? 'emerald' : 'rose'}>
                          {rec.eligibility_status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>
      )}

      {/* Imported Contacts Table with Selection */}
      <Card className="p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Users className="w-4 h-4 text-indigo-600" /> Workspace Customer Contacts ({contacts.length})
            </h2>
            <button
              type="button"
              onClick={selectAllEligible}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-indigo-200 bg-indigo-50 text-indigo-700 text-[11px] font-medium hover:bg-indigo-100"
            >
              <UserCheck className="w-3 h-3" /> Select All Eligible
            </button>
            {selectedContactIds.length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedContactIds([])}
                className="text-[11px] text-slate-500 hover:text-slate-800 underline"
              >
                Clear ({selectedContactIds.length})
              </button>
            )}
          </div>
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, email, city, interest..."
              className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg w-64"
            />
          </div>
        </div>

        <div className="overflow-x-auto max-h-96">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-y border-slate-200 text-slate-600 sticky top-0">
              <tr>
                <th className="py-2 px-2.5 w-8">Sel</th>
                <th className="py-2 px-3">Name &amp; Company</th>
                <th className="py-2 px-3">Email &amp; Mobile</th>
                <th className="py-2 px-3">Context</th>
                <th className="py-2 px-3">Consent / Eligibility</th>
                <th className="py-2 px-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {contacts.map((c) => {
                const id = Number(c.id);
                const elig = (c.eligibility as Record<string, { eligible: boolean; reason: string }>) || {};
                const consents = (c.consents as Record<string, string>) || {};
                const isSelected = selectedContactIds.includes(id);
                return (
                  <tr key={String(c.id)} className={`hover:bg-slate-50 ${isSelected ? 'bg-indigo-50/40' : ''}`}>
                    <td className="py-2.5 px-2.5">
                      <input
                        type="checkbox"
                        checked={isSelected}
                        disabled={!elig.email?.eligible}
                        onChange={() => toggleContact(id)}
                        title={elig.email?.eligible ? 'Select recipient for composer' : elig.email?.reason || 'Not email eligible'}
                      />
                    </td>
                    <td className="py-2.5 px-3">
                      <p className="font-medium text-slate-900">{String(c.full_name || 'Unnamed')}</p>
                      <p className="text-[11px] text-slate-500">{String(c.company_name || '—')} · {String(c.location || '—')}</p>
                    </td>
                    <td className="py-2.5 px-3">
                      <p className={c.is_valid_email ? 'text-slate-800' : 'text-rose-600'}>{String(c.email || '—')}</p>
                      <p className="text-[11px] text-slate-500">{String(c.phone || '—')}</p>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600 max-w-xs">
                      <p className="truncate">{String(c.product_interest || '—')}</p>
                      <p className="text-[11px] text-slate-400 truncate">
                        {String(c.lead_status || '')} {c.previous_interactions ? `· ${c.previous_interactions}` : ''}
                      </p>
                    </td>
                    <td className="py-2.5 px-3 space-x-1">
                      <Badge variant={elig.email?.eligible ? 'emerald' : 'slate'}>
                        Email: {consents.email || 'unknown'}
                      </Badge>
                      <Badge variant={elig.sms?.eligible ? 'emerald' : 'slate'}>
                        SMS: {consents.sms || 'unknown'}
                      </Badge>
                      <Badge variant={elig.whatsapp?.eligible ? 'emerald' : 'slate'}>
                        WA: {consents.whatsapp || 'unknown'}
                      </Badge>
                    </td>
                    <td className="py-2.5 px-3 flex gap-1.5">
                      {consents.email !== 'opted_in' && (
                        <button
                          onClick={async () => {
                            await commApi.updateConsent(id, {
                              channel: 'email',
                              status: 'opted_in',
                              consent_source: 'manual_verification',
                              jurisdiction: 'IN_DPDP_TRAI',
                            });
                            loadContacts();
                            notify('success', 'Email consent recorded.');
                          }}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px]"
                        >
                          <CheckCircle2 className="w-3 h-3" /> Opt-In
                        </button>
                      )}
                      <button
                        onClick={async () => {
                          await commApi.deleteContact(id);
                          setSelectedContactIds((prev) => prev.filter((x) => x !== id));
                          loadContacts();
                          notify('success', 'Contact deleted.');
                        }}
                        className="p-1 text-rose-600 hover:bg-rose-50 rounded"
                        title="Erase contact record"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
