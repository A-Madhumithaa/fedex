import React, { useEffect, useState } from 'react';
import { Search, ArrowRight, AlertTriangle } from 'lucide-react';
import { api } from '../services/api';
import type { Application, Incident } from '../types';
import { GlassCard, PageHeader, SeverityBadge, DataOriginBadge, LoadingSkeleton, EmptyState, formatTime } from '../components/ui';

const CATEGORIES = [
  'Functional Bugs', 'Performance Issues', 'API Failures', 'Database Problems',
  'Security Weaknesses', 'Dependency Vulnerabilities', 'Runtime Exceptions',
  'Service Failures', 'Network Issues', 'Configuration Problems',
];

export function IncidentsPage({
  selectedApp,
  apps,
  onOpenIncident,
  notify,
}: {
  selectedApp: Application | null;
  apps: Application[];
  onOpenIncident: (id: string) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [severity, setSeverity] = useState('');
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('');
  const [scopeAll, setScopeAll] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.listIncidents({
        application_id: scopeAll ? undefined : selectedApp?.id,
        severity: severity || undefined,
        category: category || undefined,
        status: status || undefined,
        search: search || undefined,
      });
      setIncidents(res.incidents);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedApp?.id, severity, category, status, scopeAll]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Intelligent Incident Detection & Management"
        subtitle="Track abnormal runtime signals and confirmed static-code findings mapped to their exact Application ID."
      />

      {/* Filter Bar */}
      <GlassCard className="p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
            placeholder="Search incident ID, title, or component..."
            className="w-full rounded-xl bg-navy-950 border border-slate-700 pl-9 pr-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
          />
        </div>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white">
          <option value="">All Severities</option>
          {['critical', 'high', 'medium', 'low', 'informational'].map((s) => (
            <option key={s} value={s}>{s.toUpperCase()}</option>
          ))}
        </select>
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white">
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white">
          <option value="">All Statuses</option>
          {['open', 'investigating', 'mitigated', 'resolved', 'closed'].map((s) => (
            <option key={s} value={s}>{s.toUpperCase()}</option>
          ))}
        </select>
        <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input type="checkbox" checked={scopeAll} onChange={(e) => setScopeAll(e.target.checked)} className="accent-cyan-400" />
          All Apps
        </label>
        <button onClick={load} className="px-3 py-2 rounded-xl bg-cyan-500/15 border border-cyan-400/35 text-xs text-cyan-200 font-semibold">Apply</button>
      </GlassCard>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : incidents.length === 0 ? (
        <EmptyState
          icon={<AlertTriangle className="w-6 h-6" />}
          title="No matching incidents"
          description="Try clearing filters, switching to All Apps, or running a new scan to detect potential flaws."
        />
      ) : (
        <div className="space-y-3">
          {incidents.map((inc) => (
            <GlassCard key={inc.id} hover className="p-4">
              <button onClick={() => onOpenIncident(inc.id)} className="w-full text-left flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-semibold text-cyan-300">{inc.id}</span>
                    <SeverityBadge severity={inc.severity} />
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-800 text-slate-300 border border-slate-700">{inc.category}</span>
                    <span className="text-[10px] uppercase font-semibold text-slate-400">{inc.status}</span>
                    <DataOriginBadge isDemo={inc.is_demo} />
                  </div>
                  <div className="font-display text-base font-semibold text-white mt-1.5">{inc.title}</div>
                  <div className="text-xs text-slate-400 mt-1">
                    {inc.application_name} ({inc.application_id}) · Component: <span className="text-slate-200">{inc.affected_component}</span> · {formatTime(inc.detected_at)}
                  </div>
                </div>
                <div className="flex items-center gap-4 shrink-0">
                  {inc.confidence_score !== null && inc.confidence_score !== undefined && (
                    <div className="text-right">
                      <div className="text-[10px] text-slate-400 uppercase">Confidence</div>
                      <div className="font-display text-lg font-bold text-cyan-300">{Math.round(inc.confidence_score * 100)}%</div>
                    </div>
                  )}
                  <ArrowRight className="w-5 h-5 text-cyan-300" />
                </div>
              </button>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
}
