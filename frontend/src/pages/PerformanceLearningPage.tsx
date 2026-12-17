import React, { useEffect, useState } from 'react';
import { Brain, RefreshCw } from 'lucide-react';
import { api } from '../api/client';

export const PerformanceLearningPage: React.FC = () => {
  const [data, setData] = useState<any>({ snapshots: [], lessons: [], follow_up_opportunities: [] });
  const [loading, setLoading] = useState(false);

  const load = () => api.getLearning().then(setData).catch(() => {});
  useEffect(() => { load(); }, []);

  const handleRun = async () => {
    setLoading(true);
    try {
      await api.runLearningCycle();
      load();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-xl font-bold flex items-center gap-2"><Brain className="h-5 w-5 text-sky-500" /> Continuous Performance Learning</h3>
          <p className="text-xs text-slate-500">{data.guardrail_note || 'Compares 24h / 7d / 30d video performance against historical peer baselines with explicit confidence guardrails.'}</p>
        </div>
        <button onClick={handleRun} disabled={loading} className="btn-primary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Run Performance Evaluation Cycle
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card space-y-3">
          <h4 className="font-semibold">Extracted Lessons & Strategy History ({data.lessons?.length || 0})</h4>
          {(data.lessons || []).length === 0 ? (
            <p className="text-sm text-slate-500">Run a performance evaluation cycle to generate statistically grounded lessons from your videos.</p>
          ) : (
            data.lessons.map((l: any) => (
              <div key={l.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 space-y-1 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sky-400">{l.category}</span>
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">n={l.sample_size} • {l.confidence} confidence</span>
                </div>
                <p className="font-medium text-sm">{l.observation}</p>
                <p className="text-slate-400"><strong>Lesson:</strong> {l.lesson}</p>
                <p className="text-emerald-400"><strong>Action:</strong> {l.recommended_action}</p>
              </div>
            ))
          )}
        </div>

        <div className="card space-y-3">
          <h4 className="font-semibold">24h / 7d / 30d Performance Snapshots</h4>
          <div className="space-y-2">
            {(data.snapshots || []).map((s: any) => (
              <div key={s.id} className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800/70 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold">Video {s.video_id} ({s.interval_label})</div>
                  <div className="text-slate-500">Views: {s.views.toLocaleString()} • Subs: +{s.subscribers_gained} • CTR: {s.ctr_percent != null ? `${s.ctr_percent}%` : 'N/A'}</div>
                </div>
                <span className={`font-bold text-sm ${s.performance_ratio >= 1.2 ? 'text-emerald-400' : s.performance_ratio <= 0.7 ? 'text-amber-400' : 'text-sky-400'}`}>
                  {s.performance_ratio}x
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
