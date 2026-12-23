import React, { useEffect, useState } from 'react';
import {
  Bot, Play, Loader2, CheckCircle2, Sparkles, Lightbulb, ArrowRight,
  Cpu, Database, Clock, ShieldCheck, BarChart3, Rocket, Crown, FileText,
} from 'lucide-react';
import { api } from '../services/api';
import type { AgentTask, AgentFinding, Incident, PageRoute } from '../types';
import { GlassCard, PageHeader, SeverityBadge, LoadingSkeleton } from '../components/ui';
import { AgentFlowGraph, AGENT_VISUAL_MAP } from '../components/AgentFlowGraph';

function MiniAreaSpark({ color, id }: { color: string; id: string }) {
  return (
    <svg viewBox="0 0 80 26" className="w-16 h-6 opacity-85 shrink-0">
      <defs>
        <linearGradient id={`agsp-${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.45" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d="M0 22 L12 19 L22 21 L34 12 L46 15 L58 6 L70 11 L80 4 L80 26 L0 26 Z" fill={`url(#agsp-${id})`} />
      <path d="M0 22 L12 19 L22 21 L34 12 L46 15 L58 6 L70 11 L80 4" fill="none" stroke={color} strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function AgentsPage({
  selectedIncidentId,
  onSelectIncident,
  selectedAppId,
  onNavigate,
  onOpenIncident,
  notify,
}: {
  selectedIncidentId: string | null;
  onSelectIncident: (id: string) => void;
  selectedAppId: string | null;
  onNavigate: (r: PageRoute) => void;
  onOpenIncident: (id: string) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [activeId, setActiveId] = useState<string | null>(selectedIncidentId);
  const [data, setData] = useState<any | null>(null);
  const [extra, setExtra] = useState<any>({ kpis: {}, hypotheses: [], recommendations: [], verification: null });
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [inspectorTab, setInspectorTab] = useState<'details' | 'analysis' | 'evidence' | 'actions'>('details');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  const loadIncidents = async () => {
    const res = await api.listIncidents({ application_id: selectedAppId || undefined });
    setIncidents(res.incidents);
    if (!activeId && res.incidents.length) setActiveId(res.incidents[0].id);
  };

  const loadOrch = async (incId?: string | null) => {
    setLoading(true);
    try {
      const [res, dash, rc] = await Promise.all([
        api.orchestration(incId || undefined),
        api.dashboard(selectedAppId || undefined, 12).catch(() => null),
        api.rootCause(incId || undefined).catch(() => null),
      ]);
      setData(res);
      setExtra({
        kpis: dash?.kpis || {},
        hypotheses: rc?.hypotheses || [],
        recommendations: rc?.recommendations || [],
        verification: rc?.verification || null,
      });
      if (res.tasks?.length && !selectedAgentId) {
        const preferred = res.tasks.find((t: AgentTask) => t.agent_id === 'cpu_agent') || res.tasks[0];
        setSelectedAgentId(preferred.agent_id);
      }
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents();
  }, [selectedAppId]);

  useEffect(() => {
    loadOrch(activeId);
  }, [activeId]);

  const handleRun = async () => {
    const target = activeId || data?.incident?.id;
    if (!target) return;
    setRunning(true);
    try {
      const res = await api.investigateIncident(target);
      notify('success', `Supervisor routed ${res.selected_agents.length} specialist agent(s).`);
      await loadOrch(target);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setRunning(false);
    }
  };

  const tasks: AgentTask[] = data?.tasks || [];
  const findings: AgentFinding[] = data?.findings || [];
  const evidence: any[] = data?.evidence || [];
  const catalog: any[] = data?.catalog || [];
  const activeTask = tasks.find((t) => t.agent_id === selectedAgentId) || null;
  const activeFinding = findings.find((f) => f.agent_id === selectedAgentId) || null;
  const activeMeta = catalog.find((c) => c.agent_id === selectedAgentId) || null;
  const primaryHyp = extra.hypotheses?.[0] || null;
  const topRec = extra.recommendations?.[0] || null;
  const targetIncId = activeId || data?.incident?.id;

  const doneTasks = tasks.filter((t) => t.status === 'completed' || t.status === 'waiting_for_evidence').length;
  const progPct = tasks.length ? Math.round((doneTasks / tasks.length) * 100) : 0;
  const confPct = extra.verification?.confidence_score
    ? Math.round(extra.verification.confidence_score * 100)
    : data?.session?.confidence_score
    ? Math.round(data.session.confidence_score * 100)
    : 0;
  const cpuVal = extra.kpis?.cpu_percent;
  const memVal = extra.kpis?.memory_percent;
  const latVal = extra.kpis?.api_latency_ms;

  const activeVis = AGENT_VISUAL_MAP[selectedAgentId || 'cpu_agent'] || AGENT_VISUAL_MAP.cpu_agent;
  const ActiveIcon = activeVis.icon;
  const ringR = 32;
  const ringC = 2 * Math.PI * ringR;
  const ringOff = ringC - (progPct / 100) * ringC;

  return (
    <div className="space-y-4 pb-6">
      <PageHeader
        title="Multi-Agent AI Investigation Center"
        subtitle="Real-time specialist orchestration, causal reasoning graph, and evidence-grounded agent inspection."
        right={
          <>
            <select
              value={targetIncId || ''}
              onChange={(e) => {
                setActiveId(e.target.value);
                onSelectIncident(e.target.value);
                setSelectedAgentId(null);
              }}
              className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white max-w-[260px]"
            >
              {incidents.length === 0 ? (
                <option value="">No incidents yet</option>
              ) : (
                incidents.map((i) => <option key={i.id} value={i.id}>{i.id} — {i.title.slice(0, 38)}</option>)
              )}
            </select>
            <button
              disabled={running || !targetIncId}
              onClick={handleRun}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-600 text-xs font-semibold text-white shadow-glowCyan disabled:opacity-50"
            >
              {running ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              {tasks.length ? 'Re-Run Orchestration' : 'Start AI Investigation'}
            </button>
          </>
        }
      />

      {loading && !data ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <>
          {/* TOP: Glowing Agent Cards Grid (Individual Colors + Mini Area Sparkline + Active Status) */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3">
            {catalog.map((c) => {
              const isSup = c.agent_id === 'supervisor';
              const isActive = isSup || tasks.some((t) => t.agent_id === c.agent_id);
              const isSel = selectedAgentId === c.agent_id;
              const vis = AGENT_VISUAL_MAP[c.agent_id] || AGENT_VISUAL_MAP.code_analysis_agent;
              const Icon = isSup ? Crown : vis.icon;
              const accent = isSup ? '#E5A36B' : vis.color;

              return (
                <button
                  key={c.agent_id}
                  type="button"
                  onClick={() => {
                    if (!isSup && tasks.some((t) => t.agent_id === c.agent_id)) {
                      setSelectedAgentId(c.agent_id);
                    }
                  }}
                  className={`agent-roster-card relative text-left p-4 rounded-2xl border-2 bg-gradient-to-b from-[#131C24]/92 to-[#0B1117]/98 overflow-hidden transition-all duration-200 ${
                    isActive ? 'hover:scale-[1.02] cursor-pointer' : 'opacity-65 hover:opacity-90'
                  } ${isSel ? 'ring-2 ring-[#E5A36B]/85' : ''}`}
                  style={{
                    borderColor: isActive ? `${accent}95` : 'rgba(71,85,105,0.45)',
                    boxShadow: isActive ? `0 0 20px ${accent}24, inset 0 0 18px ${accent}12` : 'none',
                  }}
                >
                  <div className="flex items-start gap-2.5">
                    <div
                      className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 border-2"
                      style={{ backgroundColor: `${accent}1e`, borderColor: `${accent}55`, color: accent }}
                    >
                      <Icon className="w-5 h-5" strokeWidth={2.4} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="font-display font-extrabold text-[13.5px] text-white truncate">{c.agent_name}</div>
                      <div className="text-[10.5px] font-medium text-slate-300/90 line-clamp-2 leading-snug mt-1">{c.purpose}</div>
                    </div>
                  </div>
                  <div className="flex items-end justify-between gap-2 mt-2.5">
                    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[9.5px] font-semibold border ${
                      isActive
                        ? 'bg-emerald-500/12 border-emerald-400/35 text-emerald-300'
                        : 'bg-slate-800/70 border-slate-700 text-slate-400'
                    }`}>
                      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: isActive ? accent : '#64748b' }} />
                      {isActive ? 'Active' : 'Standby'}
                    </span>
                    <MiniAreaSpark color={isActive ? accent : '#475569'} id={c.agent_id} />
                  </div>
                </button>
              );
            })}
          </div>

          {/* MIDDLE: Causal Investigation Graph (8 cols) + Tabbed Agent Inspector (4 cols) */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
            <div className="xl:col-span-8">
              {tasks.length > 0 ? (
                <AgentFlowGraph
                  tasks={tasks}
                  findings={findings}
                  rootCauseTitle={primaryHyp?.title}
                  selectedAgentId={selectedAgentId}
                  onSelectAgent={(id) => {
                    setSelectedAgentId(id);
                    setInspectorTab('details');
                  }}
                  onOpenRootCause={() => onNavigate('root-cause')}
                  incidentTitle={data?.incident?.title}
                />
              ) : (
                <GlassCard className="h-[465px] flex flex-col items-center justify-center text-center p-8">
                  <Bot className="w-12 h-12 text-cyan-300 mb-3" />
                  <h3 className="font-display text-lg font-bold text-white">Supervisor Ready</h3>
                  <p className="text-sm text-slate-400 max-w-md mt-1 mb-4">
                    Select an incident and click <strong>Start AI Investigation</strong> to launch parallel specialist agents.
                  </p>
                  {targetIncId && (
                    <button onClick={handleRun} className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-600 text-sm font-semibold text-white">
                      Launch Investigation
                    </button>
                  )}
                </GlassCard>
              )}
            </div>

            {/* Right: Tabbed Agent Inspector */}
            <GlassCard className="xl:col-span-4 flex flex-col h-[465px] overflow-hidden border-slate-700/65 bg-gradient-to-b from-[#121B23]/95 to-[#0B1117]/98">
              {/* Inspector Header */}
              <div className="flex items-center justify-between px-5 py-3.5 border-b border-slate-800/80">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-violet-300" />
                  <h2 className="font-display text-base font-bold text-white">Agent Inspector</h2>
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 border border-emerald-400/40 text-emerald-300">
                  Online
                </span>
              </div>

              {/* 4 Tabs: Details | Analysis | Evidence | Actions */}
              <div className="grid grid-cols-4 border-b border-slate-800/80 text-xs font-medium">
                {(['details', 'analysis', 'evidence', 'actions'] as const).map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setInspectorTab(tab)}
                    className={`py-2.5 capitalize transition-colors border-b-2 ${
                      inspectorTab === tab
                        ? 'border-violet-400 text-white bg-violet-500/10'
                        : 'border-transparent text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {tab}
                  </button>
                ))}
              </div>

              {/* Tab Body */}
              <div className="flex-1 overflow-y-auto p-4 space-y-3.5 text-xs">
                {activeTask ? (
                  <>
                    {/* Selected Agent Banner */}
                    <div className="p-3 rounded-xl bg-navy-950/80 border border-slate-700/60 flex items-center justify-between gap-2.5">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <div
                          className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 border"
                          style={{ backgroundColor: `${activeVis.color}20`, borderColor: `${activeVis.color}60`, color: activeVis.color }}
                        >
                          <ActiveIcon className="w-5 h-5" />
                        </div>
                        <div className="min-w-0">
                          <div className="font-display font-bold text-sm text-white truncate">{activeTask.agent_name}</div>
                          <div className="text-[10.5px] text-slate-400 truncate">{activeTask.agent_role}</div>
                        </div>
                      </div>
                      <MiniAreaSpark color={activeVis.color} id="insp" />
                    </div>

                    {inspectorTab === 'details' && (
                      <>
                        <div>
                          <div className="font-display text-xs font-bold text-white mb-2">Key Findings</div>
                          <div className="space-y-2">
                            {(activeFinding ? [activeFinding.title, activeFinding.finding_text, `Confidence: ${Math.round(activeFinding.confidence * 100)}%`] : [activeTask.current_task]).map((line, i) => (
                              <div key={i} className="flex items-start gap-2 text-slate-200 leading-snug">
                                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                                <span>{line}</span>
                              </div>
                            ))}
                          </div>
                        </div>

                        <div className="p-3 rounded-xl bg-violet-500/12 border border-violet-400/35 flex items-start gap-2.5">
                          <Lightbulb className="w-4 h-4 text-violet-300 shrink-0 mt-0.5" />
                          <div>
                            <div className="font-semibold text-white text-[11.5px]">Recommendation</div>
                            <p className="text-slate-300 text-[11px] mt-0.5">
                              {topRec ? topRec.title : 'Run verification and review affected logs in staging.'}
                            </p>
                          </div>
                        </div>
                      </>
                    )}

                    {inspectorTab === 'analysis' && (
                      <div className="space-y-2.5">
                        <div className="p-3 rounded-xl bg-navy-950/70 border border-slate-800">
                          <div className="text-[10px] uppercase text-slate-400 mb-1">Agent Purpose</div>
                          <p className="text-slate-200">{activeMeta?.purpose || activeTask.agent_role}</p>
                        </div>
                        <div className="p-3 rounded-xl bg-cyan-500/10 border border-cyan-400/30">
                          <div className="text-[10px] uppercase text-cyan-300 mb-1">Why Supervisor Selected It</div>
                          <p className="text-slate-200">{activeTask.selection_reason}</p>
                        </div>
                        {activeFinding && (
                          <div className="p-3 rounded-xl bg-navy-950/70 border border-slate-800 flex items-center justify-between">
                            <span className="text-slate-300">Finding Severity</span>
                            <SeverityBadge severity={activeFinding.severity} />
                          </div>
                        )}
                      </div>
                    )}

                    {inspectorTab === 'evidence' && (
                      <div className="space-y-2">
                        {evidence
                          .filter((e) => !activeFinding?.evidence_refs?.length || activeFinding.evidence_refs.includes(e.id) || e.related_agent === activeTask.agent_name)
                          .slice(0, 4)
                          .map((e) => (
                            <div key={e.id} className="p-2.5 rounded-xl bg-navy-950/80 border border-slate-800">
                              <div className="flex justify-between font-mono text-[10px] text-cyan-300">
                                <span>{e.id}</span>
                                <span className="text-emerald-300 uppercase">{e.verification_status.replace(/_/g, ' ')}</span>
                              </div>
                              <div className="text-slate-200 mt-1">{e.description}</div>
                              {e.raw_snippet && <code className="block text-[10px] text-slate-400 mt-1 truncate">{e.raw_snippet}</code>}
                            </div>
                          ))}
                      </div>
                    )}

                    {inspectorTab === 'actions' && (
                      <div className="space-y-2">
                        <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-400/30 text-[11px] text-amber-200">
                          Read-only advisory mode — no changes are executed automatically.
                        </div>
                        {(extra.recommendations || []).slice(0, 3).map((r: any) => (
                          <div key={r.id} className="p-2.5 rounded-xl bg-navy-950/70 border border-slate-800">
                            <div className="font-semibold text-white">{r.title}</div>
                            <div className="text-[11px] text-slate-400 mt-0.5">{r.expected_impact}</div>
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-slate-400 py-10 text-center">Click any active agent card or graph node to inspect its findings.</p>
                )}
              </div>

              {/* Bottom CTA matching screenshot */}
              <div className="p-3.5 border-t border-slate-800/80 bg-navy-950/60">
                <button
                  onClick={() => targetIncId ? onOpenIncident(targetIncId) : onNavigate('history')}
                  className="w-full py-2.5 rounded-full bg-gradient-to-r from-violet-500 via-purple-500 to-fuchsia-500 text-xs font-bold text-white shadow-[0_0_22px_rgba(168,85,247,0.45)] hover:opacity-95 inline-flex items-center justify-center gap-1.5"
                >
                  <FileText className="w-3.5 h-3.5" /> View Detailed Report <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </GlassCard>
          </div>

          {/* BOTTOM: 3-Column Command Strip (Key Insights | Investigation Progress | Next Step) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            {/* Key Insights */}
            <GlassCard className="lg:col-span-4 p-4">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-display text-sm font-bold text-white flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-violet-300" /> Key Insights
                </h3>
                <button onClick={() => onNavigate('monitoring')} className="text-[11px] text-cyan-300 hover:underline inline-flex items-center gap-1">
                  View All <ArrowRight className="w-3 h-3" />
                </button>
              </div>
              <div className="grid grid-cols-4 gap-2">
                {[
                  { icon: Cpu, val: cpuVal !== null && cpuVal !== undefined ? `${cpuVal}%` : '—', lbl: 'CPU Usage', sub: (cpuVal || 0) >= 85 ? 'Attention' : 'Healthy', c: (cpuVal || 0) >= 85 ? '#ef4444' : '#22c55e' },
                  { icon: Database, val: memVal !== null && memVal !== undefined ? `${memVal}%` : '—', lbl: 'Memory', sub: (memVal || 0) >= 80 ? 'Attention' : 'Healthy', c: (memVal || 0) >= 80 ? '#ef4444' : '#22c55e' },
                  { icon: Clock, val: latVal !== null && latVal !== undefined ? `${(latVal / 1000).toFixed(2)}s` : '—', lbl: 'Response', sub: (latVal || 0) >= 500 ? 'Attention' : 'Healthy', c: (latVal || 0) >= 500 ? '#ef4444' : '#22c55e' },
                  { icon: ShieldCheck, val: `${confPct}%`, lbl: 'Confidence', sub: 'Verified', c: '#E5A36B' },
                ].map((k) => (
                  <div key={k.lbl} className="p-2.5 rounded-xl bg-navy-950/75 border border-slate-800 text-center">
                    <k.icon className="w-4 h-4 mx-auto mb-1" style={{ color: k.c }} />
                    <div className="font-display text-sm font-bold text-white">{k.val}</div>
                    <div className="text-[9.5px] text-slate-400 truncate mt-0.5">{k.lbl}</div>
                    <div className="text-[9px] text-slate-500">({k.sub})</div>
                  </div>
                ))}
              </div>
            </GlassCard>

            {/* Investigation Progress */}
            <GlassCard className="lg:col-span-4 p-4">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles className="w-4 h-4 text-cyan-300" />
                <h3 className="font-display text-sm font-bold text-white">Investigation Progress</h3>
              </div>
              <div className="flex items-center gap-4">
                <div className="relative w-20 h-20 flex items-center justify-center shrink-0">
                  <svg width="80" height="80" className="-rotate-90">
                    <circle cx="40" cy="40" r={ringR} stroke="rgba(148,163,184,0.22)" strokeWidth="7" fill="none" />
                    <circle
                      cx="40" cy="40" r={ringR}
                      stroke={progPct >= 100 ? '#22c55e' : '#38bdf8'} strokeWidth="7" fill="none" strokeLinecap="round"
                      strokeDasharray={ringC} strokeDashoffset={ringOff}
                      style={{ filter: `drop-shadow(0 0 8px ${progPct >= 100 ? '#22c55e' : '#38bdf8'})`, transition: 'stroke-dashoffset 0.6s ease' }}
                    />
                  </svg>
                  <span className="absolute font-display text-base font-bold text-white">{progPct}%</span>
                </div>
                <div className="flex-1 space-y-1.5 text-[11px]">
                  {[
                    ['Collecting Agent Insights', tasks.length > 0],
                    ['Analyzing Correlations', findings.length > 0],
                    ['Identifying Root Cause', Boolean(primaryHyp)],
                    ['Verification Complete', Boolean(extra.verification)],
                  ].map(([lbl, ok]) => (
                    <div key={String(lbl)} className="flex items-center gap-2">
                      <CheckCircle2 className={`w-3.5 h-3.5 shrink-0 ${ok ? 'text-emerald-400' : 'text-slate-600'}`} />
                      <span className={ok ? 'text-slate-200' : 'text-slate-500'}>{lbl}</span>
                    </div>
                  ))}
                </div>
                <div className="text-right shrink-0">
                  <div className="text-[10px] text-amber-300 font-semibold">STATUS</div>
                  <div className="font-display text-xs font-bold text-white mt-0.5">
                    {progPct >= 100 ? 'Complete' : 'Ready'}
                  </div>
                </div>
              </div>
            </GlassCard>

            {/* Next Step CTA Card */}
            <div
              className="next-step-card lg:col-span-4 rounded-2xl p-5 border border-[#A78B71]/70 relative overflow-hidden flex items-center justify-between gap-3"
              style={{
                background: 'linear-gradient(135deg, #6F5849 0%, #A78B71 58%, #E5BF89 100%)',
                boxShadow: '0 10px 24px rgba(111,88,73,0.18)',
              }}
            >
              <div className="space-y-2 z-10">
                <div className="inline-flex items-center gap-1.5 text-[11px] font-bold text-[#F6EBCE]">
                  <Sparkles className="w-3.5 h-3.5 text-[#F6EBCE]" /> Next Step
                </div>
                <h3 className="font-display text-lg font-extrabold text-[#F6EBCE] leading-tight">
                  Review Findings & Plan Next Action
                </h3>
                <p className="text-xs font-semibold text-[#F6EBCE]">Advisory recommendations ready for human review.</p>
                <button
                  onClick={() => onNavigate('root-cause')}
                  className="mt-1 inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#F6EBCE] hover:bg-[#E5BF89] text-[#6F5849] text-xs font-extrabold shadow-lg transition-colors"
                >
                  Take Action <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="w-16 h-16 rounded-2xl bg-[#F6EBCE]/25 border-2 border-[#F6EBCE]/70 flex items-center justify-center shrink-0 z-10">
                <Rocket className="w-9 h-9 text-[#F6EBCE] -rotate-12" />
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
