import React, { useEffect, useState } from 'react';
import { Plus, RefreshCw, Unplug, Plug, Database, Package, FolderTree, Code2 } from 'lucide-react';
import { api } from '../services/api';
import type { Application } from '../types';
import { GlassCard, PageHeader, DataOriginBadge, HealthRing, EmptyState, formatTime } from '../components/ui';

export function ApplicationsPage({
  apps,
  selectedAppId,
  onSelectApp,
  onOpenConnect,
  onRefreshApps,
  profileOnly = false,
  notify,
}: {
  apps: Application[];
  selectedAppId: string | null;
  onSelectApp: (id: string) => void;
  onOpenConnect: () => void;
  onRefreshApps: () => Promise<void>;
  profileOnly?: boolean;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [details, setDetails] = useState<Application | null>(null);
  const [scans, setScans] = useState<any[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadDetail = async (id: string) => {
    try {
      const [res, sc] = await Promise.all([
        api.getApp(id),
        api.appScans(id).catch(() => ({ scans: [] })),
      ]);
      setDetails(res.application);
      setScans(sc.scans || []);
    } catch {
      setDetails(null);
      setScans([]);
    }
  };

  useEffect(() => {
    const id = selectedAppId || apps[0]?.id;
    if (id) loadDetail(id);
  }, [selectedAppId, apps.length]);

  const handleScan = async (id: string) => {
    setBusyId(id);
    try {
      const res = await api.scanApp(id);
      notify('success', res.note || 'Scan finished.');
      await onRefreshApps();
      await loadDetail(id);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleToggleConn = async (app: Application) => {
    setBusyId(app.id);
    try {
      if (app.status === 'disconnected') {
        await api.reconnectApp(app.id);
        notify('success', `${app.id} reconnected (read-only).`);
      } else {
        await api.disconnectApp(app.id);
        notify('info', `${app.id} disconnected.`);
      }
      await onRefreshApps();
      await loadDetail(app.id);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Application Registry"
        subtitle="Manage connected applications, check connection status, and launch authorized read-only scans."
      />

      {apps.length === 0 ? (
        <EmptyState
          icon={<Code2 className="w-6 h-6" />}
          title="No applications connected yet"
          description="Connect an authorized GitHub repository, upload a project ZIP, probe a running URL, or attach Prometheus/Elasticsearch to begin read-only analysis."
          action={
            <button onClick={onOpenConnect} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-xs font-semibold text-white">
              <Plus className="w-4 h-4" /> Connect First Application
            </button>
          }
        />
      ) : !profileOnly && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {apps.map((app) => {
            const active = app.id === selectedAppId;
            return (
              <GlassCard key={app.id} hover className={`p-5 ${active ? 'border-cyan-400/60 shadow-glowCyan' : ''}`}>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-cyan-300">{app.id}</span>
                      <DataOriginBadge isDemo={app.is_demo} unavailable={app.status === 'unreachable'} />
                    </div>
                    <h3 className="font-display text-base font-bold text-white mt-1">{app.name}</h3>
                    <p className="text-xs text-slate-400 mt-0.5 line-clamp-2">{app.description}</p>
                  </div>
                  <HealthRing score={app.health_score} size={108} />
                </div>
                <div className="grid grid-cols-2 gap-2 mt-4 text-[11px]">
                  <div className="p-2 rounded-lg bg-navy-950/60 text-slate-300 truncate">Lang: <strong className="text-white">{app.primary_language}</strong></div>
                  <div className="p-2 rounded-lg bg-navy-950/60 text-slate-300 truncate">Open: <strong className="text-amber-300">{app.active_incidents ?? 0}</strong></div>
                </div>
                <div className="flex items-center gap-2 mt-4">
                  <button
                    onClick={() => onSelectApp(app.id)}
                    className={`flex-1 py-1.5 rounded-lg text-xs font-semibold border ${active ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200' : 'bg-navy-900 border-slate-700 text-slate-200 hover:border-cyan-400/40'}`}
                  >
                    {active ? 'Selected' : 'Select'}
                  </button>
                  <button disabled={busyId === app.id} onClick={() => handleScan(app.id)} title="Run Read-Only Scan" className="p-1.5 rounded-lg border border-slate-700 bg-navy-900 text-cyan-300 hover:border-cyan-400/50">
                    <RefreshCw className={`w-4 h-4 ${busyId === app.id ? 'animate-spin' : ''}`} />
                  </button>
                  <button disabled={busyId === app.id} onClick={() => handleToggleConn(app)} title={app.status === 'disconnected' ? 'Reconnect' : 'Disconnect'} className="p-1.5 rounded-lg border border-slate-700 bg-navy-900 text-slate-300 hover:text-white">
                    {app.status === 'disconnected' ? <Plug className="w-4 h-4 text-emerald-300" /> : <Unplug className="w-4 h-4 text-rose-300" />}
                  </button>
                </div>
                <div className="text-[10px] text-slate-500 mt-2">Last scan: {formatTime(app.last_scan_at)}</div>
              </GlassCard>
            );
          })}
        </div>
      )}

      {details && apps.length > 0 && (
        <GlassCard className="p-6 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-800 pb-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs text-cyan-300">{details.id}</span>
                <DataOriginBadge isDemo={details.is_demo} unavailable={details.status === 'unreachable'} />
              </div>
              <h2 className="font-display text-xl font-bold text-white mt-1">{details.name} — Verified Profile</h2>
              <p className="text-xs text-slate-400 mt-0.5">{details.description}</p>
            </div>
            <button
              disabled={busyId === details.id}
              onClick={() => handleScan(details.id)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-cyan-400/40 bg-cyan-500/10 text-cyan-200 text-xs font-semibold hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${busyId === details.id ? 'animate-spin' : ''}`} /> Start Authorized Scan
            </button>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              ['Primary Language', details.primary_language],
              ['Framework', details.framework],
              ['Frontend Stack', details.frontend_tech],
              ['Backend Stack', details.backend_tech],
              ['Package Manager', details.package_manager],
              ['Database Integrations', details.database_integrations?.join(', ') || 'Not verified'],
              ['Monitoring Available', details.monitoring_available ? 'Yes' : 'No'],
              ['Permission Scope', 'READ-ONLY'],
            ].map(([k, v]) => (
              <div key={k} className="p-3 rounded-xl bg-navy-900/60 border border-slate-700/50">
                <div className="text-[11px] text-slate-400">{k}</div>
                <div className="text-sm font-semibold text-white mt-0.5">{v}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-navy-950/60 border border-slate-800">
              <div className="flex items-center gap-2 text-xs font-semibold text-cyan-300 mb-2">
                <Package className="w-4 h-4" /> Dependencies ({details.dependencies?.length || 0})
              </div>
              <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs font-mono">
                {(details.dependencies || []).length ? details.dependencies.map((d, i) => (
                  <div key={i} className="flex justify-between gap-2 text-slate-300">
                    <span className="truncate">{d.name}</span>
                    <span className="text-slate-500 shrink-0">{d.version}</span>
                  </div>
                )) : <p className="text-slate-500 font-sans">No package manifest parsed.</p>}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-navy-950/60 border border-slate-800">
              <div className="flex items-center gap-2 text-xs font-semibold text-violet-300 mb-2">
                <FolderTree className="w-4 h-4" /> Project Structure
              </div>
              <div className="flex flex-wrap gap-1.5 text-xs font-mono">
                {(details.project_structure || []).length ? details.project_structure.map((s) => (
                  <span key={s} className="px-2 py-1 rounded-lg bg-slate-900 border border-slate-700 text-slate-300">{s}</span>
                )) : <p className="text-slate-500 font-sans">Not indexed.</p>}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-navy-950/60 border border-slate-800">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300 mb-2">
                <Database className="w-4 h-4" /> Discovered Components
              </div>
              <div className="space-y-2 text-xs">
                {(details.components || []).length ? details.components.map((c: any) => (
                  <div key={c.id} className="p-2 rounded-lg bg-slate-900/80 border border-slate-800">
                    <div className="font-semibold text-white">{c.name}</div>
                    <div className="text-[11px] text-slate-400">{c.component_type} · {c.technology}</div>
                  </div>
                )) : <p className="text-slate-500">No components discovered.</p>}
              </div>
            </div>
          </div>

          {/* Application-Specific Scan History */}
          <div className="p-4 rounded-xl bg-navy-950/60 border border-slate-800">
            <div className="text-xs font-semibold text-cyan-300 mb-2.5">Scan History ({scans.length})</div>
            {scans.length === 0 ? (
              <p className="text-xs text-slate-500">No scans logged yet. Click <strong>Start Authorized Scan</strong> to record one.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-[11px]">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-slate-800">
                      <th className="py-1.5 pr-3">Scan ID</th>
                      <th className="py-1.5 pr-3">Engine</th>
                      <th className="py-1.5 pr-3">Findings</th>
                      <th className="py-1.5 pr-3">New / Dedup</th>
                      <th className="py-1.5 pr-3">Summary</th>
                      <th className="py-1.5">Completed</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scans.slice(0, 6).map((sc) => (
                      <tr key={sc.id} className="border-b border-slate-800/50">
                        <td className="py-2 pr-3 font-mono text-cyan-300 whitespace-nowrap">{sc.id}</td>
                        <td className="py-2 pr-3 text-slate-300">{sc.scanner_engine}</td>
                        <td className="py-2 pr-3 text-white font-semibold">{sc.findings_count}</td>
                        <td className="py-2 pr-3 text-slate-300">{sc.new_incidents_count} / {sc.deduplicated_count}</td>
                        <td className="py-2 pr-3 text-slate-400 max-w-xs truncate">{sc.summary}</td>
                        <td className="py-2 text-slate-500 whitespace-nowrap">{formatTime(sc.completed_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </GlassCard>
      )}
    </div>
  );
}
