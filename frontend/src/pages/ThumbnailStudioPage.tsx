import React, { useEffect, useState } from 'react';
import { CheckCircle2, Sparkles } from 'lucide-react';
import { api } from '../api/client';

export const ThumbnailStudioPage: React.FC<{ projects: any[]; onRefresh: () => void }> = ({ projects, onRefresh }) => {
  const [projectId, setProjectId] = useState('');
  const [project, setProject] = useState<any>(null);
  const [headline, setHeadline] = useState('');
  const [subtext, setSubtext] = useState('');
  const [brandName, setBrandName] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!projectId && projects.length > 0) setProjectId(projects[0].id);
  }, [projects, projectId]);

  const load = async (pid: string) => {
    if (!pid) return;
    const p = await api.getProject(pid);
    setProject(p);
    if (!headline) setHeadline(p.title.slice(0, 42));
  };

  useEffect(() => { if (projectId) load(projectId).catch(() => {}); }, [projectId]);

  const handleGenerate = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      await api.generateThumbnails(projectId, { headline, subtext, brand_name: brandName });
      await load(projectId);
      onRefresh();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="card grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <div>
          <label className="block text-xs text-slate-500 mb-1">Project</label>
          <select value={projectId} onChange={(e) => { setProjectId(e.target.value); setHeadline(''); }} className="input-field">
            {projects.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="block text-xs text-slate-500 mb-1">Thumbnail Headline (English or Arabic)</label>
          <input value={headline} onChange={(e) => setHeadline(e.target.value)} className="input-field" placeholder="3-5 punchy words" />
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Subtext / Badge</label>
          <input value={subtext} onChange={(e) => setSubtext(e.target.value)} className="input-field" placeholder="e.g. 2026 Verified Data" />
        </div>
        <button onClick={handleGenerate} disabled={loading || !projectId} className="btn-primary">
          <Sparkles className="h-4 w-4" /> Generate 6 Variants
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {(project?.thumbnails || []).map((th: any) => {
          const fname = th.file_path.split(/[\\/]/).pop();
          return (
            <div key={th.id} className={`card p-3 space-y-3 ${th.is_selected ? 'ring-2 ring-emerald-500' : ''}`}>
              <img
                src={`/api/studio/media/${project.id}/thumbnails/${fname}?t=${th.id}`}
                alt={th.headline}
                className="w-full aspect-video object-cover rounded-lg border border-slate-800"
              />
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-semibold text-sm capitalize">{th.style.replace('_', ' ')}</div>
                  <div className="text-xs text-slate-500">Readability Heuristic: <strong>{th.heuristic_score}/100</strong></div>
                </div>
                {th.is_selected ? (
                  <span className="inline-flex items-center gap-1 text-xs text-emerald-400 font-semibold"><CheckCircle2 className="h-4 w-4" /> Selected</span>
                ) : (
                  <button onClick={() => api.selectThumbnail(th.id).then(() => load(projectId))} className="btn-secondary text-xs py-1">Select</button>
                )}
              </div>
              <div className="text-[11px] text-slate-500">{th.heuristic_breakdown?.disclaimer}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
