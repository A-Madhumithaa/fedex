import React, { useEffect, useState } from 'react';
import { FileDown, History, Play, FileText, Loader2, X, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';
import type { Incident } from '../types';
import { GlassCard, PageHeader, DataOriginBadge, LoadingSkeleton, formatTime } from '../components/ui';

export function HistoryReportsPage({
  selectedAppId,
  reportsMode = false,
  onOpenIncident,
  notify,
}: {
  selectedAppId: string | null;
  reportsMode?: boolean;
  onOpenIncident: (id: string) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [sessions, setSessions] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [genIncidentId, setGenIncidentId] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [replayData, setReplayData] = useState<any | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [h, r, i] = await Promise.all([
        api.history(undefined),
        api.listReports(undefined),
        api.listIncidents({}),
      ]);
      setSessions(h.sessions || []);
      setReports(r.reports || []);
      setIncidents(i.incidents || []);
      if (!genIncidentId && i.incidents?.length) setGenIncidentId(i.incidents[0].id);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedAppId]);

  const handleGenerate = async () => {
    if (!genIncidentId) return;
    setBusy(true);
    try {
      const res = await api.generateReport(genIncidentId);
      notify('success', `Generated ${res.report.file_name}`);
      await load();
      window.open(res.report.download_url, '_blank');
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleReplay = async (sessionId: string) => {
    try {
      const res = await api.replay(sessionId);
      setReplayData(res);
    } catch (e: any) {
      notify('error', e.message);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={reportsMode ? 'Report Viewer & PDF Downloads' : 'Investigation History & Reports'}
        subtitle="Audit past multi-agent sessions, replay decision timelines step by step, and export professional downloadable PDF reports."
        right={
          <div className="flex items-center gap-2 flex-wrap">
            <select value={genIncidentId} onChange={(e) => setGenIncidentId(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white max-w-[230px]">
              {incidents.map((inc) => <option key={inc.id} value={inc.id}>{inc.id} — {inc.title.slice(0, 32)}</option>)}
            </select>
            <button disabled={busy || !genIncidentId} onClick={handleGenerate} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-xs font-semibold text-white shadow-glowCyan disabled:opacity-50">
              {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <FileDown className="w-3.5 h-3.5" />}
              Generate PDF Report
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <div className="space-y-6">
          {/* Generated PDF Reports */}
          <GlassCard className="p-5">
            <h2 className="font-display text-base font-semibold text-white flex items-center gap-2 mb-3">
              <FileText className="w-4 h-4 text-cyan-300" /> Generated PDF Reports ({reports.length})
            </h2>
            {reports.length === 0 ? (
              <p className="text-xs text-slate-400 py-6 text-center">No PDF reports generated yet. Choose an incident above and click <strong>Generate PDF Report</strong>.</p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {reports.map((rep) => (
                  <div key={rep.id} className="p-4 rounded-xl bg-navy-900/60 border border-slate-700/50 flex flex-col justify-between gap-3">
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] text-cyan-300">{rep.id}</span>
                        <DataOriginBadge isDemo={rep.is_demo} />
                      </div>
                      <div className="font-semibold text-sm text-white mt-1 line-clamp-2">{rep.title}</div>
                      <div className="text-[11px] text-slate-400 mt-1">{rep.application_id} · {formatTime(rep.created_at)}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <a href={rep.download_url} target="_blank" rel="noreferrer" className="flex-1 text-center py-1.5 rounded-lg bg-cyan-500/15 border border-cyan-400/35 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25">
                        Download PDF
                      </a>
                      <button onClick={() => onOpenIncident(rep.incident_id)} className="px-3 py-1.5 rounded-lg border border-slate-700 text-xs text-slate-300 hover:text-white">
                        Open
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </GlassCard>

          {/* Investigation Sessions History */}
          {!reportsMode && (
            <GlassCard className="p-5">
              <h2 className="font-display text-base font-semibold text-white flex items-center gap-2 mb-3">
                <History className="w-4 h-4 text-violet-300" /> Investigation Session History ({sessions.length})
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-slate-700/60">
                      <th className="py-2 pr-3">Session</th>
                      <th className="py-2 pr-3">Incident / App</th>
                      <th className="py-2 pr-3">Agents Used</th>
                      <th className="py-2 pr-3">Confidence</th>
                      <th className="py-2 pr-3">Started</th>
                      <th className="py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sessions.map((s) => (
                      <tr key={s.id} className="border-b border-slate-800/60">
                        <td className="py-3 pr-3 font-mono text-cyan-300">{s.id}</td>
                        <td className="py-3 pr-3">
                          <div className="text-white font-medium">{s.incident_id} — {s.incident_title}</div>
                          <div className="text-[11px] text-slate-400">{s.application_name} ({s.application_id})</div>
                        </td>
                        <td className="py-3 pr-3 text-slate-300">{(s.selected_agents || []).length} specialist(s)</td>
                        <td className="py-3 pr-3 font-mono text-emerald-300 font-semibold">{s.confidence_score ? `${Math.round(s.confidence_score * 100)}%` : '—'}</td>
                        <td className="py-3 pr-3 text-slate-400 whitespace-nowrap">{formatTime(s.started_at)}</td>
                        <td className="py-3 flex items-center gap-2">
                          <button onClick={() => handleReplay(s.id)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-violet-500/15 border border-violet-400/35 text-violet-200 hover:bg-violet-500/25">
                            <Play className="w-3 h-3" /> Replay
                          </button>
                          <button onClick={() => onOpenIncident(s.incident_id)} className="px-2.5 py-1 rounded-lg border border-slate-700 text-slate-300 hover:text-white">
                            Details
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </GlassCard>
          )}
        </div>
      )}

      {/* Replay Modal */}
      {replayData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-obsidian/80 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-2xl rounded-2xl p-6 border border-violet-400/35 max-h-[82vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
              <div>
                <h3 className="font-display text-lg font-bold text-white">Investigation Replay — {replayData.session_id}</h3>
                <p className="text-xs text-slate-400">{replayData.incident?.id}: {replayData.incident?.title}</p>
              </div>
              <button onClick={() => setReplayData(null)} className="text-slate-400 hover:text-white"><X className="w-5 h-5" /></button>
            </div>
            <div className="space-y-3 border-l border-violet-400/40 pl-4 ml-1">
              {(replayData.timeline || []).map((t: any, i: number) => (
                <div key={i} className="relative">
                  <span className="w-2.5 h-2.5 rounded-full bg-violet-400 absolute -left-[21px] top-1" />
                  <div className="text-xs font-semibold text-white">{t.title}</div>
                  <div className="text-[11px] text-slate-300">{t.detail}</div>
                  <div className="text-[10px] text-slate-500">{t.actor} · {formatTime(t.timestamp)}</div>
                </div>
              ))}
              {(replayData.agent_findings || []).map((f: any) => (
                <div key={f.id} className="p-3 rounded-xl bg-navy-900/70 border border-slate-700/50 text-xs">
                  <div className="flex items-center gap-1.5 text-emerald-300 font-semibold">
                    <CheckCircle2 className="w-3.5 h-3.5" /> {f.agent_name}
                  </div>
                  <div className="text-white mt-0.5">{f.title}</div>
                  <div className="text-slate-400 mt-0.5">{f.finding_text}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
