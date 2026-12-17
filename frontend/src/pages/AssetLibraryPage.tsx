import React, { useEffect, useState } from 'react';
import { ShieldAlert, ShieldCheck, Trash2, Upload } from 'lucide-react';
import { api } from '../api/client';

export const AssetLibraryPage: React.FC = () => {
  const [assets, setAssets] = useState<any[]>([]);
  const [filterType, setFilterType] = useState('all');
  const [search, setSearch] = useState('');
  const [assetType, setAssetType] = useState('image');
  const [licenseType, setLicenseType] = useState('user_owned');
  const [tags, setTags] = useState('');
  const [msg, setMsg] = useState('');

  const load = () => api.listAssets({ asset_type: filterType, search }).then(setAssets).catch(() => {});
  useEffect(() => { load(); }, [filterType, search]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    fd.append('asset_type', assetType);
    fd.append('license_type', licenseType);
    fd.append('tags', tags);
    try {
      const res = await api.uploadAsset(fd);
      setMsg(res.duplicate_detected ? 'Duplicate asset detected via SHA-256 — reused existing entry.' : `Uploaded ${res.name} successfully.`);
      setTags('');
      load();
    } catch (err: any) {
      setMsg(`Upload error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="card grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <div>
          <label className="block text-xs text-slate-500 mb-1">Asset Type</label>
          <select value={assetType} onChange={(e) => setAssetType(e.target.value)} className="input-field">
            <option value="image">Image</option>
            <option value="gameplay">User Gameplay</option>
            <option value="footage">Licensed Footage</option>
            <option value="music">Background Music</option>
            <option value="sfx">Sound Effect</option>
            <option value="branding">Branding / Mascot</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">License Provenance</label>
          <select value={licenseType} onChange={(e) => setLicenseType(e.target.value)} className="input-field">
            <option value="user_owned">User Owned / Original</option>
            <option value="cc0">CC0 Public Domain</option>
            <option value="cc_by">CC BY (Attribution Required)</option>
            <option value="royalty_free_verified">Verified Royalty-Free</option>
            <option value="unknown">Unknown (Flagged)</option>
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="block text-xs text-slate-500 mb-1">Tags (comma separated for automatic scene matching)</label>
          <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="gpu, rtx, benchmark, gaming" className="input-field" />
        </div>
        <label className="btn-primary cursor-pointer">
          <Upload className="h-4 w-4" /> Upload Asset
          <input type="file" className="hidden" onChange={handleUpload} />
        </label>
      </div>

      {msg && <div className="card text-xs text-sky-400 border-sky-500/40">{msg}</div>}

      <div className="flex flex-wrap gap-3">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search assets by name or tag..." className="input-field max-w-xs" />
        <select value={filterType} onChange={(e) => setFilterType(e.target.value)} className="input-field max-w-[180px]">
          <option value="all">All Types</option>
          <option value="image">Images</option>
          <option value="gameplay">Gameplay</option>
          <option value="footage">Footage</option>
          <option value="music">Music</option>
          <option value="branding">Branding</option>
        </select>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {assets.map((a) => (
          <div key={a.id} className="card space-y-2">
            {a.mime_type?.startsWith('image/') && (
              <img src={`/api/studio/assets/${a.id}/file`} alt={a.name} className="w-full h-36 object-cover rounded-lg bg-slate-950" />
            )}
            <div className="flex items-center justify-between gap-2">
              <div className="font-semibold text-sm truncate">{a.name}</div>
              <button onClick={() => api.deleteAsset(a.id).then(load)} className="btn-secondary py-1 px-2 text-rose-500"><Trash2 className="h-3.5 w-3.5" /></button>
            </div>
            <div className="text-xs text-slate-500">{a.asset_type} • {(a.file_size_bytes / 1024).toFixed(1)} KB • Tags: {(a.tags || []).join(', ') || 'none'}</div>
            <div className="flex items-center gap-1.5 text-xs">
              {a.copyright_risk ? (
                <span className="inline-flex items-center gap-1 text-rose-400"><ShieldAlert className="h-3.5 w-3.5" /> Unverified License ({a.license_type})</span>
              ) : (
                <span className="inline-flex items-center gap-1 text-emerald-400"><ShieldCheck className="h-3.5 w-3.5" /> Verified: {a.license_type}</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
