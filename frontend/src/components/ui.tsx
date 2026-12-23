import React from 'react';
import { HelpCircle, ShieldCheck, FlaskConical, CheckCircle2, AlertTriangle, XCircle, Clock } from 'lucide-react';

export function GlassCard({
  children,
  className = '',
  hover = false,
}: {
  children: React.ReactNode;
  className?: string;
  hover?: boolean;
}) {
  return (
    <div className={`glass-panel rounded-2xl ${hover ? 'glass-panel-hover' : ''} ${className}`}>
      {children}
    </div>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const s = (severity || 'low').toLowerCase();
  const styles: Record<string, string> = {
    critical: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    high: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
    medium: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    low: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
    informational: 'bg-slate-500/15 text-slate-300 border-slate-500/40',
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wide border ${styles[s] || styles.low}`}>
      {s}
    </span>
  );
}

export function VerificationBadge({ status }: { status: string }) {
  const s = (status || 'unverified').toLowerCase();
  const map: Record<string, { label: string; cls: string; icon: React.ReactNode }> = {
    verified: { label: 'Verified', cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40', icon: <CheckCircle2 className="w-3 h-3" /> },
    partially_verified: { label: 'Partially Verified', cls: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40', icon: <Clock className="w-3 h-3" /> },
    unverified: { label: 'Unverified', cls: 'bg-slate-500/15 text-slate-300 border-slate-500/40', icon: <HelpCircle className="w-3 h-3" /> },
    conflicting: { label: 'Conflicting', cls: 'bg-rose-500/15 text-rose-300 border-rose-500/40', icon: <XCircle className="w-3 h-3" /> },
    insufficient_evidence: { label: 'Insufficient Evidence', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/40', icon: <AlertTriangle className="w-3 h-3" /> },
    pending: { label: 'Pending Check', cls: 'bg-slate-500/15 text-slate-300 border-slate-500/40', icon: <Clock className="w-3 h-3" /> },
  };
  const cfg = map[s] || map.unverified;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${cfg.cls}`}>
      {cfg.icon}
      {cfg.label}
    </span>
  );
}

export function DataOriginBadge({ isDemo, unavailable = false }: { isDemo?: boolean; unavailable?: boolean }) {
  if (unavailable) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold uppercase tracking-wider bg-amber-500/15 text-amber-300 border border-amber-500/35">
        <ShieldCheck className="w-3 h-3" />
        Source Scan
      </span>
    );
  }
  if (isDemo) {
    return null;
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold uppercase tracking-wider bg-emerald-500/15 text-emerald-300 border border-emerald-400/35">
      <ShieldCheck className="w-3 h-3" />
      Verified Source
    </span>
  );
}

export function ReadOnlyBadge() {
  return (
    <span
      title="NEXORA AI can only inspect, analyze, verify, and advise. It never modifies code, configs, databases, or live services."
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-cyan-500/10 text-cyan-300 border border-cyan-400/30"
    >
      <ShieldCheck className="w-3.5 h-3.5" />
      Read-Only Enforced
    </span>
  );
}

export function InfoTip({ text }: { text: string }) {
  return (
    <span className="inline-flex items-center group relative ml-1 align-middle">
      <HelpCircle className="w-3.5 h-3.5 text-slate-400 hover:text-cyan-300 cursor-help" />
      <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-56 rounded-lg bg-slate-950/95 border border-cyan-400/30 px-2.5 py-2 text-[11px] leading-snug text-slate-200 shadow-xl z-50">
        {text}
      </span>
    </span>
  );
}

export function PageHeader({
  title,
  subtitle,
  right,
  badge,
}: {
  title: string;
  subtitle: string;
  right?: React.ReactNode;
  badge?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 mb-6">
      <div>
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="font-display text-2xl md:text-[26px] font-bold tracking-tight text-[#F0F2E9]">
            {title}
          </h1>
          {badge}
        </div>
        <p className="text-sm text-slate-400 mt-1 max-w-3xl">{subtitle}</p>
      </div>
      {right && <div className="flex items-center gap-2.5 flex-wrap">{right}</div>}
    </div>
  );
}

export function HealthRing({ score, size = 128 }: { score: number | null; size?: number }) {
  const val = score === null || score === undefined ? 0 : Math.max(0, Math.min(100, score));
  const stroke = Math.max(6, Math.round(size * 0.078));
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ - (val / 100) * circ;
  // Explicit green for Healthy, explicit red for Attention / Degraded
  const isHealthy = val >= 85;
  const color = score === null ? '#26734D' : isHealthy ? '#22c55e' : '#ef4444';
  const label = score === null ? 'N/A' : isHealthy ? 'Healthy' : val >= 68 ? 'Attention' : 'Degraded';
  const labelCls = score === null ? 'text-[#F0F2E9]/70' : isHealthy ? 'text-green-400 font-semibold' : 'text-red-400 font-semibold';
  const numCls = size >= 115 ? 'text-2xl' : size >= 92 ? 'text-xl' : 'text-base';
  const lblSizeCls = size >= 115 ? 'text-[11px]' : size >= 92 ? 'text-[10px]' : 'text-[9px]';

  return (
    <div className="relative flex items-center justify-center shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90 overflow-visible">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="rgba(148,163,184,0.2)" strokeWidth={stroke} fill="none" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          fill="none"
          style={{ transition: 'stroke-dashoffset 0.7s ease', filter: `drop-shadow(0 0 8px ${color}88)` }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center px-2 text-center pointer-events-none">
        <span className={`font-display font-bold text-[#F0F2E9] leading-none ${numCls}`}>
          {score === null ? '—' : Math.round(val)}
        </span>
        <span className={`mt-1 leading-tight whitespace-nowrap ${lblSizeCls} ${labelCls}`}>{label}</span>
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="glass-panel rounded-2xl p-10 text-center flex flex-col items-center justify-center">
      <div className="w-12 h-12 rounded-xl bg-cyan-500/10 border border-cyan-400/25 flex items-center justify-center text-cyan-300 mb-3">
        {icon}
      </div>
      <h3 className="font-display text-base font-semibold text-white">{title}</h3>
      <p className="text-sm text-slate-400 max-w-md mt-1 mb-4">{description}</p>
      {action}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-16 rounded-2xl bg-slate-800/45 border border-slate-700/30" />
      ))}
    </div>
  );
}

export function formatTime(iso?: string | null) {
  if (!iso) return 'Never';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export function formatShortTime(iso?: string | null, showSeconds = false) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    ...(showSeconds ? { second: '2-digit' } : {}),
  });
}

export function shouldShowSeconds(timestamps: Array<string | null | undefined>): boolean {
  const mins = new Set<string>();
  for (const ts of timestamps) {
    if (!ts) continue;
    const label = formatShortTime(ts, false);
    if (mins.has(label)) return true;
    mins.add(label);
  }
  return false;
}
