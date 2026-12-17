import React, { useEffect, useState } from 'react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { api } from '../api/client';

export const AnalyticsPage: React.FC = () => {
  const [fmt, setFmt] = useState('all');
  const [days, setDays] = useState<number>(365);
  const [category, setCategory] = useState('all');
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.getAnalytics({ days, fmt, category }).then(setData).catch(() => {});
  }, [fmt, days, category]);

  const categories: string[] = Array.from(new Set((data?.category_breakdown || []).map((c: any) => c.category)));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <select value={fmt} onChange={(e) => setFmt(e.target.value)} className="input-field max-w-[180px]">
          <option value="all">All Formats</option>
          <option value="long_form">Long-Form Only</option>
          <option value="short">Shorts Only</option>
        </select>
        <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="input-field max-w-[180px]">
          <option value={30}>Last 30 Days</option>
          <option value={90}>Last 90 Days</option>
          <option value={365}>Last 365 Days</option>
          <option value={3650}>All Time</option>
        </select>
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="input-field max-w-[220px]">
          <option value="all">All Categories</option>
          {categories.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>

      {data && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="card">
              <h4 className="font-semibold mb-3">Long-Form vs Shorts Comparison</h4>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800">
                  <div className="text-xs text-slate-500">Long-Form ({data.format_comparison?.long_form?.count || 0})</div>
                  <div className="text-lg font-bold mt-1">{data.format_comparison?.long_form?.avg_views?.toLocaleString() || 0} avg views</div>
                  <div className="text-xs text-emerald-400">{data.format_comparison?.long_form?.sub_conversion_per_1k || 0} subs / 1k</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800">
                  <div className="text-xs text-slate-500">Shorts ({data.format_comparison?.short?.count || 0})</div>
                  <div className="text-lg font-bold mt-1">{data.format_comparison?.short?.avg_views?.toLocaleString() || 0} avg views</div>
                  <div className="text-xs text-sky-400">{data.format_comparison?.short?.sub_conversion_per_1k || 0} subs / 1k</div>
                </div>
              </div>
            </div>

            <div className="card">
              <h4 className="font-semibold mb-3">Subscriber Conversion by Category (Subs / 1k Views)</h4>
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.category_breakdown || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                    <Bar dataKey="sub_conversion_per_1k" fill="#10b981" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card">
            <h4 className="font-semibold mb-3">Video Performance Table</h4>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="text-start py-2">Title</th>
                    <th className="text-start py-2">Category</th>
                    <th className="text-end py-2">Views</th>
                    <th className="text-end py-2">Views/Day</th>
                    <th className="text-end py-2">Subs/1k</th>
                    <th className="text-end py-2">CTR %</th>
                    <th className="text-end py-2">Retention %</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.videos || []).map((v: any) => (
                    <tr key={v.id} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 pe-3 font-medium max-w-xs truncate">{v.title}</td>
                      <td className="py-2 text-xs text-slate-400">{v.detected_topic}</td>
                      <td className="py-2 text-end">{v.views.toLocaleString()}</td>
                      <td className="py-2 text-end">{v.age_days == null ? "—" : v.views_per_day}</td>
                      <td className="py-2 text-end">{v.sub_conversion_per_1k}</td>
                      <td className="py-2 text-end">{v.ctr_percent != null ? `${v.ctr_percent}%` : '—'}</td>
                      <td className="py-2 text-end">{v.avg_percentage_viewed != null ? `${v.avg_percentage_viewed}%` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
