import React from 'react';
import { Pause, Play, RefreshCw, ShieldAlert, Square } from 'lucide-react';
import { api } from '../api/client';

export const AutomationCenterPage: React.FC<{ status: any; jobs: any[]; schedules: any[]; onRefresh: () => void }> = ({
  status, jobs, schedules, onRefresh
}) => {
  const handleControl = async (action: string, mode?: string) => {
    await api.automationControl(action, mode);
    onRefresh();
  };

  return (
    <div className="space-y-6">
      <div className="card space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-bold">Automation Orchestrator</h3>
            <p className="text-xs text-slate-500">{status?.local_execution_notice}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={status?.mode || 'semi_automatic'}
              onChange={(e) => handleControl('mode', e.target.value)}
              className="input-field max-w-[190px]"
            >
              <option value="manual">Manual Mode</option>
              <option value="semi_automatic">Semi-Automatic Mode</option>
              <option value="autonomous">Autonomous Mode (Capped)</option>
            </select>
            <button onClick={() => handleControl(status?.paused ? 'resume' : 'pause')} className="btn-secondary">
              {status?.paused ? <><Play className="h-4 w-4" /> Resume</> : <><Pause className="h-4 w-4" /> Pause</>}
            </button>
            <button onClick={() => handleControl('emergency_stop')} className="btn-danger">
              <Square className="h-4 w-4" /> Emergency Stop
            </button>
          </div>
        </div>
        <div className="flex flex-wrap gap-4 text-xs text-slate-400">
          <span>Worker: <strong>{status?.worker_alive ? 'Running (Sequential 4GB VRAM Safe)' : 'Stopped'}</strong></span>
          <span>Publish Approval Required: <strong>{status?.require_publish_approval ? 'Yes (Protected)' : 'No'}</strong></span>
          <span>Daily Cap: <strong>{status?.max_daily_videos} videos/day</strong></span>
        </div>
      </div>

      {/* Scheduled Workflows */}
      <div className="card space-y-3">
        <h4 className="font-semibold">Scheduled Local Workflows (Daily / Weekly / Monthly)</h4>
        <div className="space-y-2">
          {schedules.map((s) => (
            <div key={s.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 text-sm">
              <div>
                <div className="font-medium">{s.name}</div>
                <div className="text-xs text-slate-500">Cadence: {s.cadence} • Cron: <code>{s.cron_expr}</code> • Last Status: {s.last_status}</div>
              </div>
              <div className="flex items-center gap-2">
                <button onClick={() => api.toggleSchedule(s.id, !s.enabled).then(onRefresh)} className="btn-secondary text-xs">
                  {s.enabled ? 'Enabled' : 'Disabled'}
                </button>
                <button onClick={() => api.triggerSchedule(s.id).then(onRefresh)} className="btn-primary text-xs">
                  <RefreshCw className="h-3.5 w-3.5" /> Run Now
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Persistent Job Queue */}
      <div className="card space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="font-semibold">Persistent Production & Background Job Queue ({jobs.length})</h4>
          <button onClick={onRefresh} className="btn-secondary text-xs"><RefreshCw className="h-3.5 w-3.5" /> Refresh</button>
        </div>
        {jobs.length === 0 ? (
          <p className="text-sm text-slate-500">No background jobs yet. Queue batch videos from Content Strategy or trigger a schedule above.</p>
        ) : (
          <div className="space-y-2">
            {jobs.map((j) => (
              <div key={j.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 space-y-1.5 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold">{j.job_type}</span>
                    <span className="text-xs text-slate-500 ms-2">{j.id} {j.project_id ? `• ${j.project_id}` : ''}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs px-2 py-0.5 rounded bg-sky-500/15 text-sky-400 font-semibold">{j.status} ({Math.round(j.progress_pct)}%)</span>
                    {j.status === 'queued' && (
                      <button onClick={() => api.controlJob(j.id, 'pause').then(onRefresh)} className="btn-secondary py-1 px-2 text-xs">Pause</button>
                    )}
                    {(j.status === 'paused' || j.status === 'failed') && (
                      <button onClick={() => api.controlJob(j.id, 'resume').then(onRefresh)} className="btn-secondary py-1 px-2 text-xs">Resume</button>
                    )}
                    {j.status !== 'completed' && j.status !== 'canceled' && (
                      <button onClick={() => api.controlJob(j.id, 'cancel').then(onRefresh)} className="btn-secondary py-1 px-2 text-xs text-rose-500">Cancel</button>
                    )}
                  </div>
                </div>
                <div className="w-full h-1.5 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
                  <div className="h-full bg-sky-500 transition-all" style={{ width: `${Math.min(100, j.progress_pct || 0)}%` }} />
                </div>
                {j.error_message && (
                  <div className="text-xs text-rose-400 flex items-center gap-1"><ShieldAlert className="h-3.5 w-3.5" /> {j.error_message}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
