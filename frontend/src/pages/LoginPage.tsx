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
    <div id="login-page" className="min-h-screen nexora-grid flex items-center justify-center p-6 bg-[#F6EBCE] text-[#4F4035]">
      <div className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-2 gap-8 items-center">
        {/* Left Brand Showcase */}
        <div className="space-y-6">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#E5BF89]/65 border border-[#6F5849]/40 text-[#4F4035] text-xs font-bold shadow-sm">
            <ShieldCheck className="w-3.5 h-3.5 text-[#6F5849]" /> Strict Read-Only AI Operations Platform
          </div>
          <div>
            <h1 className="font-display text-4xl md:text-5xl font-extrabold tracking-tight text-[#4F4035] leading-tight">
              NEXORA <span className="text-[#9A5A2F]">AI</span>
            </h1>
            <p className="text-base text-[#6F5849] font-medium mt-3 max-w-md leading-relaxed">
              Unified Multi-Agent Incident Intelligence & Application Flaw Detection — built for evidence-grounded clarity.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-3 pt-2">
            {[
              { icon: Network, title: '14 Specialists', sub: 'Parallel AI routing' },
              { icon: Eye, title: 'Evidence Ledger', sub: 'Zero guesswork' },
              { icon: Lock, title: 'Read-Only Lock', sub: 'Human-reviewed' },
            ].map((f) => (
              <div key={f.title} className="glass-panel rounded-xl p-3.5 border border-[#A78B71]/70 bg-[#FFF8E7] shadow-sm">
                <f.icon className="w-4 h-4 text-[#6F5849] mb-1.5" />
                <div className="text-xs font-bold text-[#4F4035]">{f.title}</div>
                <div className="text-[11px] font-medium text-[#6F5849] mt-0.5">{f.sub}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Login Form */}
        <div className="glass-panel rounded-3xl p-8 border border-[#A78B71] bg-[#FFF8E7] shadow-[0_18px_48px_rgba(79,64,53,0.16)]">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="font-display text-xl font-extrabold text-[#4F4035]">
                {mode === 'login' ? 'Operator Sign In' : 'Create Analyst Account'}
              </h2>
              <p className="text-xs font-medium text-[#6F5849] mt-0.5">Access your command center & investigation history.</p>
            </div>
            <Sparkles className="w-5 h-5 text-[#9A5A2F]" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs font-bold text-[#4F4035] mb-1">Full Name</label>
                <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" className="w-full rounded-xl bg-[#F6EBCE] border border-[#A78B71] px-3.5 py-2.5 text-sm font-medium text-[#4F4035] placeholder-[#8A735D] focus:border-[#6F5849] focus:outline-none" />
              </div>
            )}
            <div>
              <label className="block text-xs font-bold text-[#4F4035] mb-1">Email Address</label>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-xl bg-[#F6EBCE] border border-[#A78B71] px-3.5 py-2.5 text-sm font-medium text-[#4F4035] focus:border-[#6F5849] focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#4F4035] mb-1">Password</label>
              <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-xl bg-[#F6EBCE] border border-[#A78B71] px-3.5 py-2.5 text-sm font-medium text-[#4F4035] focus:border-[#6F5849] focus:outline-none" />
            </div>

            {error && <div className="p-3 rounded-xl bg-[#F5D6D8] border border-[#A51F3D]/45 text-xs font-semibold text-[#712132]">{error}</div>}

            <button disabled={busy} type="submit" className="w-full py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1F5E3F] text-sm font-bold text-[#FFFFFF] shadow-[0_6px_18px_rgba(38,115,77,0.28)] flex items-center justify-center gap-2 disabled:opacity-50 transition-colors">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              {mode === 'login' ? 'Enter Command Center' : 'Create Account'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>

          <div className="my-4 flex items-center gap-3">
            <div className="h-px flex-1 bg-[#C7B39B]" />
            <span className="text-[11px] font-bold text-[#6F5849] uppercase tracking-wider">or</span>
            <div className="h-px flex-1 bg-[#C7B39B]" />
          </div>

          <button
            disabled={busy}
            onClick={handleDemo}
            className="w-full py-2.5 rounded-xl bg-[#E5BF89] border border-[#6F5849]/60 text-sm font-bold text-[#4F4035] hover:bg-[#D9AF74] transition-colors shadow-sm"
          >
            Enter Workspace (Quick Access)
          </button>

          <div className="mt-5 text-center text-xs font-semibold text-[#6F5849]">
            {mode === 'login' ? (
              <button onClick={() => setMode('register')} className="hover:text-[#4F4035] underline">
                Need an account? Register here
              </button>
            ) : (
              <button onClick={() => setMode('login')} className="hover:text-[#4F4035] underline">
                Already have an account? Sign in
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
