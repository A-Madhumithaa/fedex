import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard, AlertTriangle, Bot, GitBranch, FileCheck2, TrendingUp,
  History, MessageSquare, ShieldCheck, Plus, ChevronDown, ChevronRight,
  LogOut, Settings, Menu, X, Wifi, Activity, Layers, FileText, Network,
} from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './services/api';
import type { Application, PageRoute, ToastMessage, User } from './types';
import { ReadOnlyBadge } from './components/ui';
import { ConnectAppWizard } from './components/ConnectAppWizard';
import { FloatingAskNexora } from './components/FloatingAskNexora';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { ApplicationsPage } from './pages/ApplicationsPage';
import { IncidentsPage } from './pages/IncidentsPage';
import { IncidentDetailsPage } from './pages/IncidentDetailsPage';
import { AgentsPage } from './pages/AgentsPage';
import { RootCausePage } from './pages/RootCausePage';
import { EvidencePage } from './pages/EvidencePage';
import { PredictionsPage } from './pages/PredictionsPage';
import { HistoryReportsPage } from './pages/HistoryReportsPage';
import { ChatPage } from './pages/ChatPage';
import { SecurityPage } from './pages/SecurityPage';

interface NavModule {
  id: PageRoute;
  label: string;
  shortDesc: string;
  icon: any;
  children?: { id: PageRoute; label: string; icon: any }[];
}

const MODULES: NavModule[] = [
  {
    id: 'dashboard',
    label: 'Dashboard & Live Monitoring',
    shortDesc: 'Module 1',
    icon: LayoutDashboard,
    children: [
      { id: 'monitoring', label: 'Live Telemetry', icon: Activity },
      { id: 'applications', label: 'App Registry', icon: Layers },
    ],
  },
  { id: 'incidents', label: 'Incident Detection', shortDesc: 'Module 2', icon: AlertTriangle },
  { id: 'agents', label: 'Multi-Agent AI Center', shortDesc: 'Module 3', icon: Bot },
  {
    id: 'root-cause',
    label: 'Root Cause & Causal',
    shortDesc: 'Module 4',
    icon: GitBranch,
  },
  { id: 'evidence', label: 'Evidence & Verification', shortDesc: 'Module 5', icon: FileCheck2 },
  { id: 'predictions', label: 'Predictive Intelligence', shortDesc: 'Module 6', icon: TrendingUp },
  {
    id: 'history',
    label: 'History & Reports',
    shortDesc: 'Module 7',
    icon: History,
  },
  {
    id: 'security',
    label: 'Security',
    shortDesc: 'Module 8',
    icon: ShieldCheck,
  },
  {
    id: 'settings',
    label: 'Settings',
    shortDesc: 'Preferences',
    icon: Settings,
  },
];

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [route, setRoute] = useState<PageRoute>('dashboard');
  const [apps, setApps] = useState<Application[]>([]);
  const [selectedAppId, setSelectedAppId] = useState<string | null>(null);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({ dashboard: true });
  const [wsLive, setWsLive] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const notify = (type: ToastMessage['type'], text: string) => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev.slice(-3), { id, type, text }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4500);
  };

  const loadApps = async (preferId?: string) => {
    const res = await api.listApps();
    const list: Application[] = res.applications || [];
    setApps(list);
    if (preferId) {
      setSelectedAppId(preferId);
    } else if (!selectedAppId && list.length) {
      setSelectedAppId(list[0].id);
    }
  };

  useEffect(() => {
    const init = async () => {
      if (getStoredToken()) {
        try {
          const res = await api.me();
          setUser(res.user);
          await loadApps();
        } catch {
          setStoredToken(null);
        }
      }
      setAuthChecked(true);
    };
    init();
  }, []);

  // Optional live WebSocket connection for real-time agent updates
  useEffect(() => {
    if (!user) return;
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/live`);
    ws.onopen = () => setWsLive(true);
    ws.onclose = () => setWsLive(false);
    ws.onerror = () => setWsLive(false);
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'investigation_complete') {
          notify('info', `Agent investigation completed for ${msg.payload.incident_id}`);
        }
      } catch {
        /* ignore */
      }
    };
    return () => ws.close();
  }, [user]);

  const handleLogin = async (loggedUser: User) => {
    setUser(loggedUser);
    await loadApps();
    notify('success', `Welcome to NEXORA AI, ${loggedUser.name}.`);
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setRoute('dashboard');
  };

  const openIncident = (id: string) => {
    setSelectedIncidentId(id);
    setRoute('incident-details');
    setSidebarOpen(false);
  };

  const selectedApp = apps.find((a) => a.id === selectedAppId) || apps[0] || null;

  if (!authChecked) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-cyan-300 font-display text-sm">
        Initializing NEXORA AI Command Center...
      </div>
    );
  }

  if (!user) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <div id="app-shell" className="min-h-screen flex bg-[#0A0F14] text-[#F0F2E9]">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && <div onClick={() => setSidebarOpen(false)} className="fixed inset-0 bg-black/70 z-30 lg:hidden" />}

      {/* Persistent Left Sidebar – Dedicated Deep Forest Green Module Rail */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-[272px] shrink-0 bg-gradient-to-b from-[#173D2B] via-[#143526] to-[#0F2A1E] border-r-2 border-[#C47A45]/45 shadow-[8px_0_30px_rgba(0,0,0,0.45)] flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="px-5 py-4 border-b border-[#26734D]/55 flex items-center justify-between bg-[#122F21]/50">
          <button onClick={() => setRoute('dashboard')} className="flex items-center gap-2.5 text-left">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#E5A36B] to-[#A46133] border border-[#F0CFAF]/60 flex items-center justify-center shadow-[0_0_20px_rgba(229,163,107,0.34)]">
              <Network className="w-5 h-5 text-[#0A0F14]" />
            </div>
            <div>
              <div className="font-display font-bold text-base text-[#F0F2E9] tracking-tight leading-none">NEXORA AI</div>
              <div className="text-[10px] text-[#E5A36B] tracking-wider uppercase mt-0.5">Incident Intelligence</div>
            </div>
          </button>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-[#DCE5D8] hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {MODULES.map((mod) => {
            const Icon = mod.icon;
            const isActive = route === mod.id || (mod.id === 'incidents' && route === 'incident-details');
            const hasChildren = Boolean(mod.children?.length);
            const isExp = expanded[mod.id];
            return (
              <div key={mod.id}>
                <div className="flex items-center">
                  <button
                    onClick={() => {
                      setRoute(mod.id);
                      setSidebarOpen(false);
                    }}
                    className={`flex-1 flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-left text-xs font-medium transition-all ${
                      isActive
                        ? 'bg-[#0A0F14]/70 border-l-4 border-l-[#E5A36B] border border-[#E5A36B]/50 text-[#F0F2E9] shadow-[0_4px_18px_rgba(0,0,0,0.32)]'
                        : 'text-[#DCE5D8]/90 hover:bg-[#1E4F37]/80 hover:text-white border border-transparent'
                    }`}
                  >
                    <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'text-[#E5A36B]' : 'text-[#A8C9B5]'}`} />
                    <div className="min-w-0">
                      <div className="truncate">{mod.label}</div>
                    </div>
                  </button>
                  {hasChildren && (
                    <button
                      onClick={() => setExpanded((p) => ({ ...p, [mod.id]: !p[mod.id] }))}
                      className="p-1.5 text-[#A8C9B5] hover:text-[#E5A36B]"
                    >
                      {isExp ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                    </button>
                  )}
                </div>
                {hasChildren && isExp && (
                  <div className="ml-6 mt-1 space-y-0.5 border-l border-[#E5A36B]/30 pl-2.5">
                    {mod.children!.map((ch) => {
                      const ChIcon = ch.icon;
                      const chActive = route === ch.id;
                      return (
                        <button
                          key={ch.id}
                          onClick={() => {
                            setRoute(ch.id);
                            setSidebarOpen(false);
                          }}
                          className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-[11px] transition-colors ${
                            chActive ? 'text-[#F0CFAF] bg-[#0A0F14]/55 font-semibold border border-[#E5A36B]/35' : 'text-[#C2D8C9] hover:text-white hover:bg-[#1E4F37]/50'
                          }`}
                        >
                          <ChIcon className="w-3.5 h-3.5" />
                          {ch.label}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#26734D]/55 bg-[#0D2319]/65 space-y-2">
          <div className="p-3 rounded-xl bg-[#0A0F14]/45 border border-[#26734D]/50 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-xs font-semibold text-[#F0F2E9] truncate">{user.name}</div>
              <div className="user-role-label text-[10px] text-[#A8C9B5] truncate">{user.role}</div>
            </div>
            <button onClick={handleLogout} title="Sign out" className="p-1.5 rounded-lg text-[#C2D8C9] hover:text-rose-300 hover:bg-[#1E4F37]">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Shell – Deep Midnight Charcoal Canvas */}
      <div className="flex-1 min-w-0 flex flex-col bg-[#0A0F14]">
        {/* Top Command Bar */}
        <header className="sticky top-0 z-20 h-16 px-4 lg:px-6 border-b border-slate-800/90 bg-[#0D131A]/90 backdrop-blur-xl flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button onClick={() => setSidebarOpen(true)} className="lg:hidden p-2 rounded-xl border border-slate-700 text-slate-300">
              <Menu className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <span className="hidden sm:inline text-[11px] text-slate-400 uppercase tracking-wider">Application</span>
              <select
                value={selectedAppId || ''}
                onChange={(e) => setSelectedAppId(e.target.value)}
                disabled={apps.length === 0}
                className="rounded-xl bg-navy-900 border border-cyan-400/25 px-3 py-1.5 text-xs font-semibold text-white focus:border-cyan-400 focus:outline-none max-w-[230px] disabled:opacity-60"
              >
                {apps.length === 0 ? (
                  <option value="">No applications connected</option>
                ) : (
                  apps.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.id} — {a.name}
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <span className={`live-stream-status hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] border ${wsLive ? 'bg-emerald-500/10 text-emerald-300 border-emerald-400/30' : 'bg-slate-800 text-slate-400 border-slate-700'}`}>
              <Wifi className="w-3 h-3" /> {wsLive ? 'Live Stream' : 'Sync Mode'}
            </span>
            <div className="hidden sm:block">
              <ReadOnlyBadge />
            </div>
            <button
              onClick={() => setWizardOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#C47A45] hover:bg-[#E5A36B] text-xs font-bold text-[#0B1712] transition-colors shadow-[0_0_18px_rgba(196,122,69,0.3)]"
            >
              <Plus className="w-3.5 h-3.5" /> Connect App
            </button>
          </div>
        </header>

        {/* Active Module Canvas */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          {route === 'dashboard' && (
            <DashboardPage
              selectedAppId={selectedAppId}
              apps={apps}
              onSelectApp={setSelectedAppId}
              onOpenConnect={() => setWizardOpen(true)}
              onOpenIncident={openIncident}
              onNavigate={setRoute}
              notify={notify}
            />
          )}
          {route === 'monitoring' && <MonitoringPage selectedApp={selectedApp} notify={notify} />}
          {route === 'applications' && (
            <ApplicationsPage
              apps={apps}
              selectedAppId={selectedAppId}
              onSelectApp={setSelectedAppId}
              onOpenConnect={() => setWizardOpen(true)}
              onRefreshApps={() => loadApps(selectedAppId || undefined)}
              notify={notify}
            />
          )}
          {route === 'incidents' && (
            <IncidentsPage selectedApp={selectedApp} apps={apps} onOpenIncident={openIncident} notify={notify} />
          )}
          {route === 'incident-details' && selectedIncidentId && (
            <IncidentDetailsPage
              incidentId={selectedIncidentId}
              onBack={() => setRoute('incidents')}
              onNavigate={setRoute}
              onAskAbout={(id) => {
                setSelectedIncidentId(id);
                setRoute('chat');
              }}
              notify={notify}
            />
          )}
          {route === 'agents' && (
            <AgentsPage
              selectedIncidentId={selectedIncidentId}
              onSelectIncident={setSelectedIncidentId}
              selectedAppId={selectedAppId}
              onNavigate={setRoute}
              onOpenIncident={openIncident}
              notify={notify}
            />
          )}
          {route === 'root-cause' && (
            <RootCausePage selectedIncidentId={selectedIncidentId} selectedAppId={selectedAppId} notify={notify} />
          )}
          {route === 'evidence' && (
            <EvidencePage selectedAppId={selectedAppId} selectedIncidentId={selectedIncidentId} notify={notify} />
          )}
          {route === 'predictions' && <PredictionsPage selectedApp={selectedApp} notify={notify} />}
          {route === 'history' && (
            <HistoryReportsPage selectedAppId={selectedAppId} onOpenIncident={openIncident} notify={notify} />
          )}
          {route === 'chat' && (
            <ChatPage selectedApp={selectedApp} defaultIncidentId={selectedIncidentId} notify={notify} />
          )}
          {route === 'security' && <SecurityPage user={user} notify={notify} />}
          {route === 'settings' && <SecurityPage user={user} settingsMode onUserUpdated={setUser} notify={notify} />}
        </main>
      </div>

      {/* Guided Connect Application Wizard */}
      <ConnectAppWizard
        open={wizardOpen}
        onClose={() => setWizardOpen(false)}
        onConnected={async (appId, incCount) => {
          await loadApps(appId);
          setRoute('dashboard');
          notify('success', `Switched to ${appId} (${incCount} static finding(s) logged).`);
        }}
        notify={notify}
      />

      {/* Global Floating Ask NEXORA Chatbot (available on every module) */}
      <FloatingAskNexora
        selectedApp={selectedApp}
        selectedIncidentId={selectedIncidentId}
        currentRoute={route}
        onNavigate={setRoute}
        notify={notify}
      />

      {/* Toast Notifications */}
      <div className="fixed bottom-20 right-5 z-50 space-y-2 max-w-sm">
        {toasts.map((t) => {
          const cls =
            t.type === 'success' ? 'border-emerald-400/50 bg-emerald-950/90 text-emerald-100'
              : t.type === 'error' ? 'border-rose-400/50 bg-rose-950/90 text-rose-100'
              : t.type === 'warning' ? 'border-amber-400/50 bg-amber-950/90 text-amber-100'
              : 'border-cyan-400/50 bg-navy-900/95 text-cyan-100';
          return (
            <div key={t.id} className={`px-4 py-2.5 rounded-xl border text-xs shadow-xl backdrop-blur-md ${cls}`}>
              {t.text}
            </div>
          );
        })}
      </div>
    </div>
  );
}
