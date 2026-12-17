import React, { useState } from 'react';
import { CheckCircle2, AlertCircle, RefreshCw, Sparkles } from 'lucide-react';
import { api } from '../api/client';

export const ChannelAuditPage: React.FC<{ audit: any; onRefresh: () => void }> = ({ audit, onRefresh }) => {
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');

  const handleRun = async () => {
    setLoading(true);
    setErr('');
    try {
      await api.runAudit();
      onRefresh();
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-xl font-bold">Comprehensive Channel Audit</h3>
          <p className="text-xs text-slate-500">Every finding explicitly distinguishes Observed Facts vs Hypotheses with confidence ratings.</p>
        </div>
        <button onClick={handleRun} disabled={loading} className="btn-primary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Run Fresh Channel Audit
        </button>
      </div>
      {err && <div className="card border-rose-500/50 text-rose-400 text-sm">{err}</div>}

      {!audit ? (
        <div className="card text-center py-10 text-sm text-slate-500">Click "Run Fresh Channel Audit" to evaluate your connected channel.</div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="card"><div className="text-xs text-slate-500">Videos Audited</div><div className="text-2xl font-bold mt-1">{audit.sample_size_videos}</div></div>
            <div className="card"><div className="text-xs text-slate-500">Branding Completeness</div><div className="text-2xl font-bold mt-1">{audit.branding?.score_pct}%</div></div>
            <div className="card"><div className="text-xs text-slate-500">Upload Consistency</div><div className="text-2xl font-bold mt-1 capitalize">{audit.upload_schedule?.consistency}</div><div className="text-xs text-slate-500">Avg gap: {audit.upload_schedule?.avg_days_between_uploads ?? 'N/A'} days</div></div>
            <div className="card"><div className="text-xs text-slate-500">CTR / Impressions</div><div className="text-lg font-bold mt-1">{audit.data_transparency?.ctr_impressions_present ? 'Imported' : 'CSV Needed'}</div></div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card space-y-3">
              <h4 className="font-semibold flex items-center gap-2 text-emerald-500"><CheckCircle2 className="h-4 w-4" /> What the Channel Is Doing Well</h4>
              {(audit.strengths || []).map((s: any, i: number) => (
                <div key={i} className="p-3 rounded-lg bg-emerald-500/5 border border-emerald-500/20 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm">{s.title}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-200">{s.evidence_type} • {s.confidence}</span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{s.supporting_data}</p>
                </div>
              ))}
            </div>

            <div className="card space-y-3">
              <h4 className="font-semibold flex items-center gap-2 text-amber-500"><AlertCircle className="h-4 w-4" /> Weaknesses & Improvement Gaps</h4>
              {(audit.weaknesses || []).map((w: any, i: number) => (
                <div key={i} className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/20 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm">{w.title}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-200">{w.evidence_type} • {w.confidence}</span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{w.supporting_data}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h4 className="font-semibold mb-3">Content Category Verdicts</h4>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="text-start py-2">Category</th>
                    <th className="text-end py-2">Videos</th>
                    <th className="text-end py-2">Avg Views/Day</th>
                    <th className="text-end py-2">vs Median</th>
                    <th className="text-end py-2">Subs / 1k</th>
                    <th className="text-start py-2 ps-4">Verdict</th>
                  </tr>
                </thead>
                <tbody>
                  {(audit.category_verdicts || []).map((c: any) => (
                    <tr key={c.category} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 font-medium">{c.category}</td>
                      <td className="py-2 text-end">{c.video_count}</td>
                      <td className="py-2 text-end">{c.avg_views_per_day}</td>
                      <td className="py-2 text-end">{c.relative_to_channel_median}x</td>
                      <td className="py-2 text-end">{c.subscriber_conversion_per_1k}</td>
                      <td className="py-2 ps-4"><span className="px-2 py-0.5 rounded text-xs bg-sky-500/15 text-sky-400">{c.recommendation}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card space-y-2">
              <h4 className="font-semibold flex items-center gap-2"><Sparkles className="h-4 w-4 text-sky-500" /> Niche Consistency Assessment</h4>
              <p className="text-sm">{audit.niche_focus?.explanation}</p>
              <div className="text-xs text-slate-500">Type: {audit.niche_focus?.evidence_type} • Confidence: {audit.niche_focus?.confidence}</div>
            </div>
            <div className="card space-y-2">
              <h4 className="font-semibold">Sequel & Title/Thumbnail Opportunities</h4>
              {(audit.sequel_and_revival_candidates || []).slice(0, 3).map((s: any) => (
                <div key={s.video_id} className="text-xs p-2 rounded bg-slate-100 dark:bg-slate-800">
                  <div className="font-semibold">{s.title}</div>
                  <div className="text-slate-500">{s.reason}</div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
