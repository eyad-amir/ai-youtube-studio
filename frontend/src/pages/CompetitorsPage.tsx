import React, { useEffect, useState } from 'react';
import { Plus, RefreshCw, Trash2, TrendingUp } from 'lucide-react';
import { api } from '../api/client';

export const CompetitorsPage: React.FC = () => {
  const [data, setData] = useState<any>({ competitors: [], content_gaps: [], title_patterns: [], trends: [] });
  const [name, setName] = useState('');
  const [handle, setHandle] = useState('');
  const [topics, setTopics] = useState('');
  const [subs, setSubs] = useState(0);
  const [message, setMessage] = useState('');
  const [ids,setIds] = useState<Record<string,string>>({});
  const fetchFeed = async (id:string) => {
    try {
      const result = await api.fetchCompetitorRss(id,ids[id] || '');
      setMessage(result.error || (result.cached ? 'Already refreshed in the past 30 minutes.' : 'Imported ' + result.imported + ' public uploads.'));
      await load();
    } catch(error) { setMessage(String(error)); }
  };
  const [loading, setLoading] = useState(false);

  const load = () => api.getCompetitors().then(setData).catch(() => {});
  useEffect(() => { load(); }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    await api.addCompetitor({
      name,
      handle,
      subscriber_count: subs,
      topics: topics.split(',').map((s) => s.trim()).filter(Boolean),
    });
    setName('');
    setHandle('');
    setTopics('');
    load();
  };

  const handleTrends = async () => {
    setLoading(true);
    try {
      const trends = await api.discoverTrends();
      setMessage(trends.length ? 'Showing stored public headlines.' : 'No public headlines available. Check the connection and channel categories.');
      load();
    } catch(error) { setMessage(String(error)); } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {message && <div role="status" className="card text-sm">{message}</div>}
      <div className="card text-xs text-slate-400 bg-slate-900/50">
        {data.privacy_notice || 'Competitor intelligence analyzes strictly public channel metadata & public feeds.'}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form onSubmit={handleAdd} className="card space-y-3">
          <h4 className="font-semibold">Add Public Competitor Channel</h4>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Channel Name" className="input-field" required />
          <input value={handle} onChange={(e) => setHandle(e.target.value)} placeholder="@handle (optional)" className="input-field" />
          <input value={topics} onChange={(e) => setTopics(e.target.value)} placeholder="Topics (comma separated)" className="input-field" />
          <input type="number" value={subs} onChange={(e) => setSubs(Number(e.target.value))} placeholder="Public Subscribers" className="input-field" />
          <button type="submit" className="btn-primary w-full"><Plus className="h-4 w-4" /> Track Competitor</button>
        </form>

        <div className="card lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold">Tracked Competitors ({data.competitors?.length || 0})</h4>
          </div>
          {(data.competitors || []).length === 0 ? (
            <p className="text-sm text-slate-500">Add competitor channels to compare public upload cadence, topics, and content gaps.</p>
          ) : (
            <div className="space-y-3">
              {data.competitors.map((c: any) => (
                <div key={c.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
                  <div>
                    <div className="font-semibold">{c.name} <span className="text-xs text-slate-500">{c.handle}</span></div>
                    <div className="text-xs text-slate-500">
                      Subs: {c.subscriber_count ? c.subscriber_count.toLocaleString() : "—"} • Avg public views: {c.avg_views ? Math.round(c.avg_views).toLocaleString() : "—"} • Topics: {(c.topics || []).join(', ')}
                    </div>
                  </div>
                  <div>
                    <input className="input-field" placeholder="UC channel ID" aria-label={'YouTube channel ID for '+c.name} value={ids[c.id] || ''} onChange={e=>setIds({...ids,[c.id]:e.target.value})}/>
                    <button className="btn-secondary" onClick={()=>fetchFeed(c.id)}>Fetch public RSS</button>
                    <details><summary>Public uploads ({c.videos.length})</summary>
                    {c.videos.slice(0,15).map((v:any)=><p key={v.id} className="text-xs py-1">{v.title} · {v.published_at?.slice(0,10)}</p>)}</details>
                  </div>
                  <button onClick={() => api.deleteCompetitor(c.id).then(load)} className="btn-secondary text-rose-500"><Trash2 className="h-4 w-4" /></button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card space-y-3">
          <h4 className="font-semibold">Content Gaps & Differentiation Opportunities</h4>
          {(data.content_gaps || []).length === 0 ? (
            <p className="text-sm text-slate-500">Add competitor videos or fetch public RSS feeds to detect unexplored content gaps.</p>
          ) : (
            data.content_gaps.map((g: any, i: number) => (
              <div key={i} className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800/70 flex items-center justify-between text-sm">
                <div>
                  <div className="font-medium">{g.topic}</div>
                  <div className="text-xs text-slate-500">{g.opportunity_type} • Avg {Math.round(g.competitor_avg_views).toLocaleString()} views</div>
                </div>
                <span className={`text-xs px-2 py-0.5 rounded ${g.covered_on_your_channel ? 'bg-slate-700 text-slate-300' : 'bg-emerald-500/20 text-emerald-400'}`}>
                  {g.covered_on_your_channel ? 'Covered' : 'Gap'}
                </span>
              </div>
            ))
          )}
        </div>

        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold flex items-center gap-2"><TrendingUp className="h-4 w-4 text-sky-500" /> Emerging Trends</h4>
            <button onClick={handleTrends} disabled={loading} className="btn-primary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Discover Trends
            </button>
          </div>
          {(data.trends || []).map((tr: any) => (
            <div key={tr.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 text-sm">
              <div className="font-medium">{tr.topic}</div>
              <div className="text-xs text-slate-500 mt-1">{tr.source} • Retrieved {tr.detected_at?.slice(0,10)}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
