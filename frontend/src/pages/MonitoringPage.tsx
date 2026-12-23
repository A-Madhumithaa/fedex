import React, { useEffect, useMemo, useState } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, BarChart, Bar,
} from 'recharts';
import {
  RefreshCw, Activity, Cpu, Gauge, AlertTriangle, Calendar, BarChart3, Share2,
  Clock, Server, Zap, Hourglass, Signal, CheckCircle2, ArrowUpRight, ArrowDownRight,
} from 'lucide-react';
import { api } from '../services/api';
import type { Application } from '../types';
import { GlassCard, DataOriginBadge, LoadingSkeleton, formatShortTime, shouldShowSeconds, EmptyState } from '../components/ui';

function KpiSpark({ color, data, id }: { color: string; data: number[]; id: string }) {
  const vals = data.length >= 2 ? data : data.length === 1 ? [data[0], data[0]] : [0, 0];
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const span = max - min;
  const pts = vals.map((v, i) => {
    const x = (i / (vals.length - 1)) * 96;
    const y = span === 0 ? 18 : 30 - ((v - min) / span) * 24;
    return [x, y];
  });
  const lineD = pts.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)} ${y.toFixed(1)}`).join(' ');
  const areaD = `${lineD} L96 34 L0 34 Z`;

  return (
    <svg viewBox="0 0 96 34" className="w-24 h-9 shrink-0 overflow-visible">
      <defs>
        <linearGradient id={`monsp-${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.45" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={areaD} fill={`url(#monsp-${id})`} />
      <path d={lineD} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ filter: `drop-shadow(0 0 6px ${color})` }} />
    </svg>
  );
}

export function MonitoringPage({
  selectedApp,
  notify,
}: {
  selectedApp: Application | null;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [data, setData] = useState<any | null>(null);
  const [points, setPoints] = useState(36);
  const [metricView, setMetricView] = useState<'both' | 'cpu' | 'memory'>('both');
  const [signalFilter, setSignalFilter] = useState<'all' | 'anomaly' | 'normal'>('all');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    if (!selectedApp) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await api.dashboard(selectedApp.id, points);
      setData(res);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedApp?.id, points]);

  const series = useMemo(() => {
    const raw = data?.metrics_series || [];
    const showSec = shouldShowSeconds(raw.map((m: any) => m.timestamp));
    return raw.map((m: any) => ({ ...m, label: formatShortTime(m.timestamp, showSec) }));
  }, [data]);

  const stats = useMemo(() => {
    if (!series.length) {
      return { avgCpu: null, avgMem: null, cpuDelta: 0, memDelta: 0, alerts: 0, cpuArr: [], memArr: [], anomArr: [] };
    }
    const cpus = series.map((m: any) => m.cpu_percent).filter((v: any) => v !== null && v !== undefined);
    const mems = series.map((m: any) => m.memory_percent).filter((v: any) => v !== null && v !== undefined);
    const avg = (arr: number[]) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null);
    const halfDelta = (arr: number[]) => {
      if (arr.length < 4) return 0;
      const mid = Math.floor(arr.length / 2);
      const a = avg(arr.slice(0, mid)) || 0;
      const b = avg(arr.slice(mid)) || 0;
      return Number((b - a).toFixed(1));
    };
    const anomalies = series.filter((m: any) => Boolean(m.anomaly_flag)).length;
    return {
      avgCpu: avg(cpus) !== null ? Number((avg(cpus) as number).toFixed(1)) : null,
      avgMem: avg(mems) !== null ? Number((avg(mems) as number).toFixed(1)) : null,
      cpuDelta: halfDelta(cpus),
      memDelta: halfDelta(mems),
      alerts: data?.kpis?.active_incidents ?? anomalies,
      cpuArr: cpus.slice(-14),
      memArr: mems.slice(-14),
      anomArr: series.slice(-14).map((m: any) => (m.anomaly_flag ? 10 : 2)),
    };
  }, [series, data]);

  const tableRows = useMemo(() => {
    const rev = [...series].reverse();
    if (signalFilter === 'anomaly') return rev.filter((m) => Boolean(m.anomaly_flag));
    if (signalFilter === 'normal') return rev.filter((m) => !m.anomaly_flag);
    return rev.slice(0, 14);
  }, [series, signalFilter]);

  return (
    <div className="space-y-5 pb-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-[#C47A45]/30 to-[#173D2B] border border-[#E5A36B]/55 flex items-center justify-center shadow-[0_0_22px_rgba(196,122,69,0.34)]">
            <Activity className="w-6 h-6 text-[#F0F2E9]" />
          </div>
          <div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#4F4035]">
                Live Monitoring
              </h1>
              {selectedApp && <DataOriginBadge isDemo={selectedApp.is_demo} unavailable={!selectedApp.monitoring_available && !selectedApp.is_demo} />}
            </div>
            <p className="text-xs text-[#8FA38D] mt-0.5">
              Real-time host, runtime, and API performance comparison with automatic abnormal signal highlighting.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="relative flex items-center rounded-full bg-[#111920] border border-slate-700/70 px-3.5 py-2 text-xs text-[#F0F2E9]">
            <Calendar className="w-3.5 h-3.5 text-[#E5A36B] mr-2 shrink-0" />
            <select
              value={points}
              onChange={(e) => setPoints(Number(e.target.value))}
              className="bg-transparent text-xs font-medium text-[#F0F2E9] focus:outline-none cursor-pointer pr-1"
            >
              <option value={12} className="bg-[#111920]">Last 1 Hour</option>
              <option value={24} className="bg-[#111920]">Last 2 Hours</option>
              <option value={36} className="bg-[#111920]">Last 3 Hours</option>
            </select>
          </div>
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-[#E5A36B]/55 bg-[#C47A45] hover:bg-[#E5A36B] text-[#0A0F14] text-xs font-bold shadow-[0_0_18px_rgba(196,122,69,0.28)] transition-all"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {loading && !data ? (
        <LoadingSkeleton rows={4} />
      ) : !series.length ? (
        <EmptyState
          icon={<Activity className="w-6 h-6" />}
          title="No monitoring telemetry available"
          description="Connect a running application URL or monitoring API (Prometheus/Elasticsearch) to stream verified telemetry."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {[
              {
                label: 'Active Samples',
                val: String(series.length),
                delta: `${data?.anomalies_count || 0} flagged`,
                up: true,
                icon: Cpu,
                color: '#2dd4bf',
                isAlert: false,
                spark: series.slice(-14).map((m: any) => (m.network_mbps ?? 0)),
              },
              {
                label: 'Avg CPU Usage',
                val: stats.avgCpu !== null ? `${stats.avgCpu}%` : '—',
                delta: `${stats.cpuDelta >= 0 ? '+' : ''}${stats.cpuDelta}%`,
                up: stats.cpuDelta >= 0,
                icon: Gauge,
                color: (stats.avgCpu || 0) >= 80 ? '#ef4444' : '#38bdf8',
                isAlert: (stats.avgCpu || 0) >= 80,
                spark: stats.cpuArr,
              },
              {
                label: 'Avg Memory Usage',
                val: stats.avgMem !== null ? `${stats.avgMem}%` : '—',
                delta: `${stats.memDelta >= 0 ? '+' : ''}${stats.memDelta}%`,
                up: stats.memDelta >= 0,
                icon: Server,
                color: (stats.avgMem || 0) >= 80 ? '#ef4444' : '#a78bfa',
                isAlert: (stats.avgMem || 0) >= 80,
                spark: stats.memArr,
              },
              {
                label: 'Active Alerts',
                val: String(stats.alerts),
                delta: `${data?.anomalies_count || 0} spike(s)`,
                up: false,
                icon: AlertTriangle,
                color: stats.alerts > 0 ? '#ef4444' : '#22c55e',
                isAlert: stats.alerts > 0,
                spark: stats.anomArr,
              },
            ].map((card, i) => (
              <div
                key={card.label}
                className={`monitoring-kpi rounded-2xl p-4 border flex items-center justify-between gap-3 transition-transform hover:scale-[1.015] ${card.isAlert ? 'monitoring-kpi-alert' : ''}`}
                style={{
                  borderColor: card.isAlert ? 'rgba(239,68,68,0.65)' : `${card.color}65`,
                  boxShadow: card.isAlert ? '0 0 22px rgba(239,68,68,0.22)' : `0 0 20px ${card.color}18`,
                }}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div
                    className="w-11 h-11 rounded-xl flex items-center justify-center shrink-0 border"
                    style={{ backgroundColor: `${card.color}20`, borderColor: `${card.color}55`, color: card.color }}
                  >
                    <card.icon className="w-5 h-5" />
                  </div>
                  <div className="min-w-0">
                    <div className="monitoring-kpi-label text-[11px] truncate">{card.label}</div>
                    <div className="flex items-baseline gap-2 mt-0.5">
                      <span className="monitoring-kpi-value font-display text-2xl font-extrabold leading-none">{card.val}</span>
                      <span className={`monitoring-kpi-delta inline-flex items-center text-[10.5px] font-bold ${card.isAlert ? 'monitoring-kpi-delta-alert' : ''}`}>
                        {card.up ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                        {card.delta}
                      </span>
                    </div>
                  </div>
                </div>
                <KpiSpark color={card.color} data={card.spark} id={`k-${i}`} />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <GlassCard className="p-5 border-slate-700/60 bg-gradient-to-b from-[#121B23]/92 to-[#0B1117]/96">
              <div className="flex items-center justify-between gap-2 flex-wrap mb-4">
                <h3 className="font-display text-sm font-bold text-[#F0F2E9] flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-sky-400" /> Compute Saturation (CPU vs Memory)
                </h3>
                <div className="flex rounded-full border border-slate-700/70 bg-[#0A0F14] p-0.5 text-[11px] font-semibold">
                  {([['both', 'Both'], ['cpu', 'CPU'], ['memory', 'Memory']] as const).map(([key, lbl]) => (
                    <button
                      key={key}
                      onClick={() => setMetricView(key)}
                      className={`px-3 py-1 rounded-full transition-all ${
                        metricView === key
                          ? 'bg-[#C47A45] text-[#0A0F14] font-bold'
                          : 'text-[#6F5849] hover:text-[#4F4035]'
                      }`}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={series}>
                    <defs>
                      <linearGradient id="monCpuGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#38bdf8" stopOpacity={0.48} />
                        <stop offset="100%" stopColor="#38bdf8" stopOpacity={0.04} />
                      </linearGradient>
                      <linearGradient id="monMemGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#a78bfa" stopOpacity={0.48} />
                        <stop offset="100%" stopColor="#a78bfa" stopOpacity={0.04} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
                    <XAxis dataKey="label" tick={{ fill: '#8A9AA8', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#8A9AA8', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip
                      contentStyle={{
                        background: 'rgba(11,17,23,0.96)',
                        border: '1px solid rgba(56,189,248,0.45)',
                        borderRadius: 14,
                        fontSize: 12,
                        color: '#F0F2E9',
                      }}
                    />
                    {(metricView === 'both' || metricView === 'memory') && (
                      <Area type="monotone" dataKey="memory_percent" name="Memory %" stroke="#a78bfa" strokeWidth={2.2} fill="url(#monMemGrad)" dot={series.length <= 3} connectNulls />
                    )}
                    {(metricView === 'both' || metricView === 'cpu') && (
                      <Area type="monotone" dataKey="cpu_percent" name="CPU %" stroke="#38bdf8" strokeWidth={2.4} fill="url(#monCpuGrad)" dot={series.length <= 3} connectNulls />
                    )}
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <div className="flex items-center justify-center gap-5 mt-2 text-xs">
                <span className="inline-flex items-center gap-1.5 text-[#4F4035] font-semibold"><span className="w-2.5 h-2.5 rounded-full bg-[#38bdf8]" /> CPU</span>
                <span className="inline-flex items-center gap-1.5 text-[#4F4035] font-semibold"><span className="w-2.5 h-2.5 rounded-full bg-[#a78bfa]" /> Memory</span>
              </div>
            </GlassCard>

            <GlassCard className="p-5 border-slate-700/60 bg-gradient-to-b from-[#121B23]/92 to-[#0B1117]/96">
              <div className="flex items-center justify-between gap-2 flex-wrap mb-4">
                <h3 className="font-display text-sm font-bold text-[#F0F2E9] flex items-center gap-2">
                  <Share2 className="w-4 h-4 text-teal-400" /> Disk & Network Activity
                </h3>
                <div className="flex items-center gap-4 text-[11px]">
                  <span className="inline-flex items-center gap-1.5 text-[#4F4035] font-semibold"><span className="w-2.5 h-2.5 rounded-full bg-[#E5A36B]" /> Disk Usage</span>
                  <span className="inline-flex items-center gap-1.5 text-[#4F4035] font-semibold"><span className="w-2.5 h-2.5 rounded-full bg-[#2dd4bf]" /> Network Traffic</span>
                </div>
              </div>
              <div className="h-[280px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={series.slice(-14)} barGap={4}>
                    <defs>
                      <linearGradient id="diskBarGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#E5A36B" />
                        <stop offset="100%" stopColor="#9A5B2C" />
                      </linearGradient>
                      <linearGradient id="netBarGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#2dd4bf" />
                        <stop offset="100%" stopColor="#0f766e" />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="label" tick={{ fill: '#8A9AA8', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <YAxis yAxisId="disk" domain={[0, 100]} tick={{ fill: '#E5A36B', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <YAxis yAxisId="net" orientation="right" domain={[0, (dataMax: number) => Math.max(1, Number(((dataMax || 0) * 1.3).toFixed(1)))]} tick={{ fill: '#2dd4bf', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ background: 'rgba(11,17,23,0.96)', border: '1px solid rgba(45,212,191,0.45)', borderRadius: 14, fontSize: 12, color: '#F0F2E9' }} />
                    <Bar yAxisId="disk" dataKey="disk_percent" name="Disk %" fill="url(#diskBarGrad)" radius={[6, 6, 0, 0]} maxBarSize={14} />
                    <Bar yAxisId="net" dataKey="network_mbps" name="Network (Mbps)" fill="url(#netBarGrad)" radius={[6, 6, 0, 0]} maxBarSize={14} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>
          </div>

          <GlassCard className="p-5 border-slate-700/60 bg-gradient-to-b from-[#121B23]/92 to-[#0B1117]/96">
            <div className="flex items-center justify-between gap-2 flex-wrap mb-4">
              <h3 className="font-display text-sm font-bold text-[#F0F2E9] flex items-center gap-2">
                <Activity className="w-4 h-4 text-[#E5A36B]" /> API Performance & Availability
              </h3>
              <select
                value={signalFilter}
                onChange={(e) => setSignalFilter(e.target.value as any)}
                className="rounded-full bg-[#0A0F14] border border-slate-700/70 px-3.5 py-1.5 text-xs text-[#F0F2E9] focus:outline-none"
              >
                <option value="all">All Signals</option>
                <option value="anomaly">Attention Only</option>
                <option value="normal">Normal Only</option>
              </select>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-[#8A9AA8] border-b border-slate-700/60">
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Clock className="w-3.5 h-3.5 text-[#E5A36B]" /> Time</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Server className="w-3.5 h-3.5 text-slate-400" /> Source</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Cpu className="w-3.5 h-3.5 text-sky-400" /> CPU</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Gauge className="w-3.5 h-3.5 text-[#a78bfa]" /> Memory</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Zap className="w-3.5 h-3.5 text-amber-400" /> Latency</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Hourglass className="w-3.5 h-3.5 text-red-400" /> Error Rate</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Server className="w-3.5 h-3.5 text-[#E5A36B]" /> Disk</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><Signal className="w-3.5 h-3.5 text-teal-400" /> Network</span></th>
                    <th className="py-2.5 pr-4"><span className="inline-flex items-center gap-1.5"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> Availability</span></th>
                    <th className="py-2.5"><span className="inline-flex items-center gap-1.5"><Signal className="w-3.5 h-3.5 text-green-400" /> Signal</span></th>
                  </tr>
                </thead>
                <tbody>
                  {tableRows.map((m: any, i: number) => (
                    <tr key={i} className="border-b border-slate-800/70 hover:bg-slate-800/40 transition-colors">
                      <td className="py-3 pr-4 text-[#6F5849] font-semibold font-mono">{m.label}</td>
                      <td className="py-3 pr-4 text-[#6F5849] font-medium">{m.source_label}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.cpu_percent !== null && m.cpu_percent !== undefined ? `${m.cpu_percent}%` : '—'}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.memory_percent !== null && m.memory_percent !== undefined ? `${m.memory_percent}%` : '—'}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.api_latency_ms !== null && m.api_latency_ms !== undefined ? `${m.api_latency_ms} ms` : '—'}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.error_rate_percent !== null && m.error_rate_percent !== undefined ? `${m.error_rate_percent}%` : '—'}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.disk_percent !== null && m.disk_percent !== undefined ? `${m.disk_percent}%` : '—'}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.network_mbps !== null && m.network_mbps !== undefined ? `${m.network_mbps} Mbps` : '—'}</td>
                      <td className="py-3 pr-4 text-[#F0F2E9] font-semibold">{m.availability_percent !== null && m.availability_percent !== undefined ? `${m.availability_percent}%` : '—'}</td>
                      <td className="py-3">
                        {m.anomaly_flag ? (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold bg-red-500/20 text-red-400 border border-red-500/60 shadow-[0_0_12px_rgba(239,68,68,0.28)]">
                            <AlertTriangle className="w-3 h-3" /> Attention
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold bg-green-500/18 text-green-400 border border-green-500/55 shadow-[0_0_10px_rgba(34,197,94,0.22)]">
                            <CheckCircle2 className="w-3 h-3" /> Normal
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </GlassCard>
        </>
      )}
    </div>
  );
}
