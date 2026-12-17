const BASE = '';

async function req<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const isForm = options.body instanceof FormData;
  const headers: Record<string, string> = isForm
    ? {}
    : { 'Content-Type': 'application/json', ...(options.headers as Record<string, string> || {}) };
  const res = await fetch(`${BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      msg = data.detail || JSON.stringify(data);
    } catch {
      msg = await res.text();
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  // System
  getHardware: () => req('/api/system/hardware'),
  getProviders: () => req('/api/system/providers'),
  getSettings: () => req('/api/system/settings'),
  updateSettings: (updates: Record<string, any>) => req('/api/system/settings', { method: 'PUT', body: JSON.stringify({ updates }) }),
  createBackup: () => req('/api/system/backup', { method: 'POST' }),
  cleanupCache: () => req('/api/system/cleanup-cache', { method: 'POST' }),

  // Channel & OAuth
  getOAuthStatus: () => req('/api/channel/oauth/status'),
  saveOAuthClient: (client_id: string, client_secret: string) =>
    req('/api/channel/oauth/client', { method: 'POST', body: JSON.stringify({ client_id, client_secret }) }),
  uploadOAuthJson: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return req('/api/channel/oauth/client-json', { method: 'POST', body: fd });
  },
  startOAuth: (include_upload_scope = false) =>
    req(`/api/channel/oauth/start?include_upload_scope=${include_upload_scope}`, { method: 'POST' }),
  disconnectOAuth: (delete_channel_data = false) =>
    req(`/api/channel/oauth/disconnect?delete_channel_data=${delete_channel_data}`, { method: 'POST' }),
  syncChannel: (limit = 50) => req(`/api/channel/sync?max_videos=${limit}`, { method: 'POST' }),
  importCsv: (file: File, channel_title = 'My YouTube Channel') => {
    const fd = new FormData();
    fd.append('file', file);
    return req(`/api/channel/import-csv?channel_title=${encodeURIComponent(channel_title)}`, { method: 'POST', body: fd });
  },
  loadDemoChannel: () => req('/api/channel/demo/load', { method: 'POST' }),
  listChannels: () => req('/api/channel/list'),
  setActiveChannel: (id: string) => req(`/api/channel/active/${id}`, { method: 'POST' }),
  getAnalytics: (params: { days?: number; fmt?: string; category?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.days) q.set('days', String(params.days));
    if (params.fmt) q.set('fmt', params.fmt);
    if (params.category) q.set('category', params.category);
    return req(`/api/channel/analytics?${q.toString()}`);
  },
  getLatestAudit: () => req('/api/channel/audit/latest'),
  runAudit: () => req('/api/channel/audit/run', { method: 'POST' }),
  getMemories: () => req('/api/channel/memory'),
  upsertMemory: (memory_type: string, key: string, value: any, notes = '') =>
    req('/api/channel/memory', { method: 'POST', body: JSON.stringify({ memory_type, key, value, notes }) }),
  deleteMemory: (id: number) => req(`/api/channel/memory/${id}`, { method: 'DELETE' }),

  // Strategy, Competitors & Calendar
  getWeights: () => req('/api/strategy/weights'),
  updateWeights: (weights: Record<string, number>) => req('/api/strategy/weights', { method: 'PUT', body: JSON.stringify({ weights }) }),
  classifyVideos: () => req('/api/strategy/classify', { method: 'POST' }),
  getRecommendations: () => req('/api/strategy/recommendations'),
  generateRecommendations: (count = 8) => req(`/api/strategy/recommendations/generate?count=${count}`, { method: 'POST' }),
  decideRecommendation: (id: number, status: string, feedback = '') =>
    req(`/api/strategy/recommendations/${id}`, { method: 'PATCH', body: JSON.stringify({ status, feedback }) }),
  getCompetitors: () => req('/api/strategy/competitors'),
  addCompetitor: (body: any) => req('/api/strategy/competitors', { method: 'POST', body: JSON.stringify(body) }),
  addCompetitorVideo: (compId: string, body: any) =>
    req(`/api/strategy/competitors/${compId}/videos`, { method: 'POST', body: JSON.stringify(body) }),
  fetchCompetitorRss: (compId: string, ytChannelId: string) =>
    req(`/api/strategy/competitors/${compId}/fetch-rss?youtube_channel_id=${encodeURIComponent(ytChannelId)}`, { method: 'POST' }),
  deleteCompetitor: (compId: string) => req(`/api/strategy/competitors/${compId}`, { method: 'DELETE' }),
  discoverTrends: () => req('/api/strategy/trends/discover', { method: 'POST' }),
  getCalendar: () => req('/api/strategy/calendar'),
  generateCalendar: (body: any) => req('/api/strategy/calendar/generate', { method: 'POST', body: JSON.stringify(body) }),
  updateCalendarEntry: (id: number, updates: any) =>
    req(`/api/strategy/calendar/${id}`, { method: 'PATCH', body: JSON.stringify({ updates }) }),
  deleteCalendarEntry: (id: number) => req(`/api/strategy/calendar/${id}`, { method: 'DELETE' }),

  // Video Studio, Thumbnails, Assets, Shorts, QA & Publishing
  getTemplates: () => req('/api/studio/templates'),
  listProjects: () => req('/api/studio/projects'),
  createProject: (body: any) => req('/api/studio/projects', { method: 'POST', body: JSON.stringify(body) }),
  getProject: (id: string) => req(`/api/studio/projects/${id}`),
  runResearch: (id: string, custom_notes = '') =>
    req(`/api/studio/projects/${id}/research`, { method: 'POST', body: JSON.stringify({ custom_notes }) }),
  generateScript: (id: string) => req(`/api/studio/projects/${id}/script/generate`, { method: 'POST' }),
  updateScript: (id: string, script_text: string) =>
    req(`/api/studio/projects/${id}/script`, { method: 'PUT', body: JSON.stringify({ script_text }) }),
  planScenes: (id: string) => req(`/api/studio/projects/${id}/scenes/plan`, { method: 'POST' }),
  editScene: (pid: string, sid: number, updates: any) =>
    req(`/api/studio/projects/${pid}/scenes/${sid}`, { method: 'PATCH', body: JSON.stringify({ updates }) }),
  rerenderScene: (pid: string, sid: number) => req(`/api/studio/projects/${pid}/scenes/${sid}/render`, { method: 'POST' }),
  generateVoice: (id: string, body: any) => req(`/api/studio/projects/${id}/voice/generate`, { method: 'POST', body: JSON.stringify(body) }),
  uploadManualVoice: (id: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return req(`/api/studio/projects/${id}/voice/upload`, { method: 'POST', body: fd });
  },
  renderVideo: (id: string, bg_music_asset_id: string | null = null) =>
    req(`/api/studio/projects/${id}/render`, { method: 'POST', body: JSON.stringify({ bg_music_asset_id }) }),
  produceAll: (id: string, voice_provider = 'auto') =>
    req(`/api/studio/projects/${id}/produce-all?voice_provider=${voice_provider}`, { method: 'POST' }),
  runQa: (id: string) => req(`/api/studio/projects/${id}/qa`, { method: 'POST' }),
  extractShort: (id: string, render_now = false) =>
    req(`/api/studio/projects/${id}/extract-short?render_now=${render_now}`, { method: 'POST' }),
  generateThumbnails: (id: string, body: any) =>
    req(`/api/studio/projects/${id}/thumbnails/generate`, { method: 'POST', body: JSON.stringify(body) }),
  selectThumbnail: (tid: number) => req(`/api/studio/thumbnails/${tid}/select`, { method: 'POST' }),
  preparePublish: (id: string, body: any) =>
    req(`/api/studio/projects/${id}/publish/prepare`, { method: 'POST', body: JSON.stringify(body) }),
  getPublish: (id: string) => req(`/api/studio/projects/${id}/publish`),
  approvePublish: (id: string) => req(`/api/studio/projects/${id}/publish/approve`, { method: 'POST' }),
  uploadToYoutube: (id: string) => req(`/api/studio/projects/${id}/publish/upload`, { method: 'POST' }),

  // Assets
  listAssets: (params: { asset_type?: string; search?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.asset_type) q.set('asset_type', params.asset_type);
    if (params.search) q.set('search', params.search);
    return req(`/api/studio/assets?${q.toString()}`);
  },
  uploadAsset: (fd: FormData) => req('/api/studio/assets/upload', { method: 'POST', body: fd }),
  deleteAsset: (id: string) => req(`/api/studio/assets/${id}`, { method: 'DELETE' }),

  // Automation & Learning
  getAutomationStatus: () => req('/api/automation/status'),
  automationControl: (action: string, mode?: string) =>
    req('/api/automation/control', { method: 'POST', body: JSON.stringify({ action, mode }) }),
  listJobs: () => req('/api/automation/jobs'),
  controlJob: (id: string, action: string, priority?: number) =>
    req(`/api/automation/jobs/${id}/control`, { method: 'POST', body: JSON.stringify({ action, priority }) }),
  enqueueBatch: (recommendation_ids: number[], language = 'en', voice_provider = 'auto') =>
    req('/api/automation/batch', { method: 'POST', body: JSON.stringify({ recommendation_ids, language, voice_provider }) }),
  listSchedules: () => req('/api/automation/schedules'),
  toggleSchedule: (id: string, enabled: boolean) =>
    req(`/api/automation/schedules/${id}`, { method: 'PATCH', body: JSON.stringify({ enabled }) }),
  triggerSchedule: (id: string) => req(`/api/automation/schedules/${id}/trigger`, { method: 'POST' }),
  getLearning: () => req('/api/automation/learning'),
  runLearningCycle: () => req('/api/automation/learning/run-cycle', { method: 'POST' }),
};
