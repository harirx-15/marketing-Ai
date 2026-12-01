import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Bot, Check, Copy, RefreshCw, Send, Shield, Sparkles } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { Badge, Card, NoDatasetNotice } from '../components/ui/Common';
import { ModuleAIResponse } from '../types';

const SUGGESTED_QUESTIONS = [
  'Which marketing campaign performed best and why?',
  'Which channel or campaign is wasting the most budget?',
  'Compare the recent period with the previous period.',
  'What are the biggest marketing problems and what should we do next?',
  'Forecast the next 30 days based on historical trends.',
  'Identify any unusual performance spikes or drops.',
];

interface AIEntry {
  id: number;
  question: string;
  answer: string;
  evidence: string[];
  limitations: string[];
  recommendations: string[];
  provider_used: string;
  created_at: string;
  ai_error?: ModuleAIResponse['ai_error'];
}

export function AiAnalystPage() {
  const { activeDataset, notify } = useApp();
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [history, setHistory] = useState<AIEntry[]>([]);
  const [copiedId, setCopiedId] = useState<number | null>(null);

  useEffect(() => {
    if (!activeDataset) {
      setHistory([]);
      return;
    }
    api.getAIHistory(activeDataset.id).then(setHistory).catch(() => {});
  }, [activeDataset]);

  if (!activeDataset) return <NoDatasetNotice feature="AI Marketing Analyst" />;

  const submitQuestion = async (qText: string) => {
    const clean = qText.trim();
    if (!clean) return;
    setAsking(true);
    try {
      const res = await api.askAI(activeDataset.id, clean, true);
      setHistory((prev) => [{ question: clean, ...res }, ...prev]);
      setQuestion('');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to analyze question.');
    } finally {
      setAsking(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">AI Marketing Data Analyst</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Ask questions about <span className="font-medium text-slate-800">{activeDataset.name}</span>. Answers use Python-calculated evidence and never fabricate figures.
          </p>
        </div>
        <Badge variant="indigo">
          <Shield className="w-3 h-3 mr-1" /> PII Redaction Guard Active
        </Badge>
      </div>

      <Card className="p-5 space-y-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(question);
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a marketing question about your uploaded dataset..."
            className="flex-1 px-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {asking ? 'Analyzing...' : 'Ask Analyst'}
          </button>
        </form>

        <div>
          <p className="text-xs font-medium text-slate-500 mb-2">Suggested questions:</p>
          <div className="flex flex-wrap gap-2">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                disabled={asking}
                onClick={() => submitQuestion(q)}
                className="text-xs px-3 py-1.5 rounded-full bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-700 border border-slate-200 transition"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      </Card>

      <div className="space-y-4">
        {history.length === 0 ? (
          <Card className="p-8 text-center text-sm text-slate-500">
            <Bot className="w-8 h-8 text-slate-400 mx-auto mb-2" />
            Ask your first question above. Works both with an external AI provider (Settings) and offline via MarketingFlow AI&apos;s local Python analytical engine.
          </Card>
        ) : (
          history.map((item) => (
            <Card key={item.id} className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <p className="text-sm font-semibold text-slate-900">{item.question}</p>
                <div className="flex items-center gap-1.5">
                  <Badge variant={item.provider_used === 'local_analytical_engine' ? 'slate' : 'emerald'}>
                    <Sparkles className="w-3 h-3 mr-1" />
                    {item.provider_used === 'local_analytical_engine' ? 'Local Python Analytical Engine' : item.provider_used}
                  </Badge>
                  <button
                    onClick={() => {
                      navigator.clipboard?.writeText(item.answer);
                      setCopiedId(item.id);
                      setTimeout(() => setCopiedId(null), 1500);
                    }}
                    className="p-1 rounded border border-slate-200 text-slate-500 hover:text-slate-800"
                    title="Copy response"
                  >
                    {copiedId === item.id ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                  </button>
                  <button
                    onClick={() => submitQuestion(item.question)}
                    className="p-1 rounded border border-slate-200 text-slate-500 hover:text-slate-800"
                    title="Ask again"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {item.ai_error && (
                <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-900 text-xs flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                    {item.ai_error.message}
                  </span>
                  <div className="flex gap-3">
                    <Link to="/settings" className="underline font-semibold">Replace Key in Settings</Link>
                    <a href={item.ai_error.google_ai_studio_url} target="_blank" rel="noreferrer" className="underline">Google AI Studio</a>
                  </div>
                </div>
              )}

              <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed">{item.answer}</div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <p className="text-xs font-semibold text-slate-800 mb-1.5">Supporting Evidence</p>
                  <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside">
                    {item.evidence.map((e, i) => (
                      <li key={i}>{e}</li>
                    ))}
                  </ul>
                </div>
                <div className="p-3 rounded-lg bg-indigo-50/70 border border-indigo-200">
                  <p className="text-xs font-semibold text-indigo-900 mb-1.5">Recommended Next Actions</p>
                  <ul className="text-xs text-indigo-800 space-y-1 list-disc list-inside">
                    {item.recommendations.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
                <div className="p-3 rounded-lg bg-amber-50/70 border border-amber-200">
                  <p className="text-xs font-semibold text-amber-900 mb-1.5">Limitations &amp; Methodology</p>
                  <ul className="text-xs text-amber-800 space-y-1 list-disc list-inside">
                    {item.limitations.map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
