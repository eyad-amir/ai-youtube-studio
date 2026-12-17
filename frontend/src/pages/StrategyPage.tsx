import React, { useState } from 'react';
import { Check, Layers, Play, RefreshCw, Sparkles, X } from 'lucide-react';
import { api } from '../api/client';
import { PageId } from '../components/Layout';

export const StrategyPage: React.FC<{ recommendations: any[]; onRefresh: () => void; onNavigate: (p: PageId) => void }> = ({
  recommendations, onRefresh, onNavigate
}) => {
  const [loading, setLoading] = useState(false);
  const [language, setLanguage] = useState("en");
  const [selected, setSelected] = useState<number[]>([]);
  const [msg, setMsg] = useState('');

  const handleGenerate = async () => {
    setLoading(true);
    setMsg('');
    try {
      await api.generateRecommendations(8);
      onRefresh();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDecide = async (id: number, status: string) => {
    await api.decideRecommendation(id, status);
    setSelected(prev => prev.filter(x => x !== id));
    onRefresh();
  };

  const handleBatchProduce = async () => {
    if (!selected.length) return;
    setLoading(true);
    try {
      const queued = await api.enqueueBatch(selected, language, 'auto');
      setSelected([]);
      setMsg(`Queued ${queued.length} video project(s) for sequential production!`);
      onRefresh();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setLoading(false);
    }
  };

  const toggleSelect = (id: number) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-xl font-bold">Intelligent Content Strategy & Ranked Opportunities</h3>
          <p className="text-xs text-slate-500">Generate fresh ideas to rank by dated uploads, median daily views and available subscriber conversion. Scores are heuristics.</p>
        </div>
        <div className="flex gap-2">
          <select className="input" aria-label="Batch narration language" value={language} onChange={e => setLanguage(e.target.value)}>
            <option value="en">English</option><option value="ar-EG">مصري</option><option value="ar-SA">فصحى</option>
          </select>
          {selected.length > 0 && (
            <button onClick={handleBatchProduce} disabled={loading} className="btn-primary bg-emerald-600 hover:bg-emerald-500">
              <Layers className="h-4 w-4" /> Queue Batch Production ({selected.length})
            </button>
          )}
          <button onClick={handleGenerate} disabled={loading} className="btn-primary">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Generate Recommendations
          </button>
        </div>
      </div>

      {msg && <div className="card border-sky-500/40 text-sm text-sky-400">{msg}</div>}

      <div className="space-y-4">
        {recommendations.map((r) => (
          <div key={r.id} className="card space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  disabled={r.status !== "approved"} aria-label={"Select " + r.title}
                  checked={selected.includes(r.id)}
                  onChange={() => toggleSelect(r.id)}
                  className="mt-1 h-4 w-4 accent-sky-500"
                />
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-base">{r.title}</span>
                    <span className={`text-xs px-2 py-0.5 rounded font-semibold ${
                      r.priority_tier === 'High Priority' ? 'bg-emerald-500/20 text-emerald-400' :
                      r.priority_tier === 'Reconsider' ? 'bg-rose-500/20 text-rose-400' : 'bg-sky-500/20 text-sky-400'
                    }`}>{r.priority_tier}</span>
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">{r.recommended_format}</span>
                    <span className="text-xs text-slate-500">Confidence: {r.confidence}</span>
                  </div>
                  <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">{r.reasoning}</p>
                </div>
              </div>
              <div className="text-end shrink-0">
                <div className="text-2xl font-bold text-sky-500">{r.opportunity_score}</div>
                <div className="text-[11px] text-slate-500">Opportunity Score</div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs bg-slate-50 dark:bg-slate-950/60 p-3 rounded-lg">
              <div><strong>Opening Hook:</strong> {r.opening_hook}</div>
              <div><strong>Thumbnail Concept:</strong> {r.thumbnail_concept}</div>
              <details><summary className="cursor-pointer">Score components · 0–100</summary>
                {Object.entries(r.score_breakdown || {}).map(([key,value]) => <div key={key}>{key.replace(/_/g,' ')} · {String(value)}</div>)}
              </details>
              <div><strong>Supporting Evidence:</strong> {(r.supporting_evidence || []).join(' • ')}</div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span className="text-xs text-slate-500">Template: {r.recommended_template} • Effort: {r.estimated_effort} • Status: <strong>{r.status}</strong></span>
              <div className="flex gap-2">
                <button disabled={r.status === "in_production"} onClick={() => handleDecide(r.id, 'approved')} className="btn-secondary text-emerald-500"><Check className="h-3.5 w-3.5" /> Approve</button>
                <button disabled={r.status === "in_production"} onClick={() => handleDecide(r.id, 'rejected')} className="btn-secondary text-rose-500"><X className="h-3.5 w-3.5" /> Reject</button>
                <button
                  onClick={async () => {
                    const queued = await api.enqueueBatch([r.id], language, 'auto').catch(error => {setMsg(String(error)); return [];});
                    if (!queued.length) return;
                    onRefresh();
                    onNavigate('automation');
                  }}
                  disabled={r.status !== "approved"} title="Approve this topic before producing" className="btn-primary disabled:opacity-40"
                >
                  <Play className="h-3.5 w-3.5" /> Produce Now
                </button>
              </div>
            </div>
          </div>
        ))}
        {recommendations.length === 0 && (
          <div className="card text-center py-10 text-sm text-slate-500">
            <Sparkles className="h-8 w-8 mx-auto mb-2 text-sky-500" />
            Click "Generate Recommendations" to cluster your videos and compute ranked opportunities.
          </div>
        )}
      </div>
    </div>
  );
};
