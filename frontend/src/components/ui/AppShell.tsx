import {
  BarChart3,
  Clock,
  Cpu,
  Crosshair,
  FlaskConical,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  ShieldAlert,
  Upload,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { BackendStatusState } from '../../hooks/useBackendStatus';

export type AppRoute =
  | '/'
  | '/analysis'
  | '/simulation'
  | '/history'
  | '/events'
  | '/analytics'
  | '/calibration'
  | '/settings';

interface NavItem {
  path: AppRoute;
  label: string;
  icon: typeof LayoutDashboard;
}

const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/analysis', label: 'Video Analysis', icon: Upload },
  { path: '/simulation', label: 'Simulation Lab', icon: FlaskConical },
  { path: '/history', label: 'Analysis History', icon: Clock },
  { path: '/events', label: 'Risk Events', icon: ShieldAlert },
  { path: '/analytics', label: 'Analytics', icon: BarChart3 },
  { path: '/calibration', label: 'Camera Calibration', icon: Crosshair },
  { path: '/settings', label: 'Settings', icon: Settings },
];

interface AppShellProps {
  currentPath: string;
  pageTitle: string;
  breadcrumb?: string;
  onNavigate: (path: string) => void;
  backendStatus: BackendStatusState;
  children: ReactNode;
}

function BlindGuardLogoMark() {
  return (
    <svg
      width="28"
      height="28"
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <path
        d="M14 2.5L24 6.5V13.8C24 19.6 19.7 24.3 14 25.8C8.3 24.3 4 19.6 4 13.8V6.5L14 2.5Z"
        fill="#111D2E"
        stroke="#22D3EE"
        strokeWidth="1.6"
      />
      <path
        d="M8.5 14C10.1 11.4 11.9 10.2 14 10.2C16.1 10.2 17.9 11.4 19.5 14C17.9 16.6 16.1 17.8 14 17.8C11.9 17.8 10.1 16.6 8.5 14Z"
        stroke="#F1F5F9"
        strokeWidth="1.5"
      />
      <circle cx="14" cy="14" r="2.2" fill="#22D3EE" />
      <path d="M18.5 9.5L20.5 7.5" stroke="#F59E0B" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function AppShell({
  currentPath,
  pageTitle,
  breadcrumb,
  onNavigate,
  backendStatus,
  children,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);

  const isActive = (navPath: AppRoute) => {
    if (navPath === '/') return currentPath === '/';
    return currentPath.startsWith(navPath);
  };

  return (
    <div className="flex min-h-screen bg-[#080F1C] text-[#F1F5F9]">
      {/* Persistent Left Sidebar */}
      <aside
        className={`hidden shrink-0 flex-col border-r border-[#25364D] bg-[#0B1322] transition-[width] duration-200 md:flex ${
          collapsed ? 'w-[68px]' : 'w-[236px]'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-[#25364D] px-3">
          <button
            type="button"
            onClick={() => onNavigate('/')}
            className="flex items-center gap-2.5 overflow-hidden text-left"
          >
            <BlindGuardLogoMark />
            {!collapsed && (
              <div className="leading-tight">
                <div className="text-sm font-bold tracking-tight text-[#F1F5F9]">
                  BlindGuard
                </div>
                <div className="text-[10px] font-medium text-[#8192AA]">
                  Roadside Intelligence
                </div>
              </div>
            )}
          </button>
          <button
            type="button"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((c) => !c)}
            className="rounded p-1 text-[#8192AA] hover:bg-[#1C2C43] hover:text-[#F1F5F9]"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-2" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.path);
            return (
              <button
                key={item.path}
                type="button"
                title={collapsed ? item.label : undefined}
                onClick={() => onNavigate(item.path)}
                className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-xs font-medium transition ${
                  active
                    ? 'bg-[#17243A] text-[#22D3EE] ring-1 ring-[#22D3EE]/30'
                    : 'text-[#A4B4CA] hover:bg-[#1C2C43] hover:text-[#F1F5F9]'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {/* Bottom real status block */}
        <div className="border-t border-[#25364D] p-3 text-[11px]">
          <div className="flex items-center gap-2">
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                backendStatus.connected ? 'bg-[#14B8A6]' : 'bg-[#EF4444]'
              }`}
            />
            {!collapsed && (
              <span className="truncate font-medium text-[#F1F5F9]">
                {backendStatus.checking
                  ? 'Checking API…'
                  : backendStatus.connected
                    ? 'API Connected'
                    : 'API Disconnected'}
              </span>
            )}
          </div>
          {!collapsed && (
            <div className="mt-2 space-y-1 text-[10px] text-[#8192AA]">
              <div className="flex items-center gap-1.5">
                <Cpu className="h-3 w-3 shrink-0" />
                <span className="truncate font-mono">
                  {backendStatus.systemInfo?.selected_device ?? 'Device unavailable'}
                </span>
              </div>
              <div className="tabular-nums">
                Prototype v{backendStatus.health?.version ?? '—'}
              </div>
            </div>
          )}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-[#25364D] bg-[#0B1322]/95 px-4 backdrop-blur-sm md:px-6">
          <div className="min-w-0">
            {breadcrumb && (
              <div className="text-[10px] uppercase tracking-wider text-[#8192AA]">
                {breadcrumb}
              </div>
            )}
            <h1 className="truncate text-base font-semibold tracking-tight text-[#F1F5F9]">
              {pageTitle}
            </h1>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {backendStatus.activeJobs > 0 && (
              <button
                type="button"
                onClick={() => onNavigate('/history')}
                className="hidden items-center gap-1.5 rounded-md border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-[#22D3EE] sm:inline-flex"
              >
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#22D3EE]" />
                {backendStatus.activeJobs} active job{backendStatus.activeJobs > 1 ? 's' : ''}
              </button>
            )}

            <button
              type="button"
              onClick={() => onNavigate('/simulation')}
              className="hidden items-center gap-1.5 rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs font-medium text-[#F1F5F9] hover:border-slate-500 sm:inline-flex"
            >
              <FlaskConical className="h-3.5 w-3.5 text-[#F59E0B]" />
              Simulation Lab
            </button>

            <button
              type="button"
              onClick={() => onNavigate('/analysis')}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#22D3EE] px-3 py-1.5 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300"
            >
              <Upload className="h-3.5 w-3.5" />
              Analyse Video
            </button>
          </div>
        </header>

        {/* Mobile Nav Strip */}
        <nav
          aria-label="Mobile navigation"
          className="flex gap-1 overflow-x-auto border-b border-[#25364D] bg-[#0B1322] px-3 py-2 md:hidden"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.path);
            return (
              <button
                key={item.path}
                type="button"
                onClick={() => onNavigate(item.path)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded px-2.5 py-1.5 text-[11px] font-medium ${
                  active ? 'bg-[#17243A] text-[#22D3EE]' : 'text-[#A4B4CA]'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
        </nav>

        <main className="mx-auto w-full max-w-[1680px] flex-1 p-4 md:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
