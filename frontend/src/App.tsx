import React, { useEffect, useState } from 'react';
import { api } from './api/client';
import { Layout, PageId } from './components/Layout';
import { UiLang } from './i18n';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AssetLibraryPage } from './pages/AssetLibraryPage';
import { AutomationCenterPage } from './pages/AutomationCenterPage';
import { CalendarPage } from './pages/CalendarPage';
import { ChannelAuditPage } from './pages/ChannelAuditPage';
import { CompetitorsPage } from './pages/CompetitorsPage';
import { DashboardPage } from './pages/DashboardPage';
import { PerformanceLearningPage } from './pages/PerformanceLearningPage';
import { SettingsPage } from './pages/SettingsPage';
import { StrategyPage } from './pages/StrategyPage';
import { ThumbnailStudioPage } from './pages/ThumbnailStudioPage';
import { VideoStudioPage } from './pages/VideoStudioPage';

export default function App() {
  const [page, setPage] = useState<PageId>('dashboard');
  const [lang, setLang] = useState<UiLang>('en');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');

  const [hardware, setHardware] = useState<any>(null);
  const [analytics, setAnalytics] = useState<any>(null);
  const [audit, setAudit] = useState<any>(null);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [calendar, setCalendar] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [automationStatus, setAutomationStatus] = useState<any>(null);

  useEffect(() => {
    const html = document.documentElement;
    if (theme === 'dark') html.classList.add('dark');
    else html.classList.remove('dark');
  }, [theme]);

  const refreshAll = async () => {
    const [hw, an, au, recs, cal, prj, jbs, sch, autoSt] = await Promise.all([
      api.getHardware().catch(() => null),
      api.getAnalytics().catch(() => null),
      api.getLatestAudit().catch(() => ({ report: null })),
      api.getRecommendations().catch(() => []),
      api.getCalendar().catch(() => []),
      api.listProjects().catch(() => []),
      api.listJobs().catch(() => []),
      api.listSchedules().catch(() => []),
      api.getAutomationStatus().catch(() => null),
    ]);
    setHardware(hw);
    setAnalytics(an);
    setAudit(au?.report || null);
    setRecommendations(recs || []);
    setCalendar(cal || []);
    setProjects(prj || []);
    setJobs(jbs || []);
    setSchedules(sch || []);
    setAutomationStatus(autoSt);
  };

  useEffect(() => {
    refreshAll();
    const timer = setInterval(() => {
      api.getAutomationStatus().then(setAutomationStatus).catch(() => {});
      api.listJobs().then(setJobs).catch(() => {});
    }, 10000);
    return () => clearInterval(timer);
  }, []);

  const handleLoadDemo = async () => {
    await api.loadDemoChannel();
    await api.generateRecommendations(8);
    await api.generateCalendar({ horizon_days: 30, goal: 'subscriber_growth', long_form_per_week: 1, shorts_per_week: 2 });
    await refreshAll();
  };

  return (
    <Layout
      page={page}
      setPage={setPage}
      lang={lang}
      setLang={setLang}
      theme={theme}
      setTheme={setTheme}
      hardware={hardware}
      automationStatus={automationStatus}
      isDemo={Boolean(analytics?.is_demo)}
      onEmergencyStop={() => api.automationControl('emergency_stop').then(refreshAll)}
      onResumeAutomation={() => api.automationControl('resume').then(refreshAll)}
    >
      {page === 'dashboard' && (
        <DashboardPage
          analytics={analytics}
          projects={projects}
          jobs={jobs}
          recommendations={recommendations}
          calendar={calendar}
          hardware={hardware}
          lang={lang}
          onNavigate={setPage}
          onLoadDemo={handleLoadDemo}
          onRefresh={refreshAll}
        />
      )}
      {page === 'audit' && <ChannelAuditPage audit={audit} onRefresh={refreshAll} />}
      {page === 'analytics' && <AnalyticsPage />}
      {page === 'strategy' && <StrategyPage recommendations={recommendations} onRefresh={refreshAll} onNavigate={setPage} />}
      {page === 'competitors' && <CompetitorsPage />}
      {page === 'calendar' && <CalendarPage entries={calendar} onRefresh={refreshAll} />}
      {page === 'studio' && <VideoStudioPage projects={projects} onRefresh={refreshAll} />}
      {page === 'thumbnails' && <ThumbnailStudioPage projects={projects} onRefresh={refreshAll} />}
      {page === 'assets' && <AssetLibraryPage />}
      {page === 'automation' && <AutomationCenterPage status={automationStatus} jobs={jobs} schedules={schedules} onRefresh={refreshAll} />}
      {page === 'learning' && <PerformanceLearningPage />}
      {page === 'settings' && <SettingsPage hardware={hardware} onRefresh={refreshAll} />}
    </Layout>
  );
}
