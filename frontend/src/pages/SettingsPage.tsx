import React, { useEffect, useState } from 'react';
import { CheckCircle2, Database, HardDrive, Key, RefreshCw, Shield, Upload } from 'lucide-react';
import { api } from '../api/client';

export const SettingsPage: React.FC<{ hardware: any; onRefresh: () => void }> = ({ hardware, onRefresh }) => {
  const [settings, setSettings] = useState<any>({});
  const [oauth, setOauth] = useState<any>({});
  const [providers, setProviders] = useState<any[]>([]);
  const [memories, setMemories] = useState<any[]>([]);
  const [clientId, setClientId] = useState('');
  const [clientSecret, setClientSecret] = useState('');
  const [limit, setLimit] = useState(50);
  const [includeUpload, setIncludeUpload] = useState(false);
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [s, o, p, m] = await Promise.all([
      api.getSettings(),
      api.getOAuthStatus(),
      api.getProviders(),
      api.getMemories().catch(() => []),
    ]);
    setSettings(s);
    setOauth(o);
    setProviders(p.providers || []);
    setMemories(m || []);
  };

  useEffect(() => { load().catch(error => setMsg(String(error))); }, []);

  const saveSettings = async (updates: Record<string, any>) => {
    const updated = await api.updateSettings(updates);
    setSettings(updated);
    setMsg('Settings saved.');
    onRefresh();
  };

  const handleConnectGoogle = async () => {
    try {
      const res = await api.startOAuth(includeUpload);
      window.open(res.authorization_url, '_blank', 'noopener,noreferrer');
      setMsg('Google OAuth browser tab opened. Complete authorization and click "Sync My YouTube Channel".');
    } catch (e: any) {
      setMsg(e.message);
    }
  };

  return (
    <div className="space-y-6">
      {msg && <div className="card border-sky-500/40 text-sm text-sky-400">{msg}</div>}

      {/* 1. YouTube Channel Connection */}
      <div className="card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 className="font-semibold text-base flex items-center gap-2"><Key className="h-4 w-4 text-sky-500" /> Official Google OAuth & YouTube Connection</h4>
            <p className="text-xs text-slate-500">Credentials are encrypted locally with Fernet and never committed to Git. We never ask for your Google password.</p>
          </div>
          <span className={`text-xs px-2.5 py-1 rounded-full font-semibold ${oauth.connected ? 'bg-emerald-500/20 text-emerald-400' : 'bg-slate-200 dark:bg-slate-800 text-slate-400'}`}>
            {oauth.connected ? 'Connected via Google OAuth' : 'Not Connected'}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <input value={clientId} onChange={(e) => setClientId(e.target.value)} placeholder="Google OAuth Client ID" className="input-field" />
          <input type="password" value={clientSecret} onChange={(e) => setClientSecret(e.target.value)} placeholder="Google OAuth Client Secret" className="input-field" />
          <div className="flex gap-2">
            <button
              onClick={async () => {
                await api.saveOAuthClient(clientId, clientSecret);
                setClientId('');
                setClientSecret('');
                setMsg('OAuth client credentials encrypted & stored locally.');
                load();
              }}
              className="btn-secondary flex-1"
            >
              Save Credentials
            </button>
            <label className="btn-secondary cursor-pointer">
              <Upload className="h-4 w-4" /> JSON
              <input
                type="file"
                accept=".json"
                className="hidden"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (!f) return;
                  try { await api.uploadOAuthJson(f); } catch (error) { setMsg(String(error)); return; }
                  setMsg('Uploaded & encrypted client_secret.json.');
                  load();
                }}
              />
            </label>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <label className="inline-flex items-center gap-2 text-xs">
            <input type="checkbox" checked={includeUpload} onChange={(e) => setIncludeUpload(e.target.checked)} />
            Request YouTube Upload permission (optional — read-only by default)
          </label>
          <label className="text-sm">Upload history
            <select className="input" value={limit} onChange={e => setLimit(Number(e.target.value))}>
              {[50,200,500,1000,5000].map(n => <option key={n} value={n}>Latest {n} videos</option>)}
            </select>
          </label>
          <button onClick={handleConnectGoogle} className="btn-primary">Authorize with Google OAuth</button>
          <button onClick={async () => { try { const r = await api.syncChannel(limit); setMsg([`Synced ${r.videos_imported} videos.`, ...(r.warnings || [])].join(" ")); await load(); onRefresh(); } catch (error) { setMsg(String(error)); } }} className="btn-secondary">
            <RefreshCw className="h-4 w-4" /> Sync My YouTube Channel
          </button>
          <label className="btn-secondary cursor-pointer">
            <Upload className="h-4 w-4" /> Import YouTube Studio CSV
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;
                const r = await api.importCsv(f).catch(error => { setMsg(String(error)); return null; });
                if (!r) return;
                setMsg(`Imported ${r.rows_imported} rows from Studio CSV (${r.videos_with_ctr} with CTR).`);
                onRefresh();
              }}
            />
          </label>
          {oauth.connected && (
            <button onClick={() => api.disconnectOAuth(false).then(() => { setMsg('Disconnected Google account.'); load(); })} className="btn-danger text-xs">
              Disconnect Account
            </button>
          )}
        </div>
      </div>

      {/* 2. Hardware Profile & Storage Paths */}
      <div className="card space-y-4">
        <h4 className="font-semibold text-base flex items-center gap-2"><HardDrive className="h-4 w-4 text-sky-500" /> Laptop Resource Profile & Storage Configuration</h4>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs text-slate-500 mb-1">Performance Profile (Recommended: {hardware?.recommended_profile})</label>
            <select
              value={settings.performance_profile || 'auto'}
              onChange={(e) => saveSettings({ performance_profile: e.target.value })}
              className="input-field"
            >
              <option value="auto">Auto-Detect ({hardware?.recommended_profile})</option>
              <option value="lightweight">Lightweight Mode (CPU-safe, minimal RAM)</option>
              <option value="balanced">Balanced Mode (1080p NVENC/x264, 4GB VRAM safe)</option>
              <option value="quality">Quality Mode (Higher bitrate, strict memory ceiling)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Projects Storage Directory</label>
            <input
              value={settings.projects_dir || ''}
              onChange={(e) => setSettings({ ...settings, projects_dir: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Ollama Local Model (Max 3B Q4 on 4GB VRAM)</label>
            <input
              value={settings.ollama_model || 'qwen2.5:3b'}
              onChange={(e) => setSettings({ ...settings, ollama_model: e.target.value })}
              className="input-field"
            />
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => saveSettings({ projects_dir: settings.projects_dir, ollama_model: settings.ollama_model })} className="btn-primary">Save Storage & Model Settings</button>
          <button onClick={async () => { const b = await api.createBackup(); setMsg(`Database backed up to ${b.backup_path} (${b.size_kb} KB)`); }} className="btn-secondary">
            <Database className="h-4 w-4" /> Backup SQLite DB
          </button>
          <button onClick={async () => { const c = await api.cleanupCache(); setMsg(`Cleaned ${c.files_removed} cache files (${c.freed_mb} MB freed).`); }} className="btn-secondary">
            Clean Temp Cache
          </button>
        </div>
      </div>

      {/* 3. Zero-Cost Provider Transparency Table */}
      <div className="card space-y-3">
        <h4 className="font-semibold text-base flex items-center gap-2"><Shield className="h-4 w-4 text-emerald-500" /> Zero-Cost Provider Transparency & Availability</h4>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="text-start py-2">Provider</th>
                <th className="text-start py-2">Category</th>
                <th className="text-start py-2">Execution</th>
                <th className="text-start py-2">Cost / Quota</th>
                <th className="text-start py-2">Status</th>
                <th className="text-start py-2">Notes & Limitations</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p) => (
                <tr key={p.id} className="border-b border-slate-100 dark:border-slate-800/60">
                  <td className="py-2 font-semibold">{p.name}</td>
                  <td className="py-2 uppercase">{p.category}</td>
                  <td className="py-2">{p.is_local ? 'Local Offline' : 'Internet Required'}</td>
                  <td className="py-2">{p.cost_tier} {p.has_quota ? '(Quota applies)' : '(No quota)'}</td>
                  <td className="py-2">
                    <span className={`px-2 py-0.5 rounded font-semibold ${p.available ? 'bg-emerald-500/20 text-emerald-400' : 'bg-slate-700 text-slate-300'}`}>
                      {p.available ? 'Available' : 'Optional / Not Installed'}
                    </span>
                  </td>
                  <td className="py-2 text-slate-400 max-w-sm">{p.limitations}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 4. Editable Channel Memory */}
      <div className="card space-y-3">
        <h4 className="font-semibold text-base flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-sky-500" /> Stored Channel Memory & Preferences ({memories.length})</h4>
        <div className="space-y-2">
          {memories.map((m) => (
            <div key={m.id} className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3 text-xs">
              <div>
                <span className="font-semibold text-sky-400">[{m.memory_type}] {m.key}:</span>{' '}
                <span>{typeof m.value === 'string' ? m.value : JSON.stringify(m.value)}</span>
              </div>
              <button onClick={() => api.deleteMemory(m.id).then(load)} className="text-rose-400 hover:underline shrink-0">Delete</button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
