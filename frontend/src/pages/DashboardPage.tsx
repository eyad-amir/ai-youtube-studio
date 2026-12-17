import React from 'react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid
} from 'recharts';
import { AlertTriangle, CheckCircle2, Film, Play, Sparkles, TrendingUp, Users, Clock } from 'lucide-react';
import { PageId } from '../components/Layout';
import { TRANSLATIONS, UiLang } from '../i18n';

interface Props {
  analytics: any;
  projects: any[];
  jobs: any[];
  recommendations: any[];
  calendar: any[];
  hardware: any;
  lang: UiLang;
  onNavigate: (p: PageId) => void;
  onLoadDemo: () => void;
  onRefresh: () => void;
}

export const DashboardPage: React.FC<Props> = ({
  analytics, projects, jobs, recommendations, calendar, hardware, lang, onNavigate, onLoadDemo
}) => {
  const t = TRANSLATIONS[lang];

  if (!analytics?.connected) {
    return (
      <div className="card max-w-2xl mx-auto text-center space-y-4 py-10">
        <Sparkles className="h-12 w-12 text-sky-500 mx-auto" />
        <h3 className="text-xl font-bold">{lang === 'ar' ? 'إعداد الاستوديو' : 'Set up your studio'}</h3>
        <ol className="text-start space-y-3 text-sm">
          <li>1. FFmpeg · {hardware?.ffmpeg?.available ? '✓' : 'Check installation'} · {hardware?.active_profile || 'Checking resources…'}</li>
          <li>2. {lang === 'ar' ? 'اختر مجلد المشاريع واضبط النموذج المحلي الاختياري في الإعدادات.' : 'Choose project storage and an optional local model in Settings.'}</li>
          <li>3. {lang === 'ar' ? 'اربط القناة أو استورد ملف CSV من استوديو يوتيوب.' : 'Connect and sync YouTube or import a Studio CSV.'}</li>
          <li>4. {lang === 'ar' ? 'راجع تحليل القناة ثم اختر فكرة وأنشئ أول مشروع.' : 'Run Channel Audit, review Strategy, then start a Video Studio project.'}</li>
        </ol>
        <p className="text-sm text-slate-600 dark:text-slate-400">{t.noChannel}</p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <button onClick={() => onNavigate('settings')} className="btn-primary">{t.goSettings}</button>
          <button onClick={onLoadDemo} className="btn-secondary">{t.loadDemo}</button>
        </div>
      </div>
    );
  }

  const kpis = analytics.kpis || {};
  const topRecs = recommendations.slice(0, 4);
  const upcoming = calendar.slice(0, 5);
  const recentVideos = (analytics.videos || []).slice(0, 6);

  return (
    <div className="space-y-6">
      <div className="card text-sm" role="status">
        <strong>{analytics.is_demo ? 'DEMO · Sample data' : analytics.data_source}</strong>
        {' · '}{lang === 'ar' ? 'آخر تحديث' : 'Last import'} <bdi>{analytics.channel?.last_synced_at ? new Date(analytics.channel.last_synced_at).toLocaleString(lang === 'ar' ? 'ar-EG' : 'en-GB') : '—'}</bdi>
        <details><summary className="cursor-pointer">Metric availability</summary>
          {Object.entries(analytics.data_availability || {}).map(([key,value]) => <p key={key}>{key.replace(/_/g,' ')} · {String(value).replace(/_/g,' ')}</p>)}
        </details>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-2xl font-bold">{analytics.channel?.title}</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Source: {analytics.data_source} • {analytics.channel?.handle} • Synced {analytics.channel?.last_synced_at?.slice(0, 16)}
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => onNavigate('audit')} className="btn-secondary">Channel Audit</button>
          <button onClick={() => onNavigate('studio')} className="btn-primary"><Film className="h-4 w-4" /> Open Video Studio</button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="card">
          <div className="flex items-center justify-between text-xs text-slate-500"><span>Subscribers</span><Users className="h-4 w-4 text-sky-500" /></div>
          <div className="text-2xl font-bold mt-2">{kpis.subscriber_count?.toLocaleString() ?? '—'}</div>
          <div className="text-xs text-emerald-500 mt-1">{kpis.subscribers_gained == null ? 'Subscriber gains unavailable' : '+' + kpis.subscribers_gained + ' tracked in library'}</div>
        </div>
        <div className="card">
          <div className="flex items-center justify-between text-xs text-slate-500"><span>Tracked Views</span><TrendingUp className="h-4 w-4 text-indigo-500" /></div>
          <div className="text-2xl font-bold mt-2">{(kpis.filtered_views || 0).toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">{kpis.filtered_video_count || 0} videos analyzed</div>
        </div>
        <div className="card">
          <div className="flex items-center justify-between text-xs text-slate-500"><span>Watch Time</span><Clock className="h-4 w-4 text-emerald-500" /></div>
          <div className="text-2xl font-bold mt-2">{kpis.watch_time_hours == null ? '—' : kpis.watch_time_hours.toLocaleString() + ' hrs'}</div>
          <div className="text-xs text-slate-500 mt-1">Avg CTR: {kpis.avg_ctr_percent != null ? `${kpis.avg_ctr_percent}%` : 'CSV required'}</div>
        </div>
        <div className="card">
          <div className="flex items-center justify-between text-xs text-slate-500"><span>Studio Queue</span><Play className="h-4 w-4 text-amber-500" /></div>
          <div className="text-2xl font-bold mt-2">{projects.length} Projects</div>
          <div className="text-xs text-slate-500 mt-1">{jobs.filter(j => j.status === 'queued' || j.status === 'running').length} active background jobs</div>
        </div>
      </div>

      {/* Alerts */}
      {hardware?.storage?.low_disk_alert && (
        <div className="card border-amber-500/40 bg-amber-500/10 flex items-center gap-3 text-sm">
          <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0" />
          <div>
            <strong>Storage Alert:</strong> Current projects drive has only {hardware.storage.free_gb} GB free.
            Change Projects Directory to <code className="px-1 bg-slate-800 text-amber-300 rounded">{hardware.storage.recommended_drive}\AIYouTubeStudio\projects</code> in Settings.
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Category Velocity Chart */}
        <div className="card">
          <h4 className="font-semibold mb-4">Category Performance (Avg Views / Day)</h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.category_breakdown || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                <Bar dataKey="avg_views_per_day" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Recommended Next Videos */}
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold">Top Recommended Actions</h4>
            <button onClick={() => onNavigate('strategy')} className="text-xs text-sky-500 hover:underline">View Strategy</button>
          </div>
          {topRecs.length === 0 ? (
            <p className="text-sm text-slate-500">Open Content Strategy to generate personalized recommendations from your analytics.</p>
          ) : (
            topRecs.map((r) => (
              <div key={r.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-medium truncate">{r.title}</div>
                  <div className="text-xs text-slate-500">{r.category} • {r.recommended_format} • {r.priority_tier}</div>
                </div>
                <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-sky-500/15 text-sky-400 shrink-0">{r.opportunity_score}</span>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Recent Videos & Upcoming Calendar */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card">
          <h4 className="font-semibold mb-3">Recent Videos</h4>
          <div className="space-y-2">
            {recentVideos.map((v: any) => (
              <div key={v.id} className="flex items-center justify-between text-sm py-2 border-b border-slate-100 dark:border-slate-800 last:border-0">
                <div className="min-w-0 pe-3">
                  <div className="font-medium truncate">{v.title}</div>
                  <div className="text-xs text-slate-500">{v.detected_topic} • {v.format}</div>
                </div>
                <div className="text-end shrink-0">
                  <div className="font-semibold">{v.views.toLocaleString()}</div>
                  <div className="text-xs text-slate-500">{v.views_per_day}/day</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-semibold">Upcoming Content Calendar</h4>
            <button onClick={() => onNavigate('calendar')} className="text-xs text-sky-500 hover:underline">Manage</button>
          </div>
          {upcoming.length === 0 ? (
            <p className="text-sm text-slate-500">No calendar entries yet. Generate a monthly plan in Content Calendar.</p>
          ) : (
            <div className="space-y-2">
              {upcoming.map((c: any) => (
                <div key={c.id} className="flex items-center justify-between text-sm py-2 border-b border-slate-100 dark:border-slate-800 last:border-0">
                  <div className="min-w-0 pe-3">
                    <div className="font-medium truncate">{c.title}</div>
                    <div className="text-xs text-slate-500">{c.scheduled_date} • {c.format}</div>
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400">
                    <CheckCircle2 className="h-3 w-3" /> {c.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
