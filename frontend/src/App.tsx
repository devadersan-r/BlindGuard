import { lazy, Suspense, useEffect, useState } from 'react';
import { AppShell } from './components/ui/AppShell';
import { LoadingState } from './components/ui/States';
import { useBackendStatus } from './hooks/useBackendStatus';
import { DashboardPage } from './pages/DashboardPage';

// Route-level code splitting keeps the initial Monitoring Dashboard chunk lean.
const VideoAnalysisPage = lazy(() =>
  import('./pages/VideoAnalysisPage').then((m) => ({ default: m.VideoAnalysisPage })),
);
const SimulationWorkspace = lazy(() =>
  import('./features/simulation/components/SimulationWorkspace').then((m) => ({
    default: m.SimulationWorkspace,
  })),
);
const AnalysisHistoryPage = lazy(() =>
  import('./pages/AnalysisHistoryPage').then((m) => ({ default: m.AnalysisHistoryPage })),
);
const RiskEventsPage = lazy(() =>
  import('./pages/RiskEventsPage').then((m) => ({ default: m.RiskEventsPage })),
);
const AnalyticsPage = lazy(() =>
  import('./pages/AnalyticsPage').then((m) => ({ default: m.AnalyticsPage })),
);
const CalibrationPage = lazy(() =>
  import('./pages/CalibrationPage').then((m) => ({ default: m.CalibrationPage })),
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })),
);
const HealthCheckPage = lazy(() =>
  import('./pages/HealthCheckPage').then((m) => ({ default: m.HealthCheckPage })),
);

interface RouteMeta {
  title: string;
  breadcrumb: string;
}

function getRouteMeta(pathname: string): RouteMeta {
  if (pathname.startsWith('/analysis')) {
    return { title: 'Video Analysis', breadcrumb: 'BlindGuard / Pipeline' };
  }
  if (pathname.startsWith('/simulation')) {
    return { title: 'Simulation Lab', breadcrumb: 'BlindGuard / Controlled Scenarios' };
  }
  if (pathname.startsWith('/history')) {
    return { title: 'Analysis History', breadcrumb: 'BlindGuard / Sessions' };
  }
  if (pathname.startsWith('/events')) {
    return { title: 'Risk Events', breadcrumb: 'BlindGuard / Investigation' };
  }
  if (pathname.startsWith('/analytics')) {
    return { title: 'Analytics', breadcrumb: 'BlindGuard / Metrics' };
  }
  if (pathname.startsWith('/calibration')) {
    return { title: 'Camera Calibration', breadcrumb: 'BlindGuard / Homography' };
  }
  if (pathname.startsWith('/settings')) {
    return { title: 'Settings & Diagnostics', breadcrumb: 'BlindGuard / Configuration' };
  }
  if (pathname.startsWith('/diagnostics')) {
    return { title: 'System Diagnostics', breadcrumb: 'BlindGuard / Settings / Diagnostics' };
  }
  return { title: 'Monitoring Dashboard', breadcrumb: 'BlindGuard / Overview' };
}

function App() {
  const [path, setPath] = useState(() => window.location.pathname || '/');
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const backendStatus = useBackendStatus(15000);

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname || '/');
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const navigate = (nextPath: string) => {
    if (window.location.pathname !== nextPath) {
      window.history.pushState({}, '', nextPath);
    }
    setPath(nextPath);
  };

  const openSession = (sessionId: string) => {
    setSelectedSessionId(sessionId);
    navigate('/analysis');
  };

  const meta = getRouteMeta(path);

  let content: React.ReactNode;
  if (path.startsWith('/analysis')) {
    content = (
      <VideoAnalysisPage
        initialSessionId={selectedSessionId}
        onSessionChange={setSelectedSessionId}
      />
    );
  } else if (path.startsWith('/simulation')) {
    content = <SimulationWorkspace />;
  } else if (path.startsWith('/history')) {
    content = (
      <AnalysisHistoryPage
        onOpenSession={openSession}
        onNavigateSimulation={() => navigate('/simulation')}
      />
    );
  } else if (path.startsWith('/events')) {
    content = <RiskEventsPage onOpenSession={openSession} />;
  } else if (path.startsWith('/analytics')) {
    content = <AnalyticsPage />;
  } else if (path.startsWith('/calibration')) {
    content = <CalibrationPage />;
  } else if (path.startsWith('/settings')) {
    content = (
      <SettingsPage
        backendStatus={backendStatus}
        onOpenDiagnostics={() => navigate('/diagnostics')}
      />
    );
  } else if (path.startsWith('/diagnostics')) {
    content = (
      <div className="space-y-3">
        <button
          type="button"
          onClick={() => navigate('/settings')}
          className="rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs font-medium text-[#A4B4CA] hover:text-[#F1F5F9]"
        >
          ← Back to Settings
        </button>
        <div className="overflow-hidden rounded-lg border border-[#25364D]">
          <HealthCheckPage />
        </div>
      </div>
    );
  } else {
    content = (
      <DashboardPage
        backendStatus={backendStatus}
        onNavigate={navigate}
        onOpenSession={openSession}
      />
    );
  }

  return (
    <AppShell
      currentPath={path}
      pageTitle={meta.title}
      breadcrumb={meta.breadcrumb}
      onNavigate={navigate}
      backendStatus={backendStatus}
    >
      <Suspense fallback={<LoadingState message="Loading module…" />}>{content}</Suspense>
    </AppShell>
  );
}

export default App;
