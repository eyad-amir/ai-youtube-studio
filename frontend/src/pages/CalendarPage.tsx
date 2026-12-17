import React, { useState } from 'react';
import { Calendar as CalIcon, RefreshCw, Trash2 } from 'lucide-react';
import { api } from '../api/client';

export const CalendarPage: React.FC<{ entries: any[]; onRefresh: () => void }> = ({ entries, onRefresh }) => {
  const [goal, setGoal] = useState('subscriber_growth');
  const [horizon, setHorizon] = useState(30);
  const [longWk, setLongWk] = useState(1);
  const [shortWk, setShortWk] = useState(2);
  const [loading, setLoading] = useState(false);

  const handleGenerate = async () => {
    setLoading(true);
    try {
      await api.generateCalendar({ horizon_days: horizon, goal, long_form_per_week: longWk, shorts_per_week: shortWk });
      onRefresh();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="card flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs text-slate-500 mb-1">Primary Goal</label>
          <select value={goal} onChange={(e) => setGoal(e.target.value)} className="input-field">
            <option value="subscriber_growth">Subscriber Growth</option>
            <option value="watch_time">Watch Time</option>
            <option value="audience_retention">Audience Retention</option>
            <option value="monetization_readiness">Monetization Readiness</option>
            <option value="content_consistency">Content Consistency</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Horizon</label>
          <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="input-field">
            <option value={7}>Weekly (7 days)</option>
            <option value={14}>Bi-Weekly (14 days)</option>
            <option value={30}>Monthly (30 days)</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Long-Form / Week</label>
          <input type="number" min={1} max={5} value={longWk} onChange={(e) => setLongWk(Number(e.target.value))} className="input-field w-24" />
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Shorts / Week</label>
          <input type="number" min={0} max={7} value={shortWk} onChange={(e) => setShortWk(Number(e.target.value))} className="input-field w-24" />
        </div>
        <button onClick={handleGenerate} disabled={loading} className="btn-primary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Auto-Generate Calendar
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {entries.map((e) => (
          <div key={e.id} className="card space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-sky-400 flex items-center gap-1"><CalIcon className="h-3.5 w-3.5" /> {e.scheduled_date}</span>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">{e.format}</span>
            </div>
            <div className="font-semibold text-sm">{e.title}</div>
            <div className="text-xs text-slate-500">{e.category} • {e.series_name}</div>
            <div className="flex items-center justify-between pt-2">
              <select
                value={e.status}
                onChange={(ev) => api.updateCalendarEntry(e.id, { status: ev.target.value }).then(onRefresh)}
                className="input-field max-w-[140px] py-1 text-xs"
              >
                <option value="planned">Planned</option>
                <option value="approved">Approved</option>
                <option value="in_production">In Production</option>
                <option value="scheduled">Scheduled</option>
                <option value="published">Published</option>
              </select>
              <button onClick={() => api.deleteCalendarEntry(e.id).then(onRefresh)} className="btn-secondary text-rose-500 py-1 px-2">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
