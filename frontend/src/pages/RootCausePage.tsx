import React, { useEffect, useState } from 'react';
import { GitBranch, Lightbulb, AlertTriangle, CheckCircle2, ExternalLink } from 'lucide-react';
import { api } from '../services/api';
import type { CausalNodeItem, Hypothesis, Incident, Recommendation } from '../types';
import { GlassCard, PageHeader, SeverityBadge, VerificationBadge, DataOriginBadge, LoadingSkeleton } from '../components/ui';
import { CausalFlowGraph } from '../components/CausalFlowGraph';

export function RootCausePage({
  selectedIncidentId,
  selectedAppId,
  causalOnly = false,
  notify,
}: {
  selectedIncidentId: string | null;
  selectedAppId: string | null;
  causalOnly?: boolean;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [activeId, setActiveId] = useState<string | null>(selectedIncidentId);
  const [data, setData] = useState<any | null>(null);
  const [selectedNode, setSelectedNode] = useState<CausalNodeItem | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listIncidents({ application_id: selectedAppId || undefined }).then((res) => {
      setIncidents(res.incidents);
      if (!activeId && res.incidents.length) setActiveId(res.incidents[0].id);
    });
  }, [selectedAppId]);

  useEffect(() => {
    setLoading(true);
    api.rootCause(activeId || undefined)
      .then((res) => {
        setData(res);
        setSelectedNode(res.hypotheses?.[0]?.causal_chain?.[0] || null);
      })
      .catch((e) => notify('error', e.message))
      .finally(() => setLoading(false));
  }, [activeId]);

  const hypotheses: Hypothesis[] = data?.hypotheses || [];
  const recs: Recommendation[] = data?.recommendations || [];
  const evidenceList: any[] = data?.evidence || [];
  const primary = hypotheses[0];
  const linkedEv = selectedNode?.evidence_ids?.length
    ? evidenceList.filter((e) => selectedNode.evidence_ids.includes(e.id))
    : [];
  const nodeColorMap: Record<string, string> = {
    possible_cause: 'text-amber-300',
    contributing_factor: 'text-[#c4b5fd]',
    confirmed_observation: 'text-sky-300',
    observed_symptom: 'text-red-400',
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={causalOnly ? 'Interactive Causal Graph' : 'Root Cause & Causal Analysis'}
        subtitle="Trace how changes, resource stress, and failures connect — plus advisory recommendations that always require human review."
        badge={data?.incident ? <DataOriginBadge isDemo={data.incident.is_demo} /> : null}
        right={
          <select value={activeId || data?.incident?.id || ''} onChange={(e) => setActiveId(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white max-w-[280px]">
            {incidents.map((i) => <option key={i.id} value={i.id}>{i.id} — {i.title.slice(0, 40)}</option>)}
          </select>
        }
      />

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : !primary ? (
        <GlassCard className="p-10 text-center">
          <GitBranch className="w-10 h-10 text-cyan-300 mx-auto mb-2" />
          <p className="text-sm text-slate-300">No causal analysis generated for this incident yet. Run an investigation from the Incident Details or Multi-Agent Center.</p>
        </GlassCard>
      ) : (
        <>
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
            <div className="xl:col-span-9">
              <CausalFlowGraph
                chain={primary.causal_chain}
                selectedNodeId={selectedNode?.id || null}
                onSelectNode={setSelectedNode}
                height={430}
              />
              <div className="flex flex-wrap gap-4 mt-3 text-[11px]">
                <span className="inline-flex items-center gap-1.5 text-sky-300"><span className="w-2.5 h-2.5 rounded-full bg-sky-400 shadow-[0_0_8px_#38bdf8]" /> Confirmed Observation</span>
                <span className="inline-flex items-center gap-1.5 text-[#c4b5fd]"><span className="w-2.5 h-2.5 rounded-full bg-[#a78bfa] shadow-[0_0_8px_#a78bfa]" /> Contributing Factor</span>
                <span className="inline-flex items-center gap-1.5 text-amber-300"><span className="w-2.5 h-2.5 rounded-full bg-amber-500 shadow-[0_0_8px_#f59e0b]" /> Possible Cause</span>
                <span className="inline-flex items-center gap-1.5 text-orange-300"><span className="w-2.5 h-2.5 rounded-full bg-orange-400 shadow-[0_0_8px_#fb923c]" /> Latency Symptom</span>
                <span className="inline-flex items-center gap-1.5 text-red-400"><span className="w-2.5 h-2.5 rounded-full bg-red-500 shadow-[0_0_8px_#ef4444]" /> Observed Symptom</span>
              </div>
            </div>

            <div className="xl:col-span-3 relative">
              {/* Futuristic stacked glass tab accent */}
              <div className="hidden xl:block absolute -top-2 right-6 h-3 w-28 rounded-t-xl bg-cyan-500/20 border-t border-x border-cyan-400/35" />
              <GlassCard className="causal-node-details p-5 space-y-4 h-full border-cyan-400/30 flex flex-col justify-between">
                <div className="space-y-3">
                  <div className="pb-2.5 border-b border-slate-700/60">
                    <h3 className="font-display text-sm font-bold text-white">Causal Node Details</h3>
                  </div>
                  {selectedNode ? (
                    <div className="space-y-3 text-xs">
                      <div className={`text-[10px] font-bold uppercase tracking-[0.09em] ${nodeColorMap[selectedNode.node_type] || 'text-cyan-300'}`}>
                        {selectedNode.node_type.replace(/_/g, ' ')}
                      </div>
                      <div className="font-display text-lg font-bold text-white leading-snug">{selectedNode.label}</div>
                      <p className="text-slate-300 leading-relaxed">{selectedNode.condition}</p>

                      {/* Evidence Preview Box styled like code/snippet inspector */}
                      <div className="evidence-code-preview rounded-xl border overflow-hidden">
                        <div className="flex items-center justify-between px-3 py-2 border-b evidence-preview-header">
                          <span className="font-mono text-[11px] font-bold truncate">
                            Linked Evidence: {selectedNode.evidence_ids?.[0] || 'None'}
                          </span>
                          <ExternalLink className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                        </div>
                        <div className="p-3 font-mono text-[11px] font-semibold leading-relaxed space-y-1">
                          {linkedEv.length > 0 ? (
                            <>
                              <div className="code-comment">1  // {linkedEv[0].source_system}</div>
                              <div className="code-key">2  status: <span className="code-string">"{linkedEv[0].verification_status}"</span></div>
                              <div className="code-key">3  component: <span className="code-number">"{linkedEv[0].component}"</span></div>
                              <div className="code-body break-words">4  {linkedEv[0].raw_snippet || linkedEv[0].description}</div>
                            </>
                          ) : (
                            <div className="text-slate-500">No evidence snippet attached to this step yet.</div>
                          )}
                        </div>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 py-8 text-center">Click any glowing node in the graph to inspect its condition and linked evidence.</p>
                  )}
                </div>

                {/* Bottom Advisory Badge */}
                <div className="flex items-center gap-2 px-3 py-2.5 rounded-xl bg-amber-500/10 border border-amber-400/35 text-amber-200 text-xs font-medium">
                  <AlertTriangle className="w-4 h-4 text-amber-300 shrink-0" />
                  <span>Advisory — Human Review Required</span>
                </div>
              </GlassCard>
            </div>
          </div>

          {!causalOnly && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {hypotheses.map((h) => (
                  <GlassCard key={h.id} className={`p-5 ${h.is_primary ? 'border-cyan-400/50' : ''}`}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
                        {h.is_primary ? 'Ranked #1 — Primary Hypothesis' : `Ranked #${h.rank} — Alternative`}
                      </span>
                      <span className="font-display text-xl font-bold text-white">{Math.round(h.confidence_score * 100)}%</span>
                    </div>
                    <h3 className="font-display text-base font-bold text-white mt-1">{h.title}</h3>
                    <p className="text-xs text-slate-300 mt-1.5">{h.explanation}</p>
                    <div className="mt-3 pt-3 border-t border-slate-800 text-[11px] text-slate-400">
                      Contributing factors: {h.contributing_factors.join(' · ')}
                    </div>
                  </GlassCard>
                ))}
              </div>

              <GlassCard className="p-5 space-y-4">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <div>
                    <h2 className="font-display text-base font-semibold text-white flex items-center gap-2">
                      <Lightbulb className="w-4 h-4 text-amber-300" /> Solution Recommendation Engine
                    </h2>
                    <p className="text-xs text-slate-400">Advisory troubleshooting steps — NEXORA never executes fixes automatically.</p>
                  </div>
                  <span className="inline-flex items-center gap-1.5 text-[11px] text-amber-200 bg-amber-500/10 border border-amber-400/30 px-2.5 py-1 rounded-full">
                    <AlertTriangle className="w-3.5 h-3.5" /> Human Review Required
                  </span>
                </div>
                <div className="space-y-3">
                  {recs.map((r) => (
                    <div key={r.id} className="p-4 rounded-xl bg-navy-900/60 border border-slate-700/50">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono text-xs text-cyan-300">{r.id}</span>
                          <SeverityBadge severity={r.priority} />
                          <VerificationBadge status={r.verification_status} />
                        </div>
                        <span className="text-[11px] text-slate-400">Risk: <strong className="text-white uppercase">{r.risk_level}</strong> · Implemented: <strong className="text-amber-300">NO</strong></span>
                      </div>
                      <h3 className="font-semibold text-sm text-white mt-1.5">{r.title}</h3>
                      <p className="text-xs text-slate-300 mt-1">{r.rationale}</p>
                      <ol className="mt-2 space-y-1 text-xs text-slate-400 list-decimal list-inside">
                        {r.action_steps.map((s, i) => <li key={i}>{s}</li>)}
                      </ol>
                      <div className="mt-2 inline-flex items-center gap-1.5 text-[11px] text-emerald-300">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Expected impact: {r.expected_impact}
                      </div>
                      {(r.validation_approach || r.rollback_considerations) && (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 mt-2.5 pt-2.5 border-t border-slate-800/80 text-[11px]">
                          {r.validation_approach && (
                            <div className="rounded-lg bg-navy-950/70 border border-emerald-500/20 px-3 py-2">
                              <span className="font-semibold text-emerald-300 block mb-0.5">Validation Approach</span>
                              <span className="text-slate-300">{r.validation_approach}</span>
                            </div>
                          )}
                          {r.rollback_considerations && (
                            <div className="rounded-lg bg-navy-950/70 border border-amber-500/20 px-3 py-2">
                              <span className="font-semibold text-amber-300 block mb-0.5">Rollback Considerations</span>
                              <span className="text-slate-300">{r.rollback_considerations}</span>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </GlassCard>
            </>
          )}
        </>
      )}
    </div>
  );
}
