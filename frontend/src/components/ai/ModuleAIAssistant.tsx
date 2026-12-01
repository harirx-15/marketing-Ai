import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Bot, Check, Copy, RefreshCw, Send, Sparkles } from 'lucide-react';
import { api } from '../../services/api';
import { useApp } from '../../context/AppContext';
import { ModuleAIResponse } from '../../types';
import { Badge, Card } from '../ui/Common';

interface Turn {
  question: string;
  response: ModuleAIResponse;
}

export function ModuleAIAssistant({
  module,
  title,
  subtitle,
  suggestedPrompts,
  datasetId,
  extra,
  renderAction,
}: {
  module: 'analyst' | 'forecasting' | 'campaigns' | 'automation' | 'lead_rescue' | 'communication';
  title: string;
  subtitle?: string;
  suggestedPrompts: string[];
  datasetId?: number | null;
  extra?: Record<string, unknown>;
  renderAction?: (response: ModuleAIResponse) => React.ReactNode;
}) {
  const { activeWorkspace, notify } = useApp();
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const ask = async (qText: string) => {
    const clean = qText.trim();
    if (!clean || !activeWorkspace) return;
    setLoading(true);
    try {
      const history = turns.slice(-3).flatMap((t) => [
        { role: 'user', content: t.question },
        { role: 'assistant', content: t.response.answer.slice(0, 400) },
      ]);
      const res = await api.askModuleAssistant({
        module,
        workspace_id: activeWorkspace.id,
        dataset_id: datasetId ?? null,
        question: clean,
        history,
        extra,
      });
      setTurns((prev) => [{ question: clean, response: res }, ...prev]);
      setQuestion('');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'AI assistant request failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="p-5 space-y-4 border-indigo-200/80 bg-gradient-to-b from-white to-slate-50/40">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
            {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
          </div>
        </div>
        <Badge variant="indigo">
          <Sparkles className="w-3 h-3 mr-1" /> Context-Aware AI
        </Badge>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
        className="flex flex-col sm:flex-row gap-2"
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question or describe what you need..."
          className="flex-1 px-3.5 py-2 text-xs border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium disabled:opacity-50"
        >
          <Send className="w-3.5 h-3.5" />
          {loading ? 'Thinking...' : 'Ask AI'}
        </button>
      </form>

      <div className="flex flex-wrap gap-1.5">
        {suggestedPrompts.map((p) => (
          <button
            key={p}
            disabled={loading}
            onClick={() => ask(p)}
            className="text-[11px] px-2.5 py-1 rounded-full bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-700 border border-slate-200 transition"
          >
            {p}
          </button>
        ))}
      </div>

      {turns.length > 0 && (
        <div className="space-y-3 pt-2 border-t border-slate-200 max-h-[520px] overflow-y-auto pr-1">
          {turns.map((turn, idx) => {
            const r = turn.response;
            return (
              <div key={idx} className="p-4 rounded-xl bg-white border border-slate-200 space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{turn.question}</span>
                  <div className="flex items-center gap-1.5">
                    <Badge variant={r.provider_used === 'local_analytical_engine' ? 'slate' : 'emerald'}>
                      {r.provider_used}
                    </Badge>
                    <button
                      onClick={() => {
                        navigator.clipboard?.writeText(r.answer);
                        setCopiedIdx(idx);
                        setTimeout(() => setCopiedIdx(null), 1500);
                      }}
                      className="p-1 rounded border border-slate-200 text-slate-500 hover:text-slate-800"
                      title="Copy response"
                    >
                      {copiedIdx === idx ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                    </button>
                    <button
                      onClick={() => ask(turn.question)}
                      className="p-1 rounded border border-slate-200 text-slate-500 hover:text-slate-800"
                      title="Retry"
                    >
                      <RefreshCw className="w-3 h-3" />
                    </button>
                  </div>
                </div>

                {r.ai_error && (
                  <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-900 flex flex-wrap items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      <span>{r.ai_error.message}</span>
                    </span>
                    <div className="flex gap-2">
                      <Link to="/settings" className="underline font-semibold">
                        Update API Key
                      </Link>
                      <a href={r.ai_error.google_ai_studio_url} target="_blank" rel="noreferrer" className="underline">
                        Google AI Studio
                      </a>
                    </div>
                  </div>
                )}

                <div className="text-slate-800 whitespace-pre-line leading-relaxed text-xs">{r.answer}</div>

                {(r.evidence.length > 0 || r.recommendations.length > 0) && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    {r.evidence.length > 0 && (
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <p className="font-semibold text-slate-800 mb-1">Supporting Evidence</p>
                        <ul className="list-disc list-inside text-slate-600 space-y-0.5">
                          {r.evidence.map((e, i) => <li key={i}>{e}</li>)}
                        </ul>
                      </div>
                    )}
                    {r.recommendations.length > 0 && (
                      <div className="p-2.5 rounded-lg bg-indigo-50/70 border border-indigo-200">
                        <p className="font-semibold text-indigo-900 mb-1">Recommended Actions</p>
                        <ul className="list-disc list-inside text-indigo-800 space-y-0.5">
                          {r.recommendations.map((rec, i) => <li key={i}>{rec}</li>)}
                        </ul>
                      </div>
                    )}
                  </div>
                )}

                {r.limitations.length > 0 && (
                  <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded px-2.5 py-1.5">
                    <strong>Limitations:</strong> {r.limitations.join(' ')}
                  </p>
                )}

                {renderAction && renderAction(r)}
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
