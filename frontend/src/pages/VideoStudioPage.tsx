import React, { useEffect, useState } from 'react';
import { CheckCircle2, Film, Mic, Play, Plus, RefreshCw, Scissors, ShieldCheck, Upload } from 'lucide-react';
import { api } from '../api/client';

export const VideoStudioPage: React.FC<{ projects: any[]; onRefresh: () => void }> = ({ projects, onRefresh }) => {
  const [selectedId, setSelectedId] = useState<string>('');
  const [project, setProject] = useState<any>(null);
  const [templates, setTemplates] = useState<Record<string, any>>({});
  const [topic, setTopic] = useState('');
  const [category, setCategory] = useState('GPU & PC Hardware');
  const [template, setTemplate] = useState('gpu_tech_comparison');
  const [formatType, setFormatType] = useState('long_form');
  const [language, setLanguage] = useState('en');
  const [customNotes, setCustomNotes] = useState('');
  const [voiceProvider, setVoiceProvider] = useState('auto');
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState('');
  const [publishPkg, setPublishPkg] = useState<any>(null);

  useEffect(() => {
    api.getTemplates().then(setTemplates).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedId && projects.length > 0) setSelectedId(projects[0].id);
  }, [projects, selectedId]);

  const loadProject = async (pid: string) => {
    if (!pid) return;
    const p = await api.getProject(pid);
    setProject(p);
    api.getPublish(pid).then(setPublishPkg).catch(() => setPublishPkg(null));
  };

  useEffect(() => {
    if (selectedId) loadProject(selectedId).catch(() => {});
  }, [selectedId]);

  const runAction = async (label: string, fn: () => Promise<any>) => {
    setBusy(label);
    setMsg('');
    try {
      await fn();
      if (selectedId) await loadProject(selectedId);
      onRefresh();
      setMsg(`${label} completed successfully.`);
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setBusy('');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    setBusy('Creating project');
    try {
      const p = await api.createProject({ topic, category, template, format_type: formatType, language });
      setTopic('');
      setSelectedId(p.id);
      await loadProject(p.id);
      onRefresh();
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="space-y-6">
      {/* Create New Project Bar */}
      <form onSubmit={handleCreate} className="card grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
        <div className="md:col-span-2">
          <label className="block text-xs text-slate-500 mb-1">Video Topic</label>
          <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="e.g. RTX 3060 vs RX 6600 XT in 2026" className="input-field" required />
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Template</label>
          <select value={template} onChange={(e) => setTemplate(e.target.value)} className="input-field">
            {Object.entries(templates).map(([k, v]) => <option key={k} value={k}>{v.name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Format</label>
          <select value={formatType} onChange={(e) => setFormatType(e.target.value)} className="input-field">
            <option value="long_form">1080p Horizontal (16:9)</option>
            <option value="short">Vertical Short (9:16)</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Language</label>
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="input-field">
            <option value="en">English</option>
            <option value="ar-EG">Egyptian Arabic (مصري)</option>
            <option value="ar-SA">Modern Standard Arabic</option>
          </select>
        </div>
        <button type="submit" disabled={!!busy} className="btn-primary"><Plus className="h-4 w-4" /> New Project</button>
      </form>

      {msg && <div className="card border-sky-500/40 text-sm text-sky-400">{msg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Project Sidebar */}
        <div className="card space-y-2">
          <h4 className="font-semibold text-sm">Projects ({projects.length})</h4>
          {projects.map((p) => (
            <button
              key={p.id}
              onClick={() => setSelectedId(p.id)}
              className={`w-full text-start p-2.5 rounded-lg text-xs border transition ${
                p.id === selectedId
                  ? 'border-sky-500 bg-sky-500/10'
                  : 'border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              <div className="font-semibold truncate">{p.title}</div>
              <div className="text-slate-500 mt-0.5">{p.stage} • {p.format} • {p.language}</div>
            </button>
          ))}
        </div>

        {/* Active Project Workspace */}
        <div className="lg:col-span-3 space-y-5">
          {!project ? (
            <div className="card text-center py-12 text-sm text-slate-500">Create or select a video project to start production.</div>
          ) : (
            <>
              <div className="card space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h4 className="text-lg font-bold">{project.title}</h4>
                    <div className="text-xs text-slate-500">
                      ID: {project.id} • {project.resolution} @ {project.fps}fps • Stage: <strong>{project.stage}</strong> • Status: <strong>{project.status}</strong>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => runAction('Full End-to-End Production', () => api.produceAll(project.id, voiceProvider))}
                      disabled={!!busy}
                      className="btn-primary bg-emerald-600 hover:bg-emerald-500"
                    >
                      <Play className="h-4 w-4" /> {busy ? busy : 'Produce Complete MP4'}
                    </button>
                    {project.format === 'long_form' && project.scenes?.length > 0 && (
                      <button
                        onClick={() => runAction('Extract Vertical Short', () => api.extractShort(project.id, true))}
                        disabled={!!busy}
                        className="btn-secondary"
                      >
                        <Scissors className="h-4 w-4" /> Extract Short
                      </button>
                    )}
                  </div>
                </div>

                {/* Step Controls */}
                <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <button onClick={() => runAction('Research', () => api.runResearch(project.id, customNotes))} disabled={!!busy} className="btn-secondary">1. Research & Sources</button>
                  <button onClick={() => runAction('Script', () => api.generateScript(project.id))} disabled={!!busy} className="btn-secondary">2. Generate Script</button>
                  <button onClick={() => runAction('Scene Plan', () => api.planScenes(project.id))} disabled={!!busy} className="btn-secondary">3. Plan Scenes</button>
                  <select value={voiceProvider} onChange={(e) => setVoiceProvider(e.target.value)} className="input-field max-w-[160px] py-1.5 text-xs">
                    <option value="auto">TTS: Auto (Edge → SAPI)</option>
                    <option value="edge_tts">Edge Neural TTS</option>
                    <option value="windows_sapi">Windows SAPI Offline</option>
                  </select>
                  <button onClick={() => runAction('Voiceover', () => api.generateVoice(project.id, { provider: voiceProvider }))} disabled={!!busy} className="btn-secondary"><Mic className="h-3.5 w-3.5" /> 4. Voice & SRT</button>
                  <button onClick={() => runAction('Render MP4', () => api.renderVideo(project.id))} disabled={!!busy} className="btn-primary"><Film className="h-3.5 w-3.5" /> 5. Render MP4</button>
                  <button onClick={() => runAction('QA Check', () => api.runQa(project.id))} disabled={!!busy} className="btn-secondary"><ShieldCheck className="h-3.5 w-3.5" /> 6. Run QA</button>
                </div>

                {/* Research Notes */}
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Creator Research Notes / Verified Specs & Egyptian Prices (Optional)</label>
                  <textarea
                    rows={2}
                    value={customNotes}
                    onChange={(e) => setCustomNotes(e.target.value)}
                    placeholder="Paste verified FPS benchmarks, specs, or EGP store prices here so they are cited in sources.json..."
                    className="input-field"
                  />
                  {project.sources?.length > 0 && (
                    <div className="text-xs text-slate-500 mt-1">
                      Sources Manifest: {project.sources.length} source(s) documented ({project.sources.map((s: any) => s.title).join(', ')}).
                    </div>
                  )}
                </div>

                {/* Script Editor */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="text-xs font-semibold text-slate-500">Script Editor</label>
                    <button
                      onClick={() => runAction('Save Script', () => api.updateScript(project.id, project.script_text || ''))}
                      className="text-xs text-sky-400 hover:underline"
                    >
                      Save Script
                    </button>
                  </div>
                  <textarea
                    rows={6}
                    value={project.script_text || ''}
                    onChange={(e) => setProject({ ...project, script_text: e.target.value })}
                    className="input-field font-mono text-xs"
                  />
                </div>
              </div>

              {/* Audio & Video Preview */}
              {(project.audio_path || project.output_video_path) && (
                <div className="card grid grid-cols-1 md:grid-cols-2 gap-4">
                  {project.audio_path && (
                    <div className="space-y-2">
                      <h5 className="font-semibold text-sm">Narration Preview ({project.voice_provider})</h5>
                      <audio controls className="w-full" src={`/api/studio/media/${project.id}/audio/voiceover.wav?v=${project.updated_at}`} />
                      <label className="btn-secondary cursor-pointer text-xs">
                        <Upload className="h-3.5 w-3.5" /> Replace with Manual Recording
                        <input
                          type="file"
                          accept=".wav,.mp3,.m4a"
                          className="hidden"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) runAction('Upload Manual Voice', () => api.uploadManualVoice(project.id, f));
                          }}
                        />
                      </label>
                    </div>
                  )}
                  {project.output_video_path && (
                    <div className="space-y-2">
                      <h5 className="font-semibold text-sm">Rendered Video Preview (MP4)</h5>
                      <video controls className="w-full rounded-lg border border-slate-800 max-h-64 bg-black" src={`/api/studio/media/${project.id}/final_video.mp4?v=${project.updated_at}`} />
                    </div>
                  )}
                </div>
              )}

              {/* Scene Editor */}
              {project.scenes?.length > 0 && (
                <div className="card space-y-3">
                  <h5 className="font-semibold text-sm">Scene Timeline & Individual Re-Render ({project.scenes.length} Scenes)</h5>
                  <div className="space-y-2">
                    {project.scenes.map((sc: any) => (
                      <div key={sc.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
                        <div className="flex-1 min-w-[200px]">
                          <div className="font-semibold">#{sc.scene_index + 1} {sc.heading} ({sc.duration_sec}s • {sc.visual_type} • {sc.camera_motion})</div>
                          <div className="text-slate-500 line-clamp-2 mt-0.5">{sc.narration}</div>
                        </div>
                        <button
                          onClick={() => runAction(`Re-render Scene #${sc.scene_index + 1}`, () => api.rerenderScene(project.id, sc.id))}
                          disabled={!!busy}
                          className="btn-secondary py-1 px-2.5 text-xs"
                        >
                          <RefreshCw className="h-3 w-3" /> Re-Render Scene
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* QA Report & Publishing Approval Gate */}
              {project.qa_report?.checked_at && (
                <div className="card space-y-3">
                  <div className="flex items-center justify-between">
                    <h5 className="font-semibold text-sm flex items-center gap-2">
                      <CheckCircle2 className={`h-4 w-4 ${project.qa_report.passed ? 'text-emerald-500' : 'text-rose-500'}`} />
                      Quality Assurance Report: {project.qa_report.passed ? 'PASSED' : 'BLOCKED'} ({project.qa_report.score_pct}%)
                    </h5>
                    <div className="flex gap-2">
                      <button
                        onClick={() => runAction('Prepare Publishing Package', () => api.preparePublish(project.id, { privacy_status: 'private' }))}
                        className="btn-secondary text-xs"
                      >
                        Prepare Publish Package
                      </button>
                      {publishPkg && publishPkg.approval_status !== 'approved' && (
                        <button onClick={() => runAction('Approve Publishing', () => api.approvePublish(project.id))} className="btn-primary text-xs">
                          Explicitly Approve Publishing
                        </button>
                      )}
                      {publishPkg && publishPkg.approval_status === 'approved' && (
                        <button onClick={() => runAction('Upload to YouTube', () => api.uploadToYoutube(project.id))} className="btn-primary bg-emerald-600 text-xs">
                          Upload via Official YouTube API
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                    {(project.qa_report.checks || []).map((c: any, idx: number) => (
                      <div key={idx} className={`p-2 rounded border ${c.passed ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-amber-500/30 bg-amber-500/10'}`}>
                        <div className="font-semibold">{c.passed ? '✓' : '⚠'} {c.name}</div>
                        <div className="text-slate-500">{c.detail}</div>
                      </div>
                    ))}
                  </div>
                  {publishPkg && (
                    <div className="text-xs text-slate-400 pt-1">
                      Publishing Gate: <strong>{publishPkg.approval_status}</strong> • Privacy: {publishPkg.privacy_status} • Upload: {publishPkg.upload_status}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
