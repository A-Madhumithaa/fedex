import React, { useEffect, useState } from 'react';
import { ShieldCheck, Lock, KeyRound, Trash2, Plus, Ban, CheckCircle2, Settings as SettingsIcon } from 'lucide-react';
import { api } from '../services/api';
import type { User } from '../types';
import { GlassCard, PageHeader, LoadingSkeleton, formatTime } from '../components/ui';

export function SecurityPage({
  user,
  settingsMode = false,
  onUserUpdated,
  notify,
}: {
  user: User | null;
  settingsMode?: boolean;
  onUserUpdated?: (u: User) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [secretForm, setSecretForm] = useState({ name: '', provider: 'github', value: '' });
  const [prefs, setPrefs] = useState({
    polling_seconds: user?.preferences?.polling_seconds ?? 10,
    reduced_motion: user?.preferences?.reduced_motion ?? false,
    default_mode: user?.preferences?.default_mode ?? 'demo',
  });

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.securityOverview();
      setData(res);
    } catch (e: any) {
      notify('error', e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const addSecret = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.addSecret(secretForm);
      notify('success', 'Credential encrypted and stored server-side.');
      setSecretForm({ name: '', provider: 'github', value: '' });
      await load();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const removeSecret = async (id: string) => {
    try {
      await api.deleteSecret(id);
      notify('info', 'Credential deleted from vault.');
      await load();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const testReadOnlyBlock = async () => {
    try {
      await api.testReadOnlyBlock('GLOBAL', 'modify_source_code');
    } catch (err: any) {
      notify('success', `Blocked as expected: ${err.message}`);
      await load();
    }
  };

  const savePrefs = async () => {
    try {
      const res = await api.updatePreferences(prefs);
      onUserUpdated?.(res.user);
      notify('success', 'Preferences saved.');
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  if (settingsMode) {
    return (
      <div className="space-y-6">
        <PageHeader title="User Settings" subtitle="Configure workspace refresh intervals, motion accessibility, and review active AI/database backends." />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <GlassCard className="p-5 space-y-4">
            <h2 className="font-display text-base font-semibold text-white flex items-center gap-2"><SettingsIcon className="w-4 h-4 text-cyan-300" /> Workspace Preferences</h2>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Live Refresh Interval (seconds)</label>
              <input type="number" min={5} max={120} value={prefs.polling_seconds} onChange={(e) => setPrefs({ ...prefs, polling_seconds: Number(e.target.value) })} className="w-full rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-sm text-white" />
            </div>
            <label className="flex items-center gap-2 text-sm text-slate-300 cursor-pointer">
              <input type="checkbox" checked={prefs.reduced_motion} onChange={(e) => setPrefs({ ...prefs, reduced_motion: e.target.checked })} className="accent-cyan-400" />
              Reduced motion mode
            </label>
            <button onClick={savePrefs} className="px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-xs font-semibold text-white">Save Preferences</button>
          </GlassCard>

          <GlassCard className="p-5 space-y-3 text-xs runtime-status-card">
            <h2 className="font-display text-base font-bold text-[#22333B]">Active Platform Runtime</h2>
            <div className="runtime-status-row p-3 rounded-xl border flex justify-between gap-4">
              <span className="runtime-status-label font-medium">Operator</span>
              <span className="runtime-status-value text-right font-bold">{user?.name} ({user?.email})</span>
            </div>
            <div className="runtime-status-row p-3 rounded-xl border flex justify-between gap-4">
              <span className="runtime-status-label font-medium">Role</span>
              <span className="runtime-status-value runtime-status-sage text-right font-bold">{user?.role}</span>
            </div>
            <div className="runtime-status-row p-3 rounded-xl border flex justify-between gap-4">
              <span className="runtime-status-label font-medium">LLM Provider</span>
              <span className="runtime-status-value runtime-status-sage text-right font-bold">{data?.llm_provider?.model || 'Loading...'}</span>
            </div>
            <div className="runtime-status-row p-3 rounded-xl border flex justify-between gap-4">
              <span className="runtime-status-label font-medium">Database Backend</span>
              <span className="runtime-status-value runtime-status-sage text-right font-bold">{data?.database_dialect || 'sqlite'}</span>
            </div>
          </GlassCard>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Secure Control Center"
        subtitle="Manage read-only permissions, encrypted API credentials, integration health, and immutable security audit logs."
        right={
          <button onClick={testReadOnlyBlock} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-rose-400/35 bg-rose-500/10 text-rose-200 text-xs font-semibold hover:bg-rose-500/20">
            <Ban className="w-3.5 h-3.5" /> Test Read-Only Guard
          </button>
        }
      />

      {loading || !data ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <>
          {/* Read-only enforcement card */}
          <GlassCard className="p-5 grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div>
              <h2 className="font-display text-base font-semibold text-emerald-300 flex items-center gap-2 mb-2">
                <CheckCircle2 className="w-4 h-4" /> Allowed Read-Only Capabilities
              </h2>
              <ul className="space-y-1.5 text-xs text-slate-300 list-disc list-inside">
                {data.policy.allowed_capabilities.map((c: string) => <li key={c}>{c}</li>)}
              </ul>
            </div>
            <div>
              <h2 className="font-display text-base font-semibold text-rose-300 flex items-center gap-2 mb-2">
                <Lock className="w-4 h-4" /> Globally Blocked Target Actions
              </h2>
              <div className="flex flex-wrap gap-2">
                {data.policy.blocked_capabilities.map((b: string) => (
                  <span key={b} className="px-2.5 py-1 rounded-lg bg-rose-500/10 border border-rose-500/35 font-mono text-[11px] text-rose-200">
                    BLOCKED: {b}
                  </span>
                ))}
              </div>
            </div>
          </GlassCard>

          {/* Integrations Grid */}
          <GlassCard className="integration-health-card p-5">
            <h2 className="integration-health-title font-display text-base font-bold flex items-center gap-2 mb-3">
              <ShieldCheck className="w-4 h-4 text-cyan-300" /> External Integration Health (Honest Status)
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {data.integrations.map((intg: any) => (
                <div key={intg.provider} className="integration-health-item p-3.5 rounded-xl border text-xs">
                  <div className="flex items-center justify-between">
                    <span className="integration-provider font-extrabold uppercase">{intg.provider}</span>
                    <span className={`integration-status px-2 py-0.5 rounded-full text-[10px] font-bold ${intg.connected ? 'integration-connected' : 'integration-unconfigured'}`}>
                      {intg.status.replace(/_/g, ' ')}
                    </span>
                  </div>
                  <p className="integration-message text-[11px] font-medium mt-1.5">{intg.message}</p>
                </div>
              ))}
            </div>
          </GlassCard>

          {/* Encrypted Secret Vault */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <GlassCard className="p-5 space-y-4">
              <h2 className="font-display text-base font-semibold text-white flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-violet-300" /> Server-Side Secret Vault (Masked Only)
              </h2>
              <form onSubmit={addSecret} className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <input required value={secretForm.name} onChange={(e) => setSecretForm({ ...secretForm, name: e.target.value })} placeholder="Label" className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white" />
                <select value={secretForm.provider} onChange={(e) => setSecretForm({ ...secretForm, provider: e.target.value })} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white">
                  <option value="github">GitHub</option>
                  <option value="prometheus">Prometheus</option>
                  <option value="elasticsearch">Elasticsearch</option>
                  <option value="openai">OpenAI</option>
                  <option value="gemini">Gemini</option>
                </select>
                <input required type="password" value={secretForm.value} onChange={(e) => setSecretForm({ ...secretForm, value: e.target.value })} placeholder="Read-only token" className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white" />
                <button type="submit" className="sm:col-span-3 py-2 rounded-xl bg-violet-500/20 border border-violet-400/40 text-xs font-semibold text-violet-200 hover:bg-violet-500/30 inline-flex items-center justify-center gap-1.5">
                  <Plus className="w-3.5 h-3.5" /> Encrypt & Store Credential
                </button>
              </form>
              <div className="space-y-2">
                {data.secrets.length === 0 ? (
                  <p className="text-xs text-slate-500">No credentials stored in vault.</p>
                ) : (
                  data.secrets.map((s: any) => (
                    <div key={s.id} className="p-3 rounded-xl bg-navy-950/70 border border-slate-800 flex items-center justify-between text-xs">
                      <div>
                        <div className="font-semibold text-white">{s.name} <span className="text-slate-500 font-mono">({s.provider})</span></div>
                        <div className="font-mono text-[11px] text-cyan-300">{s.masked_preview} · {s.permission_scope}</div>
                      </div>
                      <button onClick={() => removeSecret(s.id)} className="p-1.5 text-slate-400 hover:text-rose-300"><Trash2 className="w-4 h-4" /></button>
                    </div>
                  ))
                )}
              </div>
            </GlassCard>

            {/* Security Audit Log */}
            <GlassCard className="p-5">
              <h2 className="font-display text-base font-semibold text-white mb-3">Security Audit Trail</h2>
              <div className="space-y-2 max-h-80 overflow-y-auto text-xs">
                {data.audit_logs.map((l: any) => (
                  <div key={l.id} className="p-2.5 rounded-xl bg-navy-950/60 border border-slate-800">
                    <div className="flex justify-between gap-2">
                      <span className="font-mono text-cyan-300">{l.action}</span>
                      <span className={`text-[10px] font-semibold uppercase ${l.outcome === 'blocked' || l.outcome === 'denied' ? 'text-rose-300' : 'text-emerald-300'}`}>{l.outcome}</span>
                    </div>
                    <div className="text-slate-300 text-[11px] mt-0.5">{l.details}</div>
                    <div className="text-[10px] text-slate-500 mt-0.5">{l.actor} · {formatTime(l.created_at)}</div>
                  </div>
                ))}
              </div>
            </GlassCard>
          </div>
        </>
      )}
    </div>
  );
}
