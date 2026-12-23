import React, { useEffect, useState } from 'react';
import { ShieldCheck, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';
import type { EvidenceRecord, VerificationResult } from '../types';
import { GlassCard, PageHeader, VerificationBadge, LoadingSkeleton, formatTime } from '../components/ui';

export function EvidencePage({
  selectedAppId,
  selectedIncidentId,
  notify,
}: {
  selectedAppId: string | null;
  selectedIncidentId: string | null;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [filterStatus, setFilterStatus] = useState('');
  const [evidence, setEvidence] = useState<EvidenceRecord[]>([]);
  const [counts, setCounts] = useState<any>({});
  const [verification, setVerification] = useState<VerificationResult | null>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.evidence({
        application_id: selectedAppId || undefined,
        verification_status: filterStatus || undefined,
      });
      setEvidence(res.evidence);
      setCounts(res.counts || {});
      setVerification(res.verification || null);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedAppId, filterStatus]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Evidence & Verification Center"
        subtitle="Audit every piece of supporting proof, spot conflicts or missing signals, and verify recommendation safety before taking human action."
      />

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          ['Total Evidence', counts.total || 0, 'evidence-kpi-total', 'text-[#22333B]'],
          ['Verified', counts.verified || 0, 'evidence-kpi-verified', 'text-[#2F6B58]'],
          ['Partially Verified', counts.partially_verified || 0, 'evidence-kpi-partial', 'text-[#8A693C]'],
          ['Conflicting', counts.conflicting || 0, 'evidence-kpi-conflicting', 'text-[#A12D3F]'],
          ['Insufficient', counts.insufficient_evidence || 0, 'evidence-kpi-insufficient', 'text-[#9A681F]'],
        ].map(([label, val, stateClass, textClass]) => (
          <GlassCard key={String(label)} className={`evidence-kpi p-4 ${stateClass}`}>
            <div className="evidence-kpi-label text-[11px]">{label}</div>
            <div className={`evidence-kpi-value font-display text-2xl font-extrabold mt-1 ${textClass}`}>{val}</div>
          </GlassCard>
        ))}
      </div>

      {/* Verification Confidence Summary */}
      {verification && (
        <GlassCard className="p-5 grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 border-b lg:border-b-0 lg:border-r border-slate-800 pb-4 lg:pb-0 lg:pr-5">
            <div className="text-xs text-slate-400">Latest Root Cause Verification</div>
            <div className="flex items-center gap-3 mt-2">
              <span className="font-display text-4xl font-bold text-cyan-300">{Math.round(verification.confidence_score * 100)}%</span>
              <VerificationBadge status={verification.overall_status} />
            </div>
            <p className="text-[11px] text-slate-400 mt-2">
              Derived mathematically from evidence volume, source diversity, quality score, and agent corroboration — never fabricated.
            </p>
          </div>
          <div className="lg:col-span-5 space-y-2">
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
                  <div className="flex justify-between text-[11px]">
                    <span className="text-slate-300 capitalize">{k.replace(/_/g, ' ')} ({v.weight_percent}%)</span>
                    <span className="font-mono font-bold" style={{ color: pctTextColor }}>{v.score}%</span>
                  </div>
                  <div className="h-2 rounded-full overflow-hidden mt-0.5" style={{ backgroundColor: '#E4D8C4' }}>
                    <div
                      className="h-full rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.abs(v.score))}%`, background: barBg }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          <div className="lg:col-span-3 space-y-2">
            <div className="text-xs font-semibold text-amber-200 flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5" /> Missing Evidence
            </div>
            <ul className="space-y-1 text-[11px] text-slate-300 list-disc list-inside">
              {(verification.missing_evidence || []).length
                ? verification.missing_evidence.slice(0, 4).map((m, i) => <li key={i}>{m}</li>)
                : <li className="text-emerald-300">No gaps flagged.</li>}
            </ul>
          </div>
        </GlassCard>
      )}

      {/* Evidence Ledger */}
      <GlassCard className="p-5">
        <div className="flex items-center justify-between flex-wrap gap-3 mb-4">
          <h2 className="font-display text-base font-semibold text-white flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-300" /> Complete Evidence Ledger
          </h2>
          <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-1.5 text-xs text-white">
            <option value="">All Verification States</option>
            <option value="verified">Verified</option>
            <option value="partially_verified">Partially Verified</option>
            <option value="unverified">Unverified</option>
            <option value="conflicting">Conflicting</option>
            <option value="insufficient_evidence">Insufficient Evidence</option>
          </select>
        </div>

        {loading ? (
          <LoadingSkeleton rows={4} />
        ) : evidence.length === 0 ? (
          <p className="text-xs text-slate-400 py-8 text-center">
            No evidence records stored yet. Connect an application and run an investigation to populate the Evidence Ledger.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-400 border-b border-slate-700/60">
                  <th className="py-2 pr-3">Evidence ID</th>
                  <th className="py-2 pr-3">Incident</th>
                  <th className="py-2 pr-3">Description & Snippet</th>
                  <th className="py-2 pr-3">Source System</th>
                  <th className="py-2 pr-3">Agent</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {evidence.map((e) => (
                  <tr key={e.id} className="border-b border-slate-800/60 align-top">
                    <td className="py-3 pr-3 font-mono text-cyan-300 whitespace-nowrap">{e.id}</td>
                    <td className="py-3 pr-3 font-mono text-slate-300 whitespace-nowrap">{e.incident_id}</td>
                    <td className="py-3 pr-3 max-w-sm">
                      <div className="text-white">{e.description}</div>
                      {(e.file_path || e.scanner_name) && (
                        <div className="text-[10px] font-mono text-violet-300 mt-0.5">
                          {e.file_path ? `${e.file_path}${e.line_number ? `:${e.line_number}` : ''}` : ''}{e.file_path && e.scanner_name ? ' · ' : ''}{e.scanner_name || ''}
                        </div>
                      )}
                      {e.raw_snippet && <code className="block text-[10px] text-cyan-200/80 bg-navy-950/80 rounded px-2 py-1 mt-1 truncate">{e.raw_snippet}</code>}
                      <div className="text-[10px] text-slate-500 mt-1">{formatTime(e.observed_at)} · Type: {e.evidence_type}</div>
                    </td>
                    <td className="py-3 pr-3 text-slate-300">{e.source_system}</td>
                    <td className="py-3 pr-3 text-slate-300 whitespace-nowrap">{e.related_agent}</td>
                    <td className="py-3"><VerificationBadge status={e.verification_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>

      {verification?.recommendation_checks?.length > 0 && (
        <GlassCard className="p-5">
          <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2 mb-3">
            <CheckCircle2 className="w-4 h-4 text-emerald-300" /> Recommendation Verification Checks
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {verification.recommendation_checks.map((c: any) => (
              <div key={c.recommendation_id} className="p-3.5 rounded-xl bg-navy-900/60 border border-slate-700/50 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-white">{c.title}</span>
                  <VerificationBadge status={c.status} />
                </div>
                <p className="text-slate-400 mt-1">{c.notes}</p>
                <div className="mt-2 flex gap-3 text-[10px] text-slate-300">
                  <span>Evidence-backed: <strong className="text-emerald-300">{c.evidence_backed ? 'Yes' : 'No'}</strong></span>
                  <span>Read-only safe: <strong className="text-emerald-300">{c.safe_to_investigate ? 'Yes' : 'No'}</strong></span>
                  <span>Implemented: <strong className="text-amber-300">NO</strong></span>
                </div>
              </div>
            ))}
          </div>
        </GlassCard>
      )}
    </div>
  );
}
