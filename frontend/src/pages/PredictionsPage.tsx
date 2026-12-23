import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, PieChart, Pie, Cell,
} from 'recharts';
import { AlertTriangle, History, TrendingUp, Info } from 'lucide-react';
import { api } from '../services/api';
import type { Application } from '../types';
import { GlassCard, PageHeader, SeverityBadge, DataOriginBadge, LoadingSkeleton, formatTime } from '../components/ui';

const PIE_COLORS = ['#38bdf8', '#a78bfa', '#E5A36B', '#2dd4bf', '#22c55e', '#ef4444'];

export function PredictionsPage({
  selectedApp,
  notify,
}: {
  selectedApp: Application | null;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [data, setData] = useState<any | null>(null);
  const [scopeAll, setScopeAll] = useState(true);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api.predictions(scopeAll ? undefined : selectedApp?.id)
      .then(setData)
      .catch((e) => notify('error', e.message))
      .finally(() => setLoading(false));
  }, [selectedApp?.id, scopeAll]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Predictive Intelligence & Incident Memory"
        subtitle="Learn from historical investigations to spot recurring weaknesses and repeated failure patterns — always stating uncertainty honestly."
        right={
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 px-3 py-2 rounded-xl bg-navy-950 border border-slate-700 cursor-pointer">
            <input type="checkbox" checked={scopeAll} onChange={(e) => setScopeAll(e.target.checked)} className="accent-cyan-400" />
            Include All Applications
          </label>
        }
      />

      {loading || !data ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <>
          <div className="prediction-disclaimer p-3.5 rounded-xl border text-xs flex items-center gap-2">
            <Info className="w-4 h-4 shrink-0" />
            <span>{data.disclaimer}</span>
          </div>

          {data.total_historical_records === 0 ? (
            <GlassCard className="p-10 text-center">
              <History className="w-10 h-10 text-cyan-300 mx-auto mb-3" />
              <h3 className="font-display text-base font-bold text-white">No historical incidents recorded yet</h3>
              <p className="text-xs text-slate-400 max-w-md mx-auto mt-1">
                Connect an application and run real investigations to build your incident memory. Recurring pattern detection will activate automatically as investigations complete.
              </p>
            </GlassCard>
          ) : (
            <>
              {/* Recurring Warnings */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {(data.recurring_warnings || []).map((w: any, i: number) => (
                  <GlassCard key={i} className="prediction-warning-card p-5 border">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-amber-300">
                        <AlertTriangle className="w-4 h-4" /> Recurring Pattern
                      </span>
                      <DataOriginBadge isDemo={w.is_demo} />
                    </div>
                    <h3 className="font-display text-sm font-bold text-white">{w.pattern_title}</h3>
                    <div className="text-xs text-slate-300 mt-2">
                      Observed <strong className="text-amber-200">{w.occurrences} time(s)</strong> · Component: <code className="text-cyan-300">{w.affected_component}</code>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1.5">{w.uncertainty_note}</div>
                    <div className="flex flex-wrap gap-1 mt-3">
                      {w.supporting_incidents.map((id: string) => (
                        <span key={id} className="px-2 py-0.5 rounded bg-navy-950 border border-slate-700 font-mono text-[10px] text-cyan-200">{id}</span>
                      ))}
                    </div>
                  </GlassCard>
                ))}
              </div>

              {/* Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                <GlassCard className="prediction-chart-card p-5 lg:col-span-2">
                  <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2 mb-3">
                    <TrendingUp className="w-4 h-4 text-cyan-300" /> Historical Incident Trend
                  </h3>
                  <div className="h-60">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.incident_trends || []}>
                        <CartesianGrid stroke="rgba(148,163,184,0.14)" strokeDasharray="3 3" />
                        <XAxis dataKey="date" tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                        <YAxis allowDecimals={false} tick={{ fill: '#8A9AA8', fontSize: 10 }} />
                        <Tooltip contentStyle={{ background: '#0F171E', border: '1px solid rgba(56,189,248,0.45)', borderRadius: 12, color: '#F0F2E9' }} />
                        <Bar dataKey="incidents" name="Total Incidents" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="high_or_critical" name="High / Critical" fill="#ef4444" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </GlassCard>

                <GlassCard className="prediction-chart-card p-5">
                  <h3 className="font-display text-sm font-semibold text-white mb-3">Category Distribution</h3>
                  <div className="h-60">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie data={data.category_distribution || []} dataKey="count" nameKey="category" innerRadius={48} outerRadius={80} paddingAngle={3}>
                          {(data.category_distribution || []).map((_: any, idx: number) => (
                            <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip contentStyle={{ background: '#0F171E', border: '1px solid rgba(56,189,248,0.45)', borderRadius: 12, color: '#F0F2E9' }} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </GlassCard>
              </div>

              {/* Historical Incident Memory Table */}
              <GlassCard className="p-5">
                <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2 mb-3">
                  <History className="w-4 h-4 text-violet-300" /> Stored Incident Memory ({data.total_historical_records})
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-left text-slate-400 border-b border-slate-700/60">
                        <th className="py-2 pr-3">ID</th>
                        <th className="py-2 pr-3">App</th>
                        <th className="py-2 pr-3">Title & Root Cause Summary</th>
                        <th className="py-2 pr-3">Component</th>
                        <th className="py-2 pr-3">Severity</th>
                        <th className="py-2">Occurred</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(data.recent_history || []).map((h: any) => (
                        <tr key={h.id} className="border-b border-slate-800/60">
                          <td className="py-2.5 pr-3 font-mono text-cyan-300">{h.incident_id}</td>
                          <td className="py-2.5 pr-3 font-mono text-slate-400">{h.application_id}</td>
                          <td className="py-2.5 pr-3">
                            <div className="text-white font-medium">{h.title}</div>
                            <div className="text-[11px] text-slate-400">{h.root_cause_summary}</div>
                          </td>
                          <td className="py-2.5 pr-3 text-slate-300">{h.affected_component}</td>
                          <td className="py-2.5 pr-3"><SeverityBadge severity={h.severity} /></td>
                          <td className="py-2.5 text-slate-400 whitespace-nowrap">{formatTime(h.occurred_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </GlassCard>
            </>
          )}
        </>
      )}
    </div>
  );
}
