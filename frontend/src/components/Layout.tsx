import React from 'react';
import {
  Activity, BarChart3, Brain, Calendar, Cpu, Film, FolderOpen,
  Image as ImageIcon, LayoutDashboard, Lightbulb, Moon, ShieldAlert,
  Settings, Sun, TrendingUp, Users, Globe, PauseCircle, PlayCircle
} from 'lucide-react';
import { TRANSLATIONS, UiLang } from '../i18n';

export type PageId =
  | 'dashboard'
  | 'audit'
  | 'analytics'
  | 'strategy'
  | 'competitors'
  | 'calendar'
  | 'studio'
  | 'thumbnails'
  | 'assets'
  | 'automation'
  | 'learning'
  | 'settings';

interface LayoutProps {
  page: PageId;
  setPage: (p: PageId) => void;
  lang: UiLang;
  setLang: (l: UiLang) => void;
  theme: 'dark' | 'light';
  setTheme: (t: 'dark' | 'light') => void;
  hardware: any;
  automationStatus: any;
  isDemo: boolean;
  onEmergencyStop: () => void;
  onResumeAutomation: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: { id: PageId; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'dashboard', icon: LayoutDashboard },
  { id: 'audit', icon: ShieldAlert },
  { id: 'analytics', icon: BarChart3 },
  { id: 'strategy', icon: Lightbulb },
  { id: 'competitors', icon: Users },
  { id: 'calendar', icon: Calendar },
  { id: 'studio', icon: Film },
  { id: 'thumbnails', icon: ImageIcon },
  { id: 'assets', icon: FolderOpen },
  { id: 'automation', icon: Activity },
  { id: 'learning', icon: Brain },
  { id: 'settings', icon: Settings },
];

export const Layout: React.FC<LayoutProps> = ({
  page, setPage, lang, setLang, theme, setTheme,
  hardware, automationStatus, isDemo, onEmergencyStop, onResumeAutomation, children
}) => {
  const t = TRANSLATIONS[lang];
  const isStopped = automationStatus?.emergency_stopped || automationStatus?.paused;

  return (
    <div dir={lang === 'ar' ? 'rtl' : 'ltr'} className="min-h-screen flex flex-col md:flex-row bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <aside className="w-full md:w-64 shrink-0 border-e border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/95 flex flex-col">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-sky-500 to-indigo-600 flex items-center justify-center text-white font-bold">
              <TrendingUp className="h-5 w-5" />
            </div>
            <div>
              <h1 className="font-bold text-sm leading-tight">{t.appName}</h1>
              <span className="text-[11px] text-emerald-600 dark:text-emerald-400 font-medium">{t.zeroCostBadge}</span>
            </div>
          </div>
        </div>

        <nav className="flex md:block md:flex-1 p-3 md:space-y-1 overflow-x-auto">
          {NAV_ITEMS.map(({ id, icon: Icon }) => {
            const active = page === id;
            return (
              <button
                key={id} aria-current={active ? "page" : undefined}
                onClick={() => setPage(id)}
                className={`shrink-0 md:w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  active
                    ? 'bg-sky-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{t[id]}</span>
              </button>
            );
          })}
        </nav>

        {hardware && (
          <div className="hidden md:block p-3 m-3 rounded-lg bg-slate-100 dark:bg-slate-800/70 text-xs space-y-1">
            <div className="flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-200">
              <Cpu className="h-3.5 w-3.5 text-sky-500" />
              <span>{hardware.active_profile?.toUpperCase()}</span>
            </div>
            <div className="text-slate-500 dark:text-slate-400 truncate">{hardware.gpu?.name || 'CPU Only'}</div>
            <div className="flex justify-between text-slate-500 dark:text-slate-400">
              <span>RAM {hardware.ram?.used_pct}%</span>
              <span>VRAM {hardware.gpu?.vram_total_mb || 0}MB</span>
            </div>
            {hardware.storage?.low_disk_alert && (
              <div className="text-amber-600 dark:text-amber-400 font-medium pt-1">
                Low disk: {hardware.storage.free_gb} GB free (Move to {hardware.storage.recommended_drive || 'larger drive'})
              </div>
            )}
          </div>
        )}
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="min-h-14 flex-wrap py-2 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur px-6 flex items-center justify-between gap-4">
          <h2 className="font-semibold text-base truncate">{t[page]}</h2>
          <div className="flex items-center gap-2">
            {isStopped ? (
              <button onClick={onResumeAutomation} className="btn-secondary text-emerald-600 dark:text-emerald-400">
                <PlayCircle className="h-4 w-4" />
                <span className="hidden sm:inline">{t.resumeAll}</span>
              </button>
            ) : (
              <button onClick={onEmergencyStop} className="btn-danger">
                <PauseCircle className="h-4 w-4" />
                <span className="hidden sm:inline">{t.emergencyStop}</span>
              </button>
            )}
            <button onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="btn-secondary" title="Toggle English LTR / Arabic RTL">
              <Globe className="h-4 w-4" />
              <span>{lang === 'en' ? 'العربية' : 'EN'}</span>
            </button>
            <button onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} className="btn-secondary" title="Toggle Dark / Light Mode">
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {isDemo && (
          <div className="bg-amber-500/15 border-b border-amber-500/30 px-6 py-2 text-xs text-amber-800 dark:text-amber-200 font-medium flex items-center justify-between">
            <span>{t.demoWarning}</span>
            <button onClick={() => setPage('settings')} className="underline font-semibold">{t.goSettings}</button>
          </div>
        )}

        <main className="flex-1 p-3 md:p-6 overflow-auto space-y-6">{children}</main>
      </div>
    </div>
  );
};
