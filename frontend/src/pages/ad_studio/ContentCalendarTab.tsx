import React, { useState, useEffect } from 'react';
import {
  Calendar as CalendarIcon,
  Plus,
  Clock,
  Trash2,
  Edit2,
  CheckCircle,
  AlertCircle,
  Tag,
  Share2,
  ChevronLeft,
  ChevronRight,
  List,
  Grid,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const STATUS_VARIANTS: Record<string, 'slate' | 'indigo' | 'emerald' | 'amber' | 'rose'> = {
  idea: 'slate',
  draft: 'amber',
  ready: 'indigo',
  scheduled: 'emerald',
  published: 'emerald',
};

const PLATFORMS = ['Instagram', 'LinkedIn', 'Facebook', 'X', 'Google Ads', 'Blog', 'Email', 'YouTube'];

export function ContentCalendarTab({ workspaceId }: { workspaceId: number }) {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [viewMode, setViewMode] = useState<'month' | 'list'>('month');

  // Modal / Form state
  const [showModal, setShowModal] = useState(false);
  const [editId, setEditId] = useState<number | null>(null);
  const [title, setTitle] = useState('');
  const [contentType, setContentType] = useState('social_post');
  const [platform, setPlatform] = useState('Instagram');
  const [scheduledDate, setScheduledDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [timeSlot, setTimeSlot] = useState('10:00');
  const [status, setStatus] = useState('scheduled');
  const [campaignName, setCampaignName] = useState('');
  const [copyText, setCopyText] = useState('');
  const [notes, setNotes] = useState('');

  const loadCalendar = async () => {
    setLoading(true);
    try {
      const res = await adStudioApi.listCalendar(workspaceId);
      setItems(res.items || []);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCalendar();
  }, [workspaceId]);

  const handleSaveItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !scheduledDate.trim()) return;
    try {
      await adStudioApi.saveCalendarItem({
        workspace_id: workspaceId,
        id: editId,
        title,
        content_type: contentType,
        platform,
        scheduled_date: scheduledDate,
        time_slot: timeSlot,
        status,
        campaign_name: campaignName,
        copy_text: copyText,
        notes,
      });
      setShowModal(false);
      resetForm();
      loadCalendar();
    } catch (err: any) {
      alert(err.message || 'Failed to save calendar item.');
    }
  };

  const handleEdit = (item: any) => {
    setEditId(item.id);
    setTitle(item.title);
    setContentType(item.content_type);
    setPlatform(item.platform);
    setScheduledDate(item.scheduled_date);
    setTimeSlot(item.time_slot);
    setStatus(item.status);
    setCampaignName(item.campaign_name || '');
    setCopyText(item.copy_text || '');
    setNotes(item.notes || '');
    setShowModal(true);
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Remove this schedule item?')) return;
    try {
      await adStudioApi.deleteCalendarItem(id);
      setItems((prev) => prev.filter((i) => i.id !== id));
    } catch {
      // ignore
    }
  };

  const resetForm = () => {
    setEditId(null);
    setTitle('');
    setContentType('social_post');
    setPlatform('Instagram');
    setScheduledDate(new Date().toISOString().slice(0, 10));
    setTimeSlot('10:00');
    setStatus('scheduled');
    setCampaignName('');
    setCopyText('');
    setNotes('');
  };

  // Group by date for visual calendar
  const groupedItems = items.reduce((acc: Record<string, any[]>, curr) => {
    acc[curr.scheduled_date] = acc[curr.scheduled_date] || [];
    acc[curr.scheduled_date].push(curr);
    return acc;
  }, {});

  // Generate current month days
  const today = new Date();
  const daysInMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0).getDate();
  const monthName = today.toLocaleString('default', { month: 'long', year: 'numeric' });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Content Calendar</h2>
          <p className="text-xs text-slate-500">
            Schedule, visualize, and align marketing content releases across all platforms.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex bg-slate-100 p-1 rounded-lg">
            <button
              onClick={() => setViewMode('month')}
              className={`p-1.5 rounded text-xs transition ${viewMode === 'month' ? 'bg-white shadow-sm text-indigo-700' : 'text-slate-600'}`}
              title="Month View"
            >
              <Grid className="w-4 h-4" />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`p-1.5 rounded text-xs transition ${viewMode === 'list' ? 'bg-white shadow-sm text-indigo-700' : 'text-slate-600'}`}
              title="List View"
            >
              <List className="w-4 h-4" />
            </button>
          </div>

          <button
            onClick={() => {
              resetForm();
              setShowModal(true);
            }}
            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-medium flex items-center gap-1.5 shadow-sm transition"
          >
            <Plus className="w-3.5 h-3.5" /> Schedule Content
          </button>
        </div>
      </div>

      {/* Note about real external publishing */}
      <div className="p-3 bg-indigo-50/70 border border-indigo-100 rounded-lg text-xs text-indigo-900 flex items-start gap-2">
        <AlertCircle className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
        <span>
          <strong>Calendar Status Note:</strong> Scheduled or Published labels organize campaign workflow inside MarketingFlow AI. Live external automated publishing requires dedicated third-party platform API credentials.
        </span>
      </div>

      {loading ? (
        <LoadingState message="Loading calendar items..." />
      ) : viewMode === 'month' ? (
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <h3 className="text-sm font-bold text-slate-900">{monthName}</h3>
            <span className="text-xs text-slate-400">{items.length} items scheduled</span>
          </div>

          <div className="grid grid-cols-7 gap-2">
            {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((d) => (
              <div key={d} className="text-center font-bold text-[11px] text-slate-400 py-1 uppercase tracking-wider">
                {d}
              </div>
            ))}

            {Array.from({ length: daysInMonth }).map((_, i) => {
              const dayNum = i + 1;
              const dateStr = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(dayNum).padStart(2, '0')}`;
              const dayItems = groupedItems[dateStr] || [];
              const isToday = dateStr === today.toISOString().slice(0, 10);

              return (
                <div
                  key={dayNum}
                  onClick={() => {
                    resetForm();
                    setScheduledDate(dateStr);
                    setShowModal(true);
                  }}
                  className={`min-h-[90px] p-2 rounded-xl border transition cursor-pointer flex flex-col justify-between ${
                    isToday ? 'bg-indigo-50/40 border-indigo-300' : 'bg-slate-50/40 border-slate-200 hover:bg-slate-100/60'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className={`text-xs font-bold ${isToday ? 'text-indigo-600' : 'text-slate-700'}`}>{dayNum}</span>
                    {dayItems.length > 0 && <span className="w-2 h-2 rounded-full bg-indigo-600" />}
                  </div>

                  <div className="space-y-1 mt-1">
                    {dayItems.slice(0, 2).map((item) => (
                      <div
                        key={item.id}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleEdit(item);
                        }}
                        className="p-1 rounded bg-white border border-slate-200 text-[10px] text-slate-800 line-clamp-1 shadow-2xs hover:border-indigo-400"
                      >
                        <strong>{item.platform}:</strong> {item.title}
                      </div>
                    ))}
                    {dayItems.length > 2 && (
                      <span className="text-[9px] text-slate-400 block text-right font-medium">
                        +{dayItems.length - 2} more
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      ) : (
        /* List View */
        <Card className="divide-y divide-slate-100">
          {items.length > 0 ? (
            items.map((item) => (
              <div key={item.id} className="p-4 flex items-center justify-between gap-3 hover:bg-slate-50 transition">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-lg bg-indigo-50 text-indigo-700 flex items-center justify-center font-bold text-xs shrink-0">
                    {item.platform.slice(0, 2).toUpperCase()}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="text-xs font-bold text-slate-900">{item.title}</h4>
                      <Badge variant={STATUS_VARIANTS[item.status] || 'slate'}>{item.status}</Badge>
                      <span className="text-[11px] text-slate-400">{item.platform}</span>
                    </div>
                    {item.copy_text && <p className="text-[11px] text-slate-500 line-clamp-1 mt-0.5">{item.copy_text}</p>}
                  </div>
                </div>

                <div className="flex items-center gap-4 text-xs text-slate-500">
                  <div className="flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" />
                    <span>{item.scheduled_date} at {item.time_slot}</span>
                  </div>

                  <div className="flex items-center gap-1">
                    <button onClick={() => handleEdit(item)} className="p-1 hover:bg-slate-200 rounded text-slate-600">
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                    <button onClick={() => handleDelete(item.id)} className="p-1 hover:bg-rose-100 rounded text-rose-600">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="p-8 text-center text-xs text-slate-400">No scheduled calendar items.</div>
          )}
        </Card>
      )}

      {/* Schedule Item Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <Card className="w-full max-w-lg p-5 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h3 className="text-sm font-bold text-slate-900">{editId ? 'Edit Calendar Content' : 'Schedule Content'}</h3>
              <button onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-600 text-sm">
                &times;
              </button>
            </div>

            <form onSubmit={handleSaveItem} className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Content Title *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. New Year Product Feature Spotlight"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Platform</label>
                  <select
                    value={platform}
                    onChange={(e) => setPlatform(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    {PLATFORMS.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Status</label>
                  <select
                    value={status}
                    onChange={(e) => setStatus(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    <option value="idea">Idea</option>
                    <option value="draft">Draft</option>
                    <option value="ready">Ready</option>
                    <option value="scheduled">Scheduled</option>
                    <option value="published">Published</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Scheduled Date</label>
                  <input
                    type="date"
                    required
                    value={scheduledDate}
                    onChange={(e) => setScheduledDate(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Time Slot</label>
                  <input
                    type="time"
                    value={timeSlot}
                    onChange={(e) => setTimeSlot(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">Campaign Tag (Optional)</label>
                <input
                  type="text"
                  placeholder="e.g. Q1 Growth Campaign"
                  value={campaignName}
                  onChange={(e) => setCampaignName(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">Post Copy or Notes</label>
                <textarea
                  rows={3}
                  placeholder="Paste the caption, copy, or instructions here..."
                  value={copyText}
                  onChange={(e) => setCopyText(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-3 py-1.5 border border-slate-300 rounded-lg text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium"
                >
                  Save Schedule
                </button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
