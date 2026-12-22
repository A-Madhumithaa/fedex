import React, { useState } from 'react';
import { ShieldCheck, Sparkles, ArrowRight, Loader2, Network, Lock, Eye } from 'lucide-react';
import { api, setStoredToken } from '../services/api';
import type { User } from '../types';

export function LoginPage({ onLogin }: { onLogin: (user: User) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('demo@nexora.ai');
  const [password, setPassword] = useState('nexora-demo');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const res = mode === 'login' ? await api.login(email, password) : await api.register(name, email, password);
      setStoredToken(res.access_token);
      onLogin(res.user);
    } catch (err: any) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setBusy(true);
    setError('');
    try {
      const res = await api.demoLogin();
      setStoredToken(res.access_token);
      onLogin(res.user);
    } catch (err: any) {
      setError(err.message || 'Could not start demo session.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen nexora-grid flex items-center justify-center p-6">
      <div className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-2 gap-8 items-center">
        {/* Left Brand Showcase */}
        <div className="space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-400/30 text-cyan-300 text-xs font-semibold">
            <ShieldCheck className="w-3.5 h-3.5" /> Strict Read-Only AI Operations Platform
          </div>
          <div>
            <h1 className="font-display text-4xl md:text-5xl font-bold tracking-tight text-white leading-tight">
              NEXORA <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-300 via-blue-400 to-violet-400">AI</span>
            </h1>
            <p className="text-base text-slate-300 mt-3 max-w-md">
              Unified Multi-Agent Incident Intelligence & Application Flaw Detection — built for evidence-grounded clarity.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-3 pt-2">
            {[
              { icon: Network, title: '14 Specialists', sub: 'Parallel AI routing' },
              { icon: Eye, title: 'Evidence Ledger', sub: 'Zero guesswork' },
              { icon: Lock, title: 'Read-Only Lock', sub: 'Human-reviewed' },
            ].map((f) => (
              <div key={f.title} className="glass-panel rounded-xl p-3">
                <f.icon className="w-4 h-4 text-cyan-300 mb-1.5" />
                <div className="text-xs font-semibold text-white">{f.title}</div>
                <div className="text-[11px] text-slate-400">{f.sub}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Login Form */}
        <div className="glass-panel rounded-3xl p-8 border border-cyan-400/25 shadow-2xl">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="font-display text-xl font-bold text-white">
                {mode === 'login' ? 'Operator Sign In' : 'Create Analyst Account'}
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">Access your command center & investigation history.</p>
            </div>
            <Sparkles className="w-5 h-5 text-violet-300" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs text-slate-300 mb-1">Full Name</label>
                <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" className="w-full rounded-xl bg-navy-950/90 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none" />
              </div>
            )}
            <div>
              <label className="block text-xs text-slate-300 mb-1">Email Address</label>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-xl bg-navy-950/90 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Password</label>
              <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-xl bg-navy-950/90 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none" />
            </div>

            {error && <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">{error}</div>}

            <button disabled={busy} type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-violet-600 text-sm font-semibold text-white hover:opacity-95 shadow-glowCyan flex items-center justify-center gap-2 disabled:opacity-50">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              {mode === 'login' ? 'Enter Command Center' : 'Create Account'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>

          <div className="my-4 flex items-center gap-3">
            <div className="h-px flex-1 bg-slate-700/60" />
            <span className="text-[11px] text-slate-500 uppercase tracking-wider">or</span>
            <div className="h-px flex-1 bg-slate-700/60" />
          </div>

          <button
            disabled={busy}
            onClick={handleDemo}
            className="w-full py-2.5 rounded-xl bg-violet-500/15 border border-violet-400/40 text-sm font-semibold text-violet-200 hover:bg-violet-500/25 transition-colors"
          >
            Enter Workspace (Quick Access)
          </button>

          <div className="mt-5 text-center text-xs text-slate-400">
            {mode === 'login' ? (
              <button onClick={() => setMode('register')} className="hover:text-cyan-300 underline">
                Need an account? Register here
              </button>
            ) : (
              <button onClick={() => setMode('login')} className="hover:text-cyan-300 underline">
                Already have an account? Sign in
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
