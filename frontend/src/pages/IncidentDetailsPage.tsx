import React, { useEffect, useState } from 'react';
import {
  ArrowLeft, Bot, FileDown, ShieldCheck, CheckCircle2, AlertTriangle,
  Clock, History, Loader2, GitBranch, Lightbulb, FileCheck2, MessageSquare,
} from 'lucide-react';
import { api } from '../services/api';
import type { IncidentBundle, PageRoute } from '../types';
import {
  GlassCard, SeverityBadge, VerificationBadge, DataOriginBadge,
  LoadingSkeleton, formatTime, ReadOnlyBadge,
} from '../components/ui';
import { CausalFlowGraph } from '../components/CausalFlowGraph';

export function IncidentDetailsPage({
  incidentId,
  onBack,
  onNavigate,
  onAskAbout,
  notify,
}: {
  incidentId: string;
  onBack: () => void;
  onNavigate: (r: PageRoute) => void;
  onAskAbout: (incId: string) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [bundle, setBundle] = useState<IncidentBundle | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [pdfBusy, setPdfBusy] = useState(false);
  const [approvalBusy, setApprovalBusy] = useState(false);
  const [approvalNote, setApprovalNote] = useState('');
  const [reviewerName, setReviewerName] = useState('Lead Engineer');

  const load = async () => {
    setLoading(true);
    try {
      const data = await api.getIncident(incidentId);
      setBundle(data);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [incidentId]);

  const handleInvestigate = async () => {
    setBusy(true);
    try {
      const res = await api.investigateIncident(incidentId);
      notify('success', `Investigation complete (${res.selected_agents.length} agents, ${Math.round(res.confidence_score * 100)}% confidence).`);
      await load();
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async () => {
    setBusy(true);
    try {
      await api.verifyIncident(incidentId);
      notify('success', 'Verification audit refreshed.');
      await load();
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleStatusChange = async (newStatus: string) => {
    try {
      await api.updateIncidentStatus(incidentId, newStatus);
      notify('info', `Incident status changed to ${newStatus.toUpperCase()}.`);
      await load();
    } catch (e: any) {
      notify('error', e.message);
    }
  };

  const handlePdf = async () => {
    setPdfBusy(true);
    try {
      const res = await api.generateReport(incidentId);
      notify('success', 'PDF report ready — downloading...');
      window.open(res.report.download_url, '_blank');
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setPdfBusy(false);
    }
  };

  const handleApproval = async (decision: 'approved' | 'rejected' | 'sent_back') => {
    setApprovalBusy(true);
    try {
      await api.decideApproval(incidentId, {
        decision,
        reviewer: reviewerName.trim() || 'Human Reviewer',
        note: approvalNote.trim(),
      });
      const msg =
        decision === 'approved'
          ? 'Approval package APPROVED for manual engineer execution.'
          : decision === 'sent_back'
          ? 'Package SENT BACK for additional evidence.'
          : 'Package REJECTED and incident closed.';
      notify('success', msg);
      setApprovalNote('');
      await load();
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setApprovalBusy(false);
    }
  };

  if (loading || !bundle) {
    return <LoadingSkeleton rows={6} />;
  }

  const { application: app, incident: inc, agent_tasks, agent_findings, hypotheses, evidence, recommendations, verification, similar_incidents } = bundle;
  const primaryHyp = hypotheses[0];

  return (
    <div className="space-y-6 pb-12">
      {/* Top Action Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <button onClick={onBack} className="mt-1 p-2 rounded-xl border border-slate-700 bg-navy-900 text-slate-300 hover:text-white">
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-mono text-xs font-semibold text-cyan-300">{inc.id}</span>
              <SeverityBadge severity={inc.severity} />
              <DataOriginBadge isDemo={inc.is_demo} />
              <ReadOnlyBadge />
            </div>
            <h1 className="font-display text-2xl font-bold text-white mt-1">{inc.title}</h1>
            <p className="text-xs text-slate-400 mt-1">
              {app.name} ({app.id}) · {inc.category} · Component: <span className="text-cyan-200">{inc.affected_component}</span> · Detected {formatTime(inc.detected_at)}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <select value={inc.status} onChange={(e) => handleStatusChange(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white">
            {['open', 'investigating', 'mitigated', 'resolved', 'closed'].map((s) => <option key={s} value={s}>{s.toUpperCase()}</option>)}
          </select>
          <button disabled={busy} onClick={handleInvestigate} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-600 text-xs font-semibold text-white shadow-glowCyan disabled:opacity-50">
            {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Bot className="w-3.5 h-3.5" />}
            {agent_tasks.length ? 'Re-Run Investigation' : 'Start AI Investigation'}
          </button>
          <button onClick={() => onAskAbout(inc.id)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-cyan-400/35 bg-cyan-500/10 text-xs font-semibold text-cyan-200">
            <MessageSquare className="w-3.5 h-3.5" /> Ask NEXORA
          </button>
          <button disabled={pdfBusy} onClick={handlePdf} className="report-primary-action inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-extrabold">
            <FileDown className="w-3.5 h-3.5" /> {pdfBusy ? 'Generating...' : 'PDF Report'}
          </button>
        </div>
      </div>

      {/* Plain-English Overview & Confidence Summary */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <GlassCard className="xl:col-span-2 p-5 space-y-3">
          <h2 className="font-display text-sm font-semibold text-white">Plain-English Diagnosis Summary</h2>
          <p className="text-sm text-slate-200 leading-relaxed">{inc.plain_explanation || inc.description}</p>
          <p className="text-xs text-slate-400">{inc.description}</p>
          <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
            <span className="px-2.5 py-1 rounded-lg bg-navy-950 border border-slate-700 text-slate-300">Finding type: <strong className="text-white">{inc.finding_type.replace(/_/g, ' ')}</strong></span>
            <span className="px-2.5 py-1 rounded-lg bg-navy-950 border border-slate-700 text-slate-300">Source: <strong className="text-white">{inc.detection_source}</strong></span>
            <span className="px-2.5 py-1 rounded-lg bg-navy-950 border border-slate-700 text-slate-300">App stack: <strong className="text-white">{app.primary_language} / {app.framework}</strong></span>
            {inc.triage_verdict && inc.triage_verdict !== 'pending_review' && (
              <span
                className={`px-2.5 py-1 rounded-lg border font-semibold uppercase tracking-wide ${
                  inc.triage_verdict === 'real_incident'
                    ? 'bg-red-500/15 border-red-500/45 text-red-300'
                    : inc.triage_verdict === 'possible_false_alarm'
                    ? 'bg-amber-500/15 border-amber-500/45 text-amber-200'
                    : inc.triage_verdict === 'insufficient_evidence'
                    ? 'bg-slate-600/20 border-slate-500/40 text-slate-300'
                    : 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                }`}
              >
                Triage: {inc.triage_verdict.replace(/_/g, ' ')}
              </span>
            )}
          </div>
          {inc.triage_reason && (
            <p className="text-[11.5px] text-slate-300 bg-navy-950/70 border border-slate-800 rounded-xl px-3 py-2">
              <strong className="text-cyan-300">Triage Rationale:</strong> {inc.triage_reason}
            </p>
          )}
        </GlassCard>

        <GlassCard className="p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-400">Evidence-Based Confidence</span>
              {verification && <VerificationBadge status={verification.overall_status} />}
            </div>
            <div className="confidence-big-score font-display text-4xl font-extrabold text-[#4F4035] mt-2">
              {verification ? `${Math.round(verification.confidence_score * 100)}%` : '—'}
            </div>
            <p className="text-xs text-slate-400 mt-1">
              {verification
                ? `Computed transparently from ${evidence.length} evidence record(s) & source diversity.`
                : 'Start AI Investigation to calculate evidence-backed confidence.'}
            </p>
          </div>
          {verification && (
            <button onClick={handleVerify} className="mt-4 w-full py-2 rounded-xl border border-emerald-400/35 bg-emerald-500/10 text-emerald-200 text-xs font-semibold hover:bg-emerald-500/20">
              Re-Verify Evidence & Claims
            </button>
          )}
        </GlassCard>
      </div>

      {/* Causal Graph + Primary Root Cause */}
      <GlassCard className="p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div>
            <h2 className="font-display text-base font-semibold text-white flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-cyan-300" /> Root Cause Analysis & Interactive Causal Graph
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">Clearly separates confirmed observations from possible causal explanations.</p>
          </div>
          <button onClick={() => onNavigate('agents')} className="text-xs text-cyan-300 hover:underline">Open Multi-Agent Graph →</button>
        </div>

        {primaryHyp ? (
          <>
            <CausalFlowGraph chain={primaryHyp.causal_chain} height={270} />
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {hypotheses.map((h) => (
                <div key={h.id} className={`p-4 rounded-xl border ${h.is_primary ? 'bg-cyan-500/8 border-cyan-400/40' : 'bg-navy-900/50 border-slate-700/60'}`}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
                      {h.is_primary ? 'Primary Hypothesis' : `Alternative #${h.rank}`}
                    </span>
                    <span className="font-mono text-xs text-white font-semibold">{Math.round(h.confidence_score * 100)}%</span>
                  </div>
                  <div className="font-semibold text-sm text-white mt-1">{h.title}</div>
                  <p className="text-xs text-slate-300 mt-1">{h.explanation}</p>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="text-xs text-slate-400 py-6 text-center">No root-cause hypothesis generated yet. Click <strong>Start AI Investigation</strong> above.</p>
        )}
      </GlassCard>

      {/* Specialist Agents & Findings */}
      <GlassCard className="p-5">
        <h2 className="font-display text-base font-semibold text-white flex items-center gap-2 mb-3">
          <Bot className="w-4 h-4 text-violet-300" /> Specialist Agents Involved ({agent_tasks.length})
        </h2>
        {agent_tasks.length === 0 ? (
          <p className="text-xs text-slate-400 py-4">Supervisor Agent has not dispatched specialists yet.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {agent_tasks.map((t) => {
              const f = agent_findings.find((x) => x.agent_id === t.agent_id);
              return (
                <div key={t.id} className="p-4 rounded-xl bg-navy-900/60 border border-slate-700/50">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-sm text-white">{t.agent_name}</div>
                      <div className="text-[11px] text-slate-400">{t.agent_role}</div>
                    </div>
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${t.status === 'completed' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-amber-500/15 text-amber-300'}`}>
                      {t.status.replace(/_/g, ' ')}
                    </span>
                  </div>
                  <p className="text-[11px] text-cyan-200/80 mt-2">Why routed: {t.selection_reason}</p>
                  {f && (
                    <div className="mt-2 pt-2 border-t border-slate-800 text-xs text-slate-300">
                      <div className="font-medium text-white">{f.title}</div>
                      <p className="text-slate-400 mt-0.5">{f.finding_text}</p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </GlassCard>

      {/* Recommendations (Advisory Only!) */}
      <GlassCard className="p-5">
        <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
          <h2 className="font-display text-base font-semibold text-white flex items-center gap-2">
            <Lightbulb className="w-4 h-4 text-amber-300" /> Recommended Next Investigations (Advisory Only)
          </h2>
          <span className="text-[11px] text-amber-200/90 bg-amber-500/10 border border-amber-400/30 px-2.5 py-1 rounded-full">
            None Implemented Automatically — Human Review Required
          </span>
        </div>
        {recommendations.length === 0 ? (
          <p className="text-xs text-slate-400 py-4">Recommendations appear after investigation completes.</p>
        ) : (
          <div className="space-y-3">
            {recommendations.map((r) => (
              <div key={r.id} className="p-4 rounded-xl bg-navy-900/60 border border-slate-700/50">
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-cyan-300">{r.id}</span>
                      <SeverityBadge severity={r.priority} />
                      <VerificationBadge status={r.verification_status} />
                    </div>
                    <h3 className="font-semibold text-sm text-white mt-1">{r.title}</h3>
                  </div>
                  <span className="text-[10px] font-mono uppercase text-slate-400 border border-slate-700 px-2 py-0.5 rounded-md">
                    Risk: {r.risk_level} · Implemented: NO
                  </span>
                </div>
                <p className="text-xs text-slate-300 mt-1.5">{r.rationale}</p>
                <ul className="mt-2 space-y-1 text-xs text-slate-400 list-disc list-inside">
                  {r.action_steps.map((s, idx) => <li key={idx}>{s}</li>)}
                </ul>
                <div className="text-[11px] text-emerald-300/90 mt-2">Expected impact: {r.expected_impact}</div>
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
        )}
      </GlassCard>

      {/* Human Approval Package */}
      <GlassCard className="p-5 border-cyan-400/25">
        <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
          <div>
            <h2 className="font-display text-base font-semibold text-white flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-300" /> Human Approval Package
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Evidence-backed handoff for an engineer to approve, send back for more evidence, or reject. NEXORA never executes changes automatically.
            </p>
          </div>
          <span
            className={`px-3 py-1 rounded-full text-[11px] font-semibold uppercase border ${
              inc.approval_status === 'approved'
                ? 'bg-emerald-500/15 border-emerald-400/45 text-emerald-300'
                : inc.approval_status === 'rejected'
                ? 'bg-red-500/15 border-red-400/45 text-red-300'
                : inc.approval_status === 'sent_back'
                ? 'bg-amber-500/15 border-amber-400/45 text-amber-200'
                : 'bg-slate-700/30 border-slate-600/50 text-slate-200'
            }`}
          >
            {(inc.approval_status || 'pending_review').replace(/_/g, ' ')}
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs mb-4">
          <div className="rounded-xl bg-navy-950/70 border border-slate-800 px-3 py-2">
            <div className="text-[10px] text-slate-400 uppercase">Triage Verdict</div>
            <div className="font-semibold text-white mt-0.5">{(inc.triage_verdict || 'pending_review').replace(/_/g, ' ')}</div>
          </div>
          <div className="rounded-xl bg-navy-950/70 border border-slate-800 px-3 py-2">
            <div className="text-[10px] text-slate-400 uppercase">Confidence</div>
            <div className="font-semibold text-white mt-0.5">{verification ? `${Math.round(verification.confidence_score * 100)}%` : '—'}</div>
          </div>
          <div className="rounded-xl bg-navy-950/70 border border-slate-800 px-3 py-2">
            <div className="text-[10px] text-slate-400 uppercase">Evidence Records</div>
            <div className="font-semibold text-white mt-0.5">{evidence.length}</div>
          </div>
          <div className="rounded-xl bg-navy-950/70 border border-slate-800 px-3 py-2">
            <div className="text-[10px] text-slate-400 uppercase">Recommendations</div>
            <div className="font-semibold text-white mt-0.5">{recommendations.length} (advisory)</div>
          </div>
        </div>

        {inc.approval_reviewer && (
          <div className="mb-3 rounded-xl bg-navy-950/80 border border-slate-800 px-3.5 py-2.5 text-xs text-slate-300">
            <strong className="text-white">Last Decision:</strong> {(inc.approval_status || '').replace(/_/g, ' ').toUpperCase()} by <strong className="text-cyan-300">{inc.approval_reviewer}</strong>
            {inc.approval_decided_at ? ` · ${formatTime(inc.approval_decided_at)}` : ''}
            {inc.approval_note && <div className="text-slate-400 mt-1">“{inc.approval_note}”</div>}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
          <input
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
            placeholder="Reviewer name"
            className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
          />
          <input
            value={approvalNote}
            onChange={(e) => setApprovalNote(e.target.value)}
            placeholder="Review note / justification (optional)"
            className="md:col-span-2 rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2.5 mt-3">
          <button
            disabled={approvalBusy}
            onClick={() => handleApproval('approved')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500/20 border border-emerald-400/50 text-emerald-200 text-xs font-semibold hover:bg-emerald-500/30 disabled:opacity-50"
          >
            <CheckCircle2 className="w-3.5 h-3.5" /> Approve Package
          </button>
          <button
            disabled={approvalBusy}
            onClick={() => handleApproval('sent_back')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-500/15 border border-amber-400/45 text-amber-200 text-xs font-semibold hover:bg-amber-500/25 disabled:opacity-50"
          >
            <AlertTriangle className="w-3.5 h-3.5" /> Send Back for Evidence
          </button>
          <button
            disabled={approvalBusy}
            onClick={() => handleApproval('rejected')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-500/15 border border-red-400/45 text-red-200 text-xs font-semibold hover:bg-red-500/25 disabled:opacity-50"
          >
            Reject
          </button>
        </div>
      </GlassCard>

      {/* Evidence Ledger + Confidence Breakdown */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <GlassCard className="xl:col-span-2 p-5">
          <h2 className="font-display text-base font-semibold text-white flex items-center gap-2 mb-3">
            <FileCheck2 className="w-4 h-4 text-emerald-300" /> Supporting Evidence Ledger ({evidence.length})
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-400 border-b border-slate-700/60">
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Description & Source</th>
                  <th className="py-2 pr-3">Agent</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {evidence.map((e) => (
                  <tr key={e.id} className="border-b border-slate-800/60 align-top">
                    <td className="py-2.5 pr-3 font-mono text-cyan-300 whitespace-nowrap">{e.id}</td>
                    <td className="py-2.5 pr-3">
                      <div className="text-slate-200">{e.description}</div>
                      <div className="text-[10px] text-slate-500 mt-0.5">{e.source_system} {e.raw_snippet ? `· ${e.raw_snippet}` : ''}</div>
                    </td>
                    <td className="py-2.5 pr-3 text-slate-300 whitespace-nowrap">{e.related_agent}</td>
                    <td className="py-2.5"><VerificationBadge status={e.verification_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-4">
          <h2 className="font-display text-sm font-semibold text-white">Confidence Score Breakdown</h2>
          {verification ? (
            <>
              <div className="space-y-2.5">
                {Object.entries(verification.confidence_breakdown).map(([k, v]) => {
                  const isPenalty = k === 'conflict_penalty';
                  const pctTextColor = isPenalty
                    ? (v.score === 0 ? '#15803D' : '#B91C1C')
                    : (v.score >= 75 ? '#15803D' : v.score >= 40 ? '#B45309' : '#B91C1C');
                  const barBg = v.score < 0
                    ? '#EF4444'
                    : v.score >= 75
                      ? 'linear-gradient(90deg, #EF4444 0%, #EAB308 48%, #22C55E 100%)'
                      : v.score >= 40
                        ? 'linear-gradient(90deg, #EF4444 0%, #EAB308 100%)'
                        : '#EF4444';
                  return (
                    <div key={k}>
                      <div className="flex justify-between text-[11px] mb-1">
                        <span className="text-slate-300 capitalize">{k.replace(/_/g, ' ')} {v.weight_percent ? `(${v.weight_percent}%)` : ''}</span>
                        <span className="font-mono font-bold" style={{ color: pctTextColor }}>{v.score}%</span>
                      </div>
                      <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: '#E4D8C4' }}>
                        <div
                          className="h-full rounded-full transition-all duration-500"
                          style={{ width: `${Math.min(100, Math.abs(v.score))}%`, background: barBg }}
                        />
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">{v.detail}</div>
                    </div>
                  );
                })}
              </div>
              {verification.missing_evidence?.length > 0 && (
                <div className="p-3 rounded-xl bg-amber-500/8 border border-amber-400/30">
                  <div className="text-[11px] font-semibold text-amber-200 flex items-center gap-1.5 mb-1">
                    <AlertTriangle className="w-3.5 h-3.5" /> Missing Evidence & Uncertainty
                  </div>
                  <ul className="space-y-1 text-[11px] text-slate-300 list-disc list-inside">
                    {verification.missing_evidence.map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
              )}
            </>
          ) : (
            <p className="text-xs text-slate-400">Run investigation to view confidence breakdown.</p>
          )}
        </GlassCard>
      </div>

      {/* Similar Historical Incidents + Timeline */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <GlassCard className="p-5">
          <h2 className="font-display text-sm font-semibold text-white flex items-center gap-2 mb-3">
            <History className="w-4 h-4 text-violet-300" /> Similar Historical Incidents
          </h2>
          {similar_incidents.length === 0 ? (
            <p className="text-xs text-slate-400">No closely matching historical incidents found in memory.</p>
          ) : (
            <div className="space-y-2.5">
              {similar_incidents.map((s) => (
                <div key={s.id} className="p-3 rounded-xl bg-navy-900/55 border border-slate-800">
                  <div className="flex justify-between text-xs">
                    <span className="font-mono text-cyan-300">{s.incident_id}</span>
                    <span className="text-violet-300 font-semibold">{s.similarity_percent}% match</span>
                  </div>
                  <div className="text-sm font-medium text-white mt-0.5">{s.title}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">Prior cause: {s.root_cause_summary}</div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>

        <GlassCard className="p-5">
          <h2 className="font-display text-sm font-semibold text-white flex items-center gap-2 mb-3">
            <Clock className="w-4 h-4 text-cyan-300" /> Investigation Timeline
          </h2>
          <div className="space-y-3 border-l border-cyan-400/30 pl-4 ml-1">
            {inc.timeline.map((t, i) => (
              <div key={i} className="relative">
                <span className="w-2.5 h-2.5 rounded-full bg-cyan-400 absolute -left-[21px] top-1 shadow-glowCyan" />
                <div className="text-xs font-semibold text-white">{t.title}</div>
                <div className="text-[11px] text-slate-400">{t.detail}</div>
                <div className="text-[10px] text-slate-500 mt-0.5">{t.actor} · {formatTime(t.timestamp)}</div>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </div>
  );
}
