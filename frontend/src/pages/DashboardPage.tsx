import React, { useEffect, useState } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, LineChart, Line, BarChart, Bar, Cell,
} from 'recharts';
import {
  RefreshCw, Activity, AlertTriangle, ShieldCheck, Cpu, HardDrive,
  Network, Clock, ArrowRight, Bot, FileText, Layers, Package, Code2,
} from 'lucide-react';
import { api } from '../services/api';
import type { Application, PageRoute } from '../types';
import {
  GlassCard, PageHeader, HealthRing, SeverityBadge, DataOriginBadge,
  LoadingSkeleton, EmptyState, InfoTip, formatShortTime, formatTime, shouldShowSeconds,
} from '../components/ui';

export function DashboardPage({
  selectedAppId,
  apps,
  onSelectApp,
  onOpenConnect,
  onOpenIncident,
  onNavigate,
  notify,
}: {
  selectedAppId: string | null;
  apps: Application[];
  onSelectApp: (id: string) => void;
  onOpenConnect: () => void;
  onOpenIncident: (id: string) => void;
  onNavigate: (r: PageRoute) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [data, setData] = useState<any | null>(null);
  const [rangePoints, setRangePoints] = useState(24);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.dashboard(selectedAppId || undefined, rangePoints);
      setData(res);
    } catch (err: any) {
      notify('error', err.message || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedAppId, rangePoints]);

  const handleScan = async () => {
    if (!selectedAppId) return;
    setScanning(true);
    try {
      const res = await api.scanApp(selectedAppId);
      notify('success', res.note || 'Authorized read-only scan finished.');
      await load();
    } catch (err: any) {
      notify('error', err.message || 'Scan failed.');
    } finally {
      setScanning(false);
    }
  };

  const app: Application | null = data?.selected_application || null;
  const kpis = data?.kpis || {};
  const rawSeries = data?.metrics_series || [];
  const showSec = shouldShowSeconds(rawSeries.map((m: any) => m.timestamp));
  const series = rawSeries.map((m: any) => ({
    ...m,
    label: formatShortTime(m.timestamp, showSec),
  }));

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <PageHeader title="Dashboard & Live Monitoring" subtitle="Unified health overview and application intelligence command center." />
        <LoadingSkeleton rows={5} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard & Live Monitoring"
        subtitle="Connect applications, observe verified health signals, and launch multi-agent root-cause investigations."
        badge={app ? <DataOriginBadge isDemo={app.is_demo} unavailable={!app.monitoring_available && !app.is_demo} /> : null}
        right={
          <>
            <div className="flex rounded-xl border border-slate-700/70 bg-navy-950/70 p-0.5 text-xs">
              {[[12, '1h'], [24, '2h'], [36, '3h']].map(([pts, lbl]) => (
                <button
                  key={String(pts)}
                  onClick={() => setRangePoints(pts as number)}
                  className={`px-2.5 py-1.5 rounded-lg font-medium transition-colors ${rangePoints === pts ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400 hover:text-white'}`}
                >
                  {lbl}
                </button>
              ))}
            </div>
            <button
              disabled={scanning || !selectedAppId}
              onClick={handleScan}
              className="scan-action inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-cyan-400/35 bg-cyan-500/10 text-cyan-200 text-xs font-semibold hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${scanning ? 'animate-spin' : ''}`} />
              Run Scan
            </button>
          </>
        }
      />

      {!app ? (
        <EmptyState
          icon={<Layers className="w-6 h-6" />}
          title="No applications connected yet"
          description="Connect a GitHub repository, upload a project ZIP, or probe an authorized running URL to begin read-only analysis."
          action={
            <button onClick={onOpenConnect} className="px-4 py-2 rounded-xl bg-cyan-500/20 border border-cyan-400/40 text-cyan-200 text-sm font-semibold">
              Connect First Application
            </button>
          }
        />
      ) : (
        <>
          {/* Hero Health + Key Metrics Row */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
            <GlassCard className="xl:col-span-4 p-5 flex items-center gap-5">
              <HealthRing score={kpis.overall_health} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-mono text-cyan-300">{app.id}</span>
                  <span className="text-[10px] uppercase px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-400/30">
                    {app.status}
                  </span>
                </div>
                <h2 className="font-display text-lg font-bold text-white truncate mt-1">{app.name}</h2>
                <p className="text-xs text-slate-400 truncate mt-0.5">{app.primary_language} · {app.framework}</p>
                <div className="flex items-center gap-3 mt-3 text-[11px] text-slate-400">
                  <span>Open: <strong className="text-white">{kpis.active_incidents}</strong></span>
                  <span>Last scan: <strong className="text-slate-200">{formatTime(app.last_scan_at)}</strong></span>
                </div>
                <button
                  onClick={() => onNavigate('applications')}
                  className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-cyan-300 hover:text-cyan-200"
                >
                  View App Registry <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </GlassCard>

            <div className="xl:col-span-8 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
              {(() => {
                const hasHost = kpis.cpu_percent !== null && kpis.cpu_percent !== undefined;
                const hasHttp = kpis.api_latency_ms !== null && kpis.api_latency_ms !== undefined;
                const cards = hasHost
                  ? [
                      { label: 'CPU Usage', val: kpis.cpu_percent, unit: '%', icon: Cpu, warn: (kpis.cpu_percent || 0) >= 85, tip: 'Processor load. High sustained CPU slows user requests.' },
                      { label: 'Memory', val: kpis.memory_percent, unit: '%', icon: Activity, warn: (kpis.memory_percent || 0) >= 85, tip: 'RAM footprint. Rising memory can indicate a leak.' },
                      { label: 'API Latency', val: kpis.api_latency_ms, unit: ' ms', icon: Clock, warn: (kpis.api_latency_ms || 0) >= 450, tip: 'Average response delay for incoming API calls.' },
                      { label: 'Error Rate', val: kpis.error_rate_percent, unit: '%', icon: AlertTriangle, warn: (kpis.error_rate_percent || 0) >= 5, tip: 'Percentage of requests returning failures.' },
                      { label: 'Disk Usage', val: kpis.disk_percent, unit: '%', icon: HardDrive, warn: (kpis.disk_percent || 0) >= 85, tip: 'Storage consumption across application volumes.' },
                      { label: 'Network', val: kpis.network_mbps, unit: ' Mbps', icon: Network, warn: false, tip: 'Approximate observed network throughput.' },
                      { label: 'Availability', val: kpis.availability_percent, unit: '%', icon: ShieldCheck, warn: (kpis.availability_percent || 100) < 99, tip: 'Percentage of time the service responded successfully.' },
                      { label: 'Evidence Stored', val: kpis.evidence_records, unit: '', icon: FileText, warn: false, tip: 'Traceable evidence records backing diagnoses.' },
                    ]
                  : hasHttp
                  ? [
                      { label: 'API Latency', val: kpis.api_latency_ms, unit: ' ms', icon: Clock, warn: (kpis.api_latency_ms || 0) >= 450, tip: 'Measured HTTP round-trip response time.' },
                      { label: 'Availability', val: kpis.availability_percent, unit: '%', icon: ShieldCheck, warn: (kpis.availability_percent || 100) < 99, tip: 'Successful HTTP response availability.' },
                      { label: 'Error Rate', val: kpis.error_rate_percent, unit: '%', icon: AlertTriangle, warn: (kpis.error_rate_percent || 0) >= 5, tip: 'Percentage of probed requests returning errors.' },
                      { label: 'Network', val: kpis.network_mbps, unit: ' Mbps', icon: Network, warn: false, tip: 'Measured HTTP response transfer rate.' },
                      { label: 'Active Incidents', val: kpis.active_incidents ?? 0, unit: '', icon: AlertTriangle, warn: (kpis.active_incidents || 0) > 0, tip: 'Open or investigating incidents for this application.' },
                      { label: 'Dependencies', val: kpis.dependencies_count ?? 0, unit: '', icon: Package, warn: false, tip: 'Declared packages indexed from manifests.' },
                      { label: 'Agent Sessions', val: data?.agent_activity?.sessions_count ?? 0, unit: '', icon: Bot, warn: false, tip: 'Multi-agent investigations run on this app.' },
                      { label: 'Evidence Stored', val: kpis.evidence_records ?? 0, unit: '', icon: FileText, warn: false, tip: 'Traceable evidence records backing diagnoses.' },
                    ]
                  : [
                      { label: 'Active Incidents', val: kpis.active_incidents ?? 0, unit: '', icon: AlertTriangle, warn: (kpis.active_incidents || 0) > 0, tip: 'Open or investigating findings detected in this app.' },
                      { label: 'Critical / High', val: kpis.critical_high_incidents ?? 0, unit: '', icon: ShieldCheck, warn: (kpis.critical_high_incidents || 0) > 0, tip: 'High-priority security or reliability flaws.' },
                      { label: 'Security & Config', val: kpis.security_config_incidents ?? 0, unit: '', icon: Code2, warn: (kpis.security_config_incidents || 0) > 0, tip: 'Security, dependency, and configuration findings.' },
                      { label: 'Dependencies', val: kpis.dependencies_count ?? 0, unit: '', icon: Package, warn: false, tip: 'Declared packages parsed from project manifests.' },
                      { label: 'Indexed Modules', val: kpis.structure_count ?? 0, unit: '', icon: Layers, warn: false, tip: 'Top-level directories and manifest files indexed.' },
                      { label: 'API Specs', val: kpis.api_specs_count ?? 0, unit: '', icon: Network, warn: false, tip: 'OpenAPI, Swagger, GraphQL, or gRPC specs detected.' },
                      { label: 'Primary Stack', val: app.primary_language || 'Detected', unit: '', icon: Cpu, warn: false, tip: 'Primary programming language verified from files.' },
                      { label: 'Evidence Stored', val: kpis.evidence_records ?? 0, unit: '', icon: FileText, warn: false, tip: 'Traceable evidence records backing diagnoses.' },
                    ];
                return cards.map((m) => (
                  <GlassCard key={m.label} hover className={`p-4 ${m.warn ? 'border-rose-500/45 bg-rose-500/5' : ''}`}>
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] text-slate-400 flex items-center">
                        {m.label}
                        <InfoTip text={m.tip} />
                      </span>
                      <m.icon className={`w-4 h-4 ${m.warn ? 'text-rose-300' : 'text-cyan-300/80'}`} />
                    </div>
                    <div className={`font-display text-2xl font-bold mt-2 truncate ${m.warn ? 'text-rose-200' : 'text-white'}`}>
                      {m.val ?? 0}
                      <span className="text-xs font-medium text-slate-400">{m.unit}</span>
                    </div>
                  </GlassCard>
                ));
              })()}
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {series.some((s: any) => s.cpu_percent !== null && s.cpu_percent !== undefined) ? (
              <GlassCard className="p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="font-display text-sm font-semibold text-white">CPU & Memory Telemetry</h3>
                    <p className="text-[11px] text-slate-400">
                      {app.is_demo ? 'Resource utilization trajectory with anomaly window highlighted.' : 'Verified runtime telemetry snapshots.'}
                    </p>
                  </div>
                  <button onClick={() => onNavigate('monitoring')} className="text-xs text-cyan-300 hover:underline">
                    Expand
                  </button>
                </div>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={series}>
                      <defs>
                        <linearGradient id="cpuGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#38bdf8" stopOpacity={0.44} />
                          <stop offset="100%" stopColor="#38bdf8" stopOpacity={0} />
                        </linearGradient>
                        <linearGradient id="memGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#a78bfa" stopOpacity={0.44} />
                          <stop offset="100%" stopColor="#a78bfa" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid stroke="rgba(148,163,184,0.14)" strokeDasharray="3 3" />
                      <XAxis dataKey="label" tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                      <YAxis domain={[0, 100]} tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                      <Tooltip contentStyle={{ background: '#0F171E', border: '1px solid rgba(56,189,248,0.45)', borderRadius: 12, fontSize: 12, color: '#F0F2E9' }} />
                      <Area type="monotone" dataKey="cpu_percent" name="CPU %" stroke="#38bdf8" strokeWidth={2.2} fill="url(#cpuGrad)" dot={series.length <= 3} connectNulls />
                      <Area type="monotone" dataKey="memory_percent" name="Memory %" stroke="#a78bfa" strokeWidth={2} fill="url(#memGrad)" dot={series.length <= 3} connectNulls />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </GlassCard>
            ) : (
              <GlassCard className="p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="font-display text-sm font-semibold text-white">Detected Findings by Severity</h3>
                    <p className="text-[11px] text-slate-400">Real breakdown of verified static & probe findings for {app.name}.</p>
                  </div>
                  <button onClick={() => onNavigate('incidents')} className="text-xs text-cyan-300 hover:underline">
                    View Incidents
                  </button>
                </div>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data?.incidents_by_severity || []}>
                      <CartesianGrid stroke="rgba(148,163,184,0.14)" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="name" tick={{ fill: '#4F4035', fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fill: '#4F4035', fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Incidents" radius={[8, 8, 0, 0]} maxBarSize={44}>
                        {(data?.incidents_by_severity || []).map((entry: any) => {
                          const c = entry.name === 'Critical' ? '#DC2626' : entry.name === 'High' ? '#EA580C' : entry.name === 'Medium' ? '#D97706' : '#0EA5E9';
                          return <Cell key={entry.name} fill={c} />;
                        })}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </GlassCard>
            )}

            {series.length ? (
              <GlassCard className="p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="font-display text-sm font-semibold text-white">API Latency & Error Rate</h3>
                    <p className="text-[11px] text-slate-400">Detects slow endpoints and sudden HTTP failure surges.</p>
                  </div>
                  {data?.anomalies_count > 0 && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/35">
                      {data.anomalies_count} Anomaly Window(s)
                    </span>
                  )}
                </div>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={series}>
                      <CartesianGrid stroke="rgba(148,163,184,0.14)" strokeDasharray="3 3" />
                      <XAxis dataKey="label" tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                      <YAxis yAxisId="left" domain={[0, (dataMax: number) => Math.max(10, Math.ceil((dataMax || 0) * 1.25))]} tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                      <YAxis yAxisId="right" orientation="right" domain={[0, (dataMax: number) => Math.max(5, Math.ceil((dataMax || 0) * 1.25))]} tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                      <Tooltip contentStyle={{ background: '#0F171E', border: '1px solid rgba(251,191,36,0.45)', borderRadius: 12, fontSize: 12, color: '#F0F2E9' }} />
                      <Line yAxisId="left" type="monotone" dataKey="api_latency_ms" name="Latency (ms)" stroke="#fbbf24" strokeWidth={2.2} dot={series.length <= 3} connectNulls />
                      <Line yAxisId="right" type="monotone" dataKey="error_rate_percent" name="Error Rate %" stroke="#ef4444" strokeWidth={2} dot={series.length <= 3} connectNulls />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </GlassCard>
            ) : (
              <GlassCard className="p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="font-display text-sm font-semibold text-white">Findings by Failure Domain</h3>
                    <p className="text-[11px] text-slate-400">Distribution of detected flaws across security, bugs, config, and dependencies.</p>
                  </div>
                  <button onClick={() => onNavigate('applications')} className="text-xs text-cyan-300 hover:underline">
                    View Profile
                  </button>
                </div>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data?.incidents_by_category || []} layout="vertical" margin={{ left: 16 }}>
                      <CartesianGrid stroke="rgba(148,163,184,0.14)" strokeDasharray="3 3" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={{ fill: '#4F4035', fontSize: 11 }} />
                      <YAxis type="category" dataKey="name" width={135} tick={{ fill: '#4F4035', fontSize: 10.5 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Findings" fill="#B87343" radius={[0, 6, 6, 0]} maxBarSize={22} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </GlassCard>
            )}
          </div>

          {/* Bottom Grid: Recent Incidents + Agent Activity + Connected Registry */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <GlassCard className="p-5 lg:col-span-2">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-display text-sm font-semibold text-white">Active & Recent Incidents</h3>
                <button onClick={() => onNavigate('incidents')} className="text-xs text-cyan-300 hover:underline">View all</button>
              </div>
              {(data?.recent_incidents || []).length === 0 ? (
                <p className="text-xs text-slate-400 py-8 text-center">No incidents recorded for {app.name}.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.recent_incidents.map((inc: any) => (
                    <button
                      key={inc.id}
                      onClick={() => onOpenIncident(inc.id)}
                      className="w-full text-left p-3.5 rounded-xl bg-navy-900/55 border border-slate-700/50 hover:border-cyan-400/45 transition-all flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono text-[11px] text-cyan-300">{inc.id}</span>
                          <SeverityBadge severity={inc.severity} />
                          <span className="text-[11px] text-slate-400">{inc.category}</span>
                        </div>
                        <div className="text-sm font-medium text-white truncate mt-1">{inc.title}</div>
                        <div className="text-[11px] text-slate-400 mt-0.5">{inc.affected_component} · {formatTime(inc.detected_at)}</div>
                      </div>
                      <ArrowRight className="w-4 h-4 text-slate-500 shrink-0" />
                    </button>
                  ))}
                </div>
              )}
            </GlassCard>

            <GlassCard className="p-5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2">
                  <Bot className="w-4 h-4 text-violet-300" /> Agent Activity Summary
                </h3>
                <button onClick={() => onNavigate('agents')} className="text-xs text-cyan-300 hover:underline">Open</button>
              </div>
              <div className="grid grid-cols-2 gap-2.5 mb-3">
                <div className="p-3 rounded-xl bg-navy-900/60 border border-slate-700/40">
                  <div className="text-[11px] text-slate-400">Investigations</div>
                  <div className="font-display text-xl font-bold text-white">{data?.agent_activity?.sessions_count || 0}</div>
                </div>
                <div className="p-3 rounded-xl bg-navy-900/60 border border-slate-700/40">
                  <div className="text-[11px] text-slate-400">Completed</div>
                  <div className="font-display text-xl font-bold text-emerald-300">{data?.agent_activity?.completed_sessions || 0}</div>
                </div>
              </div>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {(data?.agent_activity?.recent_tasks || []).map((t: any) => (
                  <div key={t.id} className="p-2.5 rounded-lg bg-navy-950/60 border border-slate-800 flex items-center justify-between text-xs">
                    <span className="text-slate-200 truncate">{t.agent_name}</span>
                    <span className={`text-[10px] font-semibold uppercase ${t.status === 'completed' ? 'text-emerald-300' : 'text-amber-300'}`}>
                      {t.status.replace(/_/g, ' ')}
                    </span>
                  </div>
                ))}
              </div>
              <button
                onClick={() => onNavigate('history')}
                className="mt-4 w-full py-2 rounded-xl border border-slate-700 bg-navy-900/70 text-xs text-slate-200 hover:border-cyan-400/40 flex items-center justify-center gap-1.5"
              >
                <FileText className="w-3.5 h-3.5 text-cyan-300" /> Quick Access to Reports
              </button>
            </GlassCard>
          </div>
        </>
      )}
    </div>
  );
}
