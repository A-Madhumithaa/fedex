import React, { useState } from 'react';
import {
  X, Github, UploadCloud, Globe, Activity, ShieldCheck, CheckCircle2,
  AlertTriangle, ArrowRight, ArrowLeft, Loader2, Sparkles, Layers
} from 'lucide-react';
import { api } from '../services/api';
import { DataOriginBadge } from './ui';

interface ConnectAppWizardProps {
  open: boolean;
  onClose: () => void;
  onConnected: (appId: string, createdIncidentsCount: number) => void;
  notify: (type: 'success' | 'error' | 'info' | 'warning', text: string) => void;
}

const METHODS = [
  { id: 'github', label: 'GitHub Repository', desc: 'Read-only source code & manifest inspection via GitHub API.', icon: Github, badge: 'Source Code' },
  { id: 'upload', label: 'Upload Project ZIP', desc: 'Upload an authorized archive for instant static analysis & profiling.', icon: UploadCloud, badge: 'Offline Safe' },
  { id: 'url', label: 'Running Application URL', desc: 'Safe HTTP GET health & latency probe against an authorized endpoint.', icon: Globe, badge: 'Runtime Probe' },
  { id: 'monitoring', label: 'Monitoring Integration', desc: 'Connect Prometheus or Elasticsearch using read-only credentials.', icon: Activity, badge: 'Telemetry API' },
] as const;

export function ConnectAppWizard({ open, onClose, onConnected, notify }: ConnectAppWizardProps) {
  const [step, setStep] = useState(1);
  const [method, setMethod] = useState<'github' | 'upload' | 'url' | 'monitoring'>('upload');
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [repoRef, setRepoRef] = useState('');
  const [branch, setBranch] = useState('main');
  const [targetUrl, setTargetUrl] = useState('');
  const [token, setToken] = useState('');
  const [monitoringProvider, setMonitoringProvider] = useState('prometheus');
  const [environment, setEnvironment] = useState('staging');
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [analysisTypes, setAnalysisTypes] = useState<string[]>(['source_code', 'runtime']);
  const [busy, setBusy] = useState(false);
  const [verifyResult, setVerifyResult] = useState<any | null>(null);
  const [finalResult, setFinalResult] = useState<any | null>(null);

  if (!open) return null;

  const resetAndClose = () => {
    setStep(1);
    setVerifyResult(null);
    setFinalResult(null);
    setBusy(false);
    setToken('');
    onClose();
  };

  const toggleAnalysis = (val: string) => {
    setAnalysisTypes((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  };

  const runVerify = async () => {
    if (!name.trim()) {
      notify('warning', 'Please enter an application name.');
      return;
    }
    if (method === 'upload' && !zipFile) {
      notify('warning', 'Please choose a .zip project archive to upload.');
      return;
    }
    setBusy(true);
    try {
      const res = await api.verifyConnection({
        connection_type: method,
        target_url: targetUrl,
        repository_ref: repoRef,
        branch,
        token,
        monitoring_provider: monitoringProvider,
      });
      setVerifyResult(res);
      setStep(3);
    } catch (err: any) {
      notify('error', err.message || 'Verification failed.');
    } finally {
      setBusy(false);
    }
  };

  const runConnectAndProfile = async () => {
    setBusy(true);
    try {
      let res;
      if (method === 'upload') {
        if (!zipFile) throw new Error('Select a ZIP file first.');
        const fd = new FormData();
        fd.append('name', name.trim());
        fd.append('description', description.trim());
        fd.append('environment', environment);
        fd.append('file', zipFile);
        res = await api.uploadZip(fd);
      } else {
        res = await api.connectApp({
          name: name.trim(),
          description: description.trim(),
          connection_type: method,
          target_url: targetUrl.trim(),
          repository_ref: repoRef.trim(),
          branch: branch.trim() || 'main',
          token: token.trim(),
          monitoring_provider: monitoringProvider,
          analysis_types: analysisTypes.length ? analysisTypes : ['source_code'],
          environment,
        });
      }
      setFinalResult(res);
      setStep(5);
      notify('success', `Application ${res.application_id} profiled in READ-ONLY mode.`);
    } catch (err: any) {
      notify('error', err.message || 'Connection failed.');
    } finally {
      setBusy(false);
    }
  };

  const steps = ['Method', 'Details', 'Verify', 'Profile', 'Stack', 'Analysis', 'Confirm'];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-obsidian/80 backdrop-blur-md p-4">
      <div className="glass-panel w-full max-w-3xl rounded-3xl border border-cyan-400/25 overflow-hidden shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-700/50 bg-navy-950/70">
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyan-300" />
              <h2 className="font-display text-lg font-bold text-white">Connect Application Wizard</h2>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">Strict read-only onboarding — NEXORA never modifies your target app.</p>
          </div>
          <button onClick={resetAndClose} className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800/60">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Stepper */}
        <div className="px-6 py-3 bg-navy-950/40 border-b border-slate-800/70 flex items-center gap-2 overflow-x-auto">
          {steps.map((label, idx) => {
            const num = idx + 1;
            const active = num === step;
            const done = num < step;
            return (
              <div key={label} className="flex items-center gap-2 shrink-0">
                <div
                  className={`w-6 h-6 rounded-full text-[11px] font-bold flex items-center justify-center border ${
                    done
                      ? 'bg-emerald-500/20 border-emerald-400/50 text-emerald-300'
                      : active
                      ? 'bg-cyan-500/25 border-cyan-400 text-cyan-200'
                      : 'bg-slate-800/60 border-slate-700 text-slate-500'
                  }`}
                >
                  {done ? <CheckCircle2 className="w-3.5 h-3.5" /> : num}
                </div>
                <span className={`text-xs ${active ? 'text-white font-semibold' : done ? 'text-emerald-300/80' : 'text-slate-500'}`}>
                  {label}
                </span>
                {num < steps.length && <div className="w-4 h-px bg-slate-700/70" />}
              </div>
            );
          })}
        </div>

        {/* Content */}
        <div className="p-6 min-h-[300px] max-h-[65vh] overflow-y-auto">
          {step === 1 && (
            <div>
              <h3 className="font-display text-base font-semibold text-white mb-1">1. Choose Connection Method</h3>
              <p className="text-xs text-slate-400 mb-4">Only request the minimum read-only access required for your chosen method.</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                {METHODS.map((m) => {
                  const Icon = m.icon;
                  const selected = method === m.id;
                  return (
                    <button
                      key={m.id}
                      onClick={() => setMethod(m.id)}
                      className={`text-left p-4 rounded-2xl border transition-all ${
                        selected
                          ? 'bg-cyan-500/12 border-cyan-400/60 shadow-glowCyan'
                          : 'bg-navy-900/50 border-slate-700/50 hover:border-cyan-400/30'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <div className={`w-9 h-9 rounded-xl flex items-center justify-center ${selected ? 'bg-cyan-500/20 text-cyan-300' : 'bg-slate-800 text-slate-300'}`}>
                          <Icon className="w-4.5 h-4.5" />
                        </div>
                        <span className="text-[10px] font-semibold uppercase tracking-wide px-2 py-0.5 rounded-full bg-slate-800/80 text-slate-300 border border-slate-700">
                          {m.badge}
                        </span>
                      </div>
                      <div className="font-semibold text-sm text-white">{m.label}</div>
                      <div className="text-xs text-slate-400 mt-1">{m.desc}</div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <h3 className="font-display text-base font-semibold text-white">2. Enter Required Details</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-300 mb-1">Application Name *</label>
                  <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g., Inventory API" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none" />
                </div>
                <div>
                  <label className="block text-xs text-slate-300 mb-1">Environment</label>
                  <select value={environment} onChange={(e) => setEnvironment(e.target.value)} className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none">
                    <option value="staging">Staging</option>
                    <option value="development">Development</option>
                    <option value="production">Production (Read-Only)</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs text-slate-300 mb-1">Short Description</label>
                <input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="What does this application do?" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none" />
              </div>

              {method === 'github' && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="block text-xs text-slate-300 mb-1">GitHub URL or owner/repo *</label>
                    <input value={repoRef} onChange={(e) => setRepoRef(e.target.value)} placeholder="https://github.com/owner/repo" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none" />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Branch</label>
                    <input value={branch} onChange={(e) => setBranch(e.target.value)} placeholder="main" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none" />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="block text-xs text-slate-300 mb-1">Read-Only Token (optional for public repos)</label>
                    <input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="Stored encrypted server-side — never sent back to browser" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none" />
                  </div>
                </div>
              )}

              {method === 'upload' && (
                <div className="rounded-2xl border border-dashed border-cyan-400/40 bg-cyan-500/5 p-6 text-center">
                  <UploadCloud className="w-8 h-8 text-cyan-300 mx-auto mb-2" />
                  <p className="text-sm text-white font-medium">Upload Authorized Project ZIP</p>
                  <p className="text-xs text-slate-400 mt-1 mb-3">Inspected safely in memory without executing code or modifying files.</p>
                  <input
                    type="file"
                    accept=".zip"
                    onChange={(e) => setZipFile(e.target.files?.[0] || null)}
                    className="text-xs text-slate-300 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-cyan-500/20 file:text-cyan-200 hover:file:bg-cyan-500/30"
                  />
                  {zipFile && <p className="text-xs text-emerald-300 mt-2">Selected: {zipFile.name} ({Math.round(zipFile.size / 1024)} KB)</p>}
                </div>
              )}

              {method === 'url' && (
                <div>
                  <label className="block text-xs text-slate-300 mb-1">Authorized Application Health URL *</label>
                  <input value={targetUrl} onChange={(e) => setTargetUrl(e.target.value)} placeholder="https://api.example.com/health" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none" />
                  <p className="text-[11px] text-slate-400 mt-1.5">NEXORA sends only read-only HTTP GET requests to measure reachability and latency.</p>
                </div>
              )}

              {method === 'monitoring' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Provider</label>
                    <select value={monitoringProvider} onChange={(e) => setMonitoringProvider(e.target.value)} className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white">
                      <option value="prometheus">Prometheus</option>
                      <option value="elasticsearch">Elasticsearch</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Endpoint URL *</label>
                    <input value={targetUrl} onChange={(e) => setTargetUrl(e.target.value)} placeholder="http://localhost:9090" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white" />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="block text-xs text-slate-300 mb-1">Read-Only API Key / Token (optional)</label>
                    <input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="Stored encrypted in server-side vault" className="w-full rounded-xl bg-navy-950/80 border border-slate-700 px-3 py-2 text-sm text-white" />
                  </div>
                </div>
              )}
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <h3 className="font-display text-base font-semibold text-white">3. Verify Connection & Permissions</h3>
              <div className={`p-4 rounded-2xl border ${verifyResult?.verified ? 'bg-emerald-500/10 border-emerald-400/35' : 'bg-amber-500/10 border-amber-400/35'}`}>
                <div className="flex items-start gap-3">
                  {verifyResult?.verified ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-300 mt-0.5" />
                  ) : (
                    <AlertTriangle className="w-5 h-5 text-amber-300 mt-0.5" />
                  )}
                  <div>
                    <div className="text-sm font-semibold text-white">
                      {verifyResult?.verified ? 'Connection & Read-Only Scope Verified' : 'Connection Could Not Be Fully Verified'}
                    </div>
                    <p className="text-xs text-slate-300 mt-1">{verifyResult?.message}</p>
                    {verifyResult?.warning && (
                      <p className="text-xs text-amber-300 mt-1.5">Security note: {verifyResult.warning}</p>
                    )}
                  </div>
                </div>
              </div>
              <div className="p-4 rounded-2xl bg-navy-900/60 border border-slate-700/50 flex items-center gap-3">
                <ShieldCheck className="w-5 h-5 text-cyan-300 shrink-0" />
                <div className="text-xs text-slate-300">
                  <span className="font-semibold text-white">READ-ONLY Guarantee:</span> NEXORA never modifies source code, alters configs, restarts services, or executes remediation commands. You can still register the application record even if an external host is temporarily unreachable — it will honestly show status <code className="text-amber-300">unreachable</code>.
                </div>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="py-10 text-center">
              <Loader2 className="w-10 h-10 text-cyan-300 animate-spin mx-auto mb-3" />
              <h3 className="font-display text-lg font-semibold text-white">4. Profiling Application...</h3>
              <p className="text-sm text-slate-400 mt-1 max-w-md mx-auto">
                Inspecting verified manifests (`package.json`, `requirements.txt`, `pom.xml`, `Dockerfile`), dependencies, and read-only static patterns.
              </p>
            </div>
          )}

          {step === 5 && finalResult && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-base font-semibold text-white">5. Detected Technologies ({finalResult.application_id})</h3>
                <DataOriginBadge isDemo={false} unavailable={finalResult.status === 'unreachable'} />
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {[
                  ['Primary Language', finalResult.profile?.primary_language || 'Unknown'],
                  ['Framework', finalResult.profile?.framework || 'Unknown'],
                  ['Frontend', finalResult.profile?.frontend_tech || 'Not detected'],
                  ['Backend', finalResult.profile?.backend_tech || 'Not detected'],
                  ['Package Manager', finalResult.profile?.package_manager || 'Not detected'],
                  ['Databases', (finalResult.profile?.database_integrations || []).join(', ') || 'Not detected'],
                ].map(([k, v]) => (
                  <div key={k} className="p-3 rounded-xl bg-navy-900/70 border border-slate-700/50">
                    <div className="text-[11px] text-slate-400">{k}</div>
                    <div className="text-sm font-semibold text-white mt-0.5 truncate">{v}</div>
                  </div>
                ))}
              </div>
              <div className="p-3.5 rounded-xl bg-cyan-500/8 border border-cyan-400/25 text-xs text-slate-300 flex items-center justify-between">
                <span>Indexed Dependencies: <strong className="text-white">{finalResult.profile?.dependencies?.length || 0}</strong></span>
                <span>Static Findings Created: <strong className="text-amber-300">{finalResult.created_incidents?.length || 0}</strong></span>
              </div>
            </div>
          )}

          {step === 6 && (
            <div className="space-y-4">
              <h3 className="font-display text-base font-semibold text-white">6. Choose Available Analysis Types</h3>
              <p className="text-xs text-slate-400">Select which read-only investigation layers should remain enabled for this application.</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[
                  ['source_code', 'Source Code & Static Bugs', 'Inspect manifests, code smells, and risky patterns.'],
                  ['security', 'Security & Dependencies', 'Flag hardcoded secrets and vulnerable package pins.'],
                  ['runtime', 'Runtime Health & Latency', 'Track HTTP availability, latency, and resource spikes.'],
                  ['predictive', 'Incident Memory & Patterns', 'Compare future anomalies against stored history.'],
                ].map(([id, label, desc]) => {
                  const on = analysisTypes.includes(id);
                  return (
                    <button
                      key={id}
                      onClick={() => toggleAnalysis(id)}
                      className={`text-left p-3.5 rounded-xl border transition-all ${on ? 'bg-cyan-500/12 border-cyan-400/50' : 'bg-navy-900/50 border-slate-700/50'}`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-white">{label}</span>
                        <span className={`w-4 h-4 rounded-full border ${on ? 'bg-cyan-400 border-cyan-300' : 'border-slate-500'}`} />
                      </div>
                      <p className="text-xs text-slate-400 mt-1">{desc}</p>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {step === 7 && finalResult && (
            <div className="py-4 text-center space-y-3">
              <div className="w-14 h-14 rounded-2xl bg-emerald-500/15 border border-emerald-400/40 flex items-center justify-center mx-auto text-emerald-300">
                <Layers className="w-7 h-7" />
              </div>
              <h3 className="font-display text-xl font-bold text-white">Ready to Observe: {name}</h3>
              <p className="text-sm text-slate-300">Assigned Unique ID: <code className="text-cyan-300 font-mono font-semibold">{finalResult.application_id}</code></p>
              <p className="text-xs text-slate-400 max-w-md mx-auto">
                Your application is now registered in read-only mode. {finalResult.created_incidents?.length || 0} incident(s) were automatically logged from verified findings.
              </p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-6 py-4 border-t border-slate-700/50 bg-navy-950/60">
          <button
            onClick={() => {
              if (step === 1 || step === 5 || step === 7) return resetAndClose();
              setStep((s) => Math.max(1, s - 1));
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm text-slate-300 hover:text-white hover:bg-slate-800/60"
          >
            <ArrowLeft className="w-4 h-4" />
            {step === 1 ? 'Cancel' : 'Back'}
          </button>

          {step === 1 && (
            <button onClick={() => setStep(2)} className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-sm font-semibold text-white hover:opacity-95 shadow-glowCyan">
              Continue <ArrowRight className="w-4 h-4" />
            </button>
          )}
          {step === 2 && (
            <button disabled={busy} onClick={runVerify} className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-50">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              Verify Connection <ArrowRight className="w-4 h-4" />
            </button>
          )}
          {step === 3 && (
            <button
              disabled={busy}
              onClick={async () => {
                setStep(4);
                await runConnectAndProfile();
              }}
              className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-600 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-50"
            >
              Profile & Scan (Read-Only) <ArrowRight className="w-4 h-4" />
            </button>
          )}
          {step === 5 && (
            <button onClick={() => setStep(6)} className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-sm font-semibold text-white">
              Configure Analysis <ArrowRight className="w-4 h-4" />
            </button>
          )}
          {step === 6 && (
            <button onClick={() => setStep(7)} className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-sm font-semibold text-white">
              Review & Confirm <ArrowRight className="w-4 h-4" />
            </button>
          )}
          {step === 7 && finalResult && (
            <button
              onClick={() => {
                onConnected(finalResult.application_id, finalResult.created_incidents?.length || 0);
                resetAndClose();
              }}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-emerald-500/20 border border-emerald-400/50 text-sm font-semibold text-emerald-200 hover:bg-emerald-500/30"
            >
              <CheckCircle2 className="w-4 h-4" /> Open in Dashboard
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
