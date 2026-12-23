import React, { useEffect, useRef, useState } from 'react';
import {
  MessageSquare, X, Send, Sparkles, Trash2, Bot, User as UserIcon,
  AlertTriangle, ShieldCheck, Maximize2, ChevronDown, Mic, MicOff, Volume2, VolumeX, Square,
} from 'lucide-react';
import { api } from '../services/api';
import type { Application, Incident, PageRoute } from '../types';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

const MODULE_PROMPTS: Record<string, string[]> = {
  dashboard: ['What is the current health of this app?', 'What are the active incidents?', 'What should I investigate next?'],
  monitoring: ['Why is my application slow?', 'Are there abnormal CPU or memory signals?', 'What caused the latest latency spike?'],
  applications: ['Summarize this application’s active issues', 'Have we seen recurring issues on this app?', 'What should I scan next?'],
  incidents: ['What caused the most severe incident?', 'Which component is affected?', 'Show me the evidence for this diagnosis'],
  'incident-details': ['Explain this incident in simple English', 'Show the evidence & confidence', 'What should I investigate next?'],
  agents: ['Which specialist agents investigated this?', 'What did the agents find?', 'Is any evidence missing?'],
  'root-cause': ['What is the primary root cause?', 'Show supporting evidence for this cause', 'What are the safest next steps?'],
  evidence: ['Show verified evidence for this diagnosis', 'Why is confidence at this level?', 'What evidence is missing?'],
  predictions: ['Have we seen this issue before?', 'Are there recurring failure patterns?', 'Which component is highest risk?'],
  history: ['Summarize recent investigations', 'Which recommendations are pending review?', 'Have we seen this issue before?'],
  security: ['Is read-only mode enforced?', 'What actions are blocked on target apps?', 'Show the current incident evidence'],
  settings: ['Which AI engine is active?', 'Is read-only security enabled?', 'What is the health of my selected app?'],
};

const MODULE_LABELS: Record<string, string> = {
  dashboard: 'Dashboard',
  monitoring: 'Live Monitoring',
  applications: 'App Registry',
  incidents: 'Incident Detection',
  'incident-details': 'Incident Details',
  agents: 'Multi-Agent Center',
  'root-cause': 'Root Cause & Causal',
  evidence: 'Evidence Center',
  predictions: 'Predictive Intelligence',
  history: 'History & Reports',
  security: 'Security Center',
  settings: 'Settings',
};

export function FloatingAskNexora({
  selectedApp,
  selectedIncidentId,
  currentRoute,
  onNavigate,
  notify,
}: {
  selectedApp: Application | null;
  selectedIncidentId: string | null;
  currentRoute: PageRoute;
  onNavigate: (r: PageRoute) => void;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<any[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [incidentId, setIncidentId] = useState<string>(selectedIncidentId || '');
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [providerModel, setProviderModel] = useState<string>('NEXORA Grounded Engine');
  const bottomRef = useRef<HTMLDivElement>(null);

  // Sync active incident when user opens an incident elsewhere in the app
  useEffect(() => {
    if (selectedIncidentId) setIncidentId(selectedIncidentId);
  }, [selectedIncidentId]);

  const loadContext = async () => {
    try {
      const [h, incRes] = await Promise.all([
        api.chatHistory(selectedApp?.id),
        api.listIncidents({ application_id: selectedApp?.id }),
      ]);
      setMessages(h.messages || []);
      if (h.llm_provider?.model) setProviderModel(h.llm_provider.model);
      setIncidents(incRes.incidents || []);
      if (!incidentId && !selectedIncidentId && incRes.incidents?.length) {
        setIncidentId(incRes.incidents[0].id);
      }
    } catch {
      /* silent background sync */
    }
  };

  useEffect(() => {
    if (open) loadContext();
  }, [open, selectedApp?.id]);

  useEffect(() => {
    if (open) bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, busy, open]);

  const send = async (text?: string, fromVoice = false) => {
    const msg = (text ?? input).trim();
    if (!msg || busy) return;
    setInput('');
    setBusy(true);
    setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: 'user', content: msg, citations: [] }]);
    try {
      const res = await api.askNexora(msg, selectedApp?.id, incidentId || undefined);
      setMessages((prev) => [...prev, res]);
      if ((voice.autoSpeak || fromVoice) && res?.content) {
        voice.speak(res.content, String(res.id || 'latest'));
      }
    } catch (e: any) {
      notify('error', e.message || 'Could not reach Ask NEXORA.');
    } finally {
      setBusy(false);
    }
  };

  const voice = useVoiceAssistant({
    onInterim: (text) => setInput(text),
    onFinal: (text) => {
      setInput('');
      send(text, true);
    },
    onError: (msg) => notify('warning', msg),
  });

  useEffect(() => {
    if (!open || currentRoute === 'chat') {
      voice.stopListening();
      voice.stopSpeaking();
    }
  }, [open, currentRoute]);

  // Don't float on top of the full-page Chat view
  if (currentRoute === 'chat') return null;

  const clearHistory = async () => {
    try {
      voice.stopSpeaking();
      await api.clearChat();
      setMessages([]);
      notify('info', 'Chat history cleared.');
    } catch (e: any) {
      notify('error', e.message);
    }
  };

  const suggested = MODULE_PROMPTS[currentRoute] || MODULE_PROMPTS.dashboard;
  const pageLabel = MODULE_LABELS[currentRoute] || 'Workspace';

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col items-end gap-3">
      {/* Floating Chat Drawer */}
      {open && (
        <div
          className="ask-nexora-drawer w-[calc(100vw-2.5rem)] sm:w-[400px] h-[540px] max-h-[calc(100vh-6rem)] rounded-3xl border border-[#C47A45]/45 bg-gradient-to-b from-[#12291E] via-[#0D1E16] to-[#0B1712] shadow-[0_20px_60px_rgba(0,0,0,0.68),0_0_28px_rgba(196,122,69,0.2)] flex flex-col overflow-hidden backdrop-blur-xl"
        >
          {/* Header */}
          <div className="px-4 py-3 border-b border-[#26734D]/50 bg-[#173D2B]/90 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#C47A45] to-[#173D2B] border border-[#E5A36B]/60 flex items-center justify-center shrink-0">
                <Bot className="w-4.5 h-4.5 text-[#F0F2E9]" />
              </div>
              <div className="min-w-0">
                <div className="font-display text-sm font-bold text-[#F0F2E9] leading-none flex items-center gap-1.5">
                  Ask NEXORA
                  <span className="w-2 h-2 rounded-full bg-green-500 shadow-[0_0_8px_#22c55e]" />
                </div>
                <div className="text-[10px] text-[#E5A36B] truncate mt-0.5">
                  Context: {pageLabel}{selectedApp ? ` · ${selectedApp.id}` : ''}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-1 shrink-0">
              <button
                onClick={voice.toggleAutoSpeak}
                title={voice.autoSpeak ? 'Voice replies ON (click to mute)' : 'Voice replies OFF (click to enable)'}
                className={`p-1.5 rounded-lg hover:bg-[#0B1712]/60 transition-colors ${
                  voice.autoSpeak ? 'text-[#E5A36B]' : 'text-[#8FA38D]'
                }`}
              >
                {voice.autoSpeak ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
              </button>
              <button
                onClick={clearHistory}
                title="Clear conversation"
                className="p-1.5 rounded-lg text-[#B8C6B4] hover:text-rose-300 hover:bg-[#0B1712]/60"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => {
                  setOpen(false);
                  onNavigate('chat');
                }}
                title="Open full-page Ask NEXORA"
                className="p-1.5 rounded-lg text-[#B8C6B4] hover:text-[#E5A36B] hover:bg-[#0B1712]/60"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setOpen(false)}
                title="Minimize"
                className="p-1.5 rounded-lg text-[#B8C6B4] hover:text-[#F0F2E9] hover:bg-[#0B1712]/60"
              >
                <ChevronDown className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Context & Security Bar */}
          <div className="px-3.5 py-2 border-b border-[#26734D]/35 bg-[#0B1712]/70 flex items-center justify-between gap-2 text-[10.5px]">
            <select
              value={incidentId}
              onChange={(e) => setIncidentId(e.target.value)}
              className="flex-1 min-w-0 rounded-lg bg-[#12291E] border border-[#26734D]/60 px-2 py-1 text-[10.5px] text-[#F0F2E9]"
            >
              <option value="">All App Context</option>
              {incidents.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.id} — {i.title.slice(0, 26)}
                </option>
              ))}
            </select>
            <button
              onClick={() => {
                setOpen(false);
                onNavigate('security');
              }}
              title="Open Secure Control Center"
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[#173D2B] border border-[#26734D]/60 text-green-400 hover:border-[#C47A45] shrink-0"
            >
              <ShieldCheck className="w-3 h-3" /> Read-Only
            </button>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
            {messages.length === 0 && (
              <div className="py-4 text-center space-y-3">
                <div className="w-11 h-11 rounded-2xl bg-[#173D2B] border border-[#C47A45]/45 flex items-center justify-center mx-auto text-[#E5A36B]">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <div className="font-display text-sm font-bold text-[#F0F2E9]">How can I help on {pageLabel}?</div>
                  <p className="text-[11px] text-[#8FA38D] mt-0.5 px-2">
                    Answers strictly from stored evidence, incidents, and agent findings.
                  </p>
                </div>
                <div className="flex flex-col gap-1.5 text-left px-1">
                  {suggested.map((q) => (
                    <button
                      key={q}
                      onClick={() => send(q)}
                      className="w-full text-left px-3 py-2 rounded-xl bg-[#173D2B]/75 border border-[#26734D]/55 hover:border-[#C47A45] text-[11.5px] text-[#F0F2E9] transition-colors"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className={`flex gap-2 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {m.role !== 'user' && (
                  <div className="w-6.5 h-6.5 rounded-lg bg-[#173D2B] border border-[#C47A45]/45 flex items-center justify-center text-[#E5A36B] shrink-0 mt-0.5 p-1">
                    <Bot className="w-3.5 h-3.5" />
                  </div>
                )}
                <div
                  className={`max-w-[82%] rounded-2xl px-3 py-2 text-[12px] whitespace-pre-wrap leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-[#C47A45] text-[#0B1712] font-medium'
                      : 'bg-[#173D2B]/85 border border-[#26734D]/55 text-[#F0F2E9]'
                  }`}
                >
                  {m.content}
                  {m.role !== 'user' && voice.ttsSupported && (
                    <div className="mt-1.5 flex items-center justify-end">
                      <button
                        type="button"
                        onClick={() =>
                          voice.speakingId === String(m.id)
                            ? voice.stopSpeaking()
                            : voice.speak(m.content, String(m.id))
                        }
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#0B1712]/60 border border-[#26734D]/50 text-[9.5px] text-[#E5A36B] hover:border-[#E5A36B] transition-colors"
                        title={voice.speakingId === String(m.id) ? 'Stop speaking' : 'Listen to reply'}
                      >
                        {voice.speakingId === String(m.id) ? (
                          <><Square className="w-2.5 h-2.5 fill-current" /> Stop</>
                        ) : (
                          <><Volume2 className="w-2.5 h-2.5" /> Listen</>
                        )}
                      </button>
                    </div>
                  )}
                  {m.evidence_gap_flag && m.role !== 'user' && (
                    <div className="mt-1.5 flex items-center gap-1 text-[10px] text-red-300 bg-red-500/15 border border-red-400/40 rounded-md px-2 py-0.5">
                      <AlertTriangle className="w-3 h-3 shrink-0" /> Missing evidence noted.
                    </div>
                  )}
                  {m.citations?.length > 0 && (
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {m.citations.map((c: any, idx: number) => (
                        <span
                          key={idx}
                          className="px-1.5 py-0.5 rounded bg-[#0B1712]/80 border border-[#C47A45]/35 font-mono text-[9.5px] text-[#E5A36B]"
                        >
                          {c.id}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-6.5 h-6.5 rounded-lg bg-[#26734D]/60 border border-[#26734D] flex items-center justify-center text-[#F0F2E9] shrink-0 mt-0.5 p-1">
                    <UserIcon className="w-3.5 h-3.5" />
                  </div>
                )}
              </div>
            ))}

            {busy && (
              <div className="text-[11px] text-[#E5A36B] animate-pulse pl-8">
                Checking stored evidence...
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Quick Prompts strip when chatting */}
          {messages.length > 0 && (
            <div className="px-3 py-1.5 border-t border-[#26734D]/30 bg-[#0B1712]/60 flex gap-1.5 overflow-x-auto">
              {suggested.slice(0, 2).map((q) => (
                <button
                  key={q}
                  onClick={() => send(q)}
                  className="px-2.5 py-1 rounded-full bg-[#173D2B] border border-[#26734D]/60 hover:border-[#C47A45] text-[10px] text-[#F0F2E9] whitespace-nowrap shrink-0"
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          {/* Live Voice Status Banner */}
          {voice.listening && (
            <div className="px-3.5 py-1.5 border-t border-red-500/40 bg-red-500/12 flex items-center justify-between text-[11px] text-red-300">
              <span className="inline-flex items-center gap-1.5 font-medium">
                <span className="w-2 h-2 rounded-full bg-red-500 animate-ping" />
                Listening… speak your question
              </span>
              <button type="button" onClick={voice.stopListening} className="text-[10px] underline hover:text-white">
                Stop
              </button>
            </div>
          )}

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="p-3 border-t border-[#26734D]/45 bg-[#0E1F17] flex items-center gap-2"
          >
            <button
              type="button"
              onClick={voice.toggleListening}
              title={voice.listening ? 'Stop listening' : 'Speak your question (Voice Assistant)'}
              className={`p-2 rounded-xl border transition-all shrink-0 ${
                voice.listening
                  ? 'bg-red-500/20 border-red-400 text-red-300 animate-pulse shadow-[0_0_16px_rgba(239,68,68,0.45)]'
                  : 'bg-[#173D2B] border-[#26734D]/60 text-[#E5A36B] hover:border-[#E5A36B]'
              }`}
            >
              {voice.listening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
            </button>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={voice.listening ? 'Listening…' : `Ask or speak about ${pageLabel}...`}
              className="flex-1 rounded-xl bg-[#0B1712] border border-[#26734D]/60 px-3 py-2 text-xs text-[#F0F2E9] placeholder-[#677C68]"
            />
            <button
              disabled={busy || !input.trim()}
              type="submit"
              className="px-3 py-2 rounded-xl bg-[#C47A45] hover:bg-[#E5A36B] text-[#0B1712] font-bold text-xs disabled:opacity-50 inline-flex items-center gap-1 transition-colors"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}

      {/* Floating Launcher Row: Quick Voice Mic + Ask NEXORA Pill */}
      <div className="flex items-center gap-2">
        {!open && (
          <button
            type="button"
            onClick={() => {
              setOpen(true);
              setTimeout(() => voice.startListening(), 150);
            }}
            className="w-11 h-11 rounded-full bg-[#173D2B] border border-[#E5A36B]/60 text-[#E5A36B] hover:bg-[#26734D] hover:scale-[1.06] shadow-[0_10px_28px_rgba(0,0,0,0.55),0_0_18px_rgba(229,163,107,0.3)] flex items-center justify-center transition-all"
            title="Start NEXORA Voice Assistant"
          >
            <Mic className="w-4.5 h-4.5" />
          </button>
        )}
        <button
          onClick={() => setOpen((v) => !v)}
          className="group inline-flex items-center gap-2.5 px-4 py-3 rounded-full bg-gradient-to-r from-[#C47A45] to-[#E5A36B] text-[#0B1712] font-bold text-xs shadow-[0_10px_30px_rgba(0,0,0,0.55),0_0_24px_rgba(196,122,69,0.45)] hover:scale-[1.04] transition-all border border-[#F0F2E9]/35"
          title="Ask NEXORA AI Assistant (Available on every module)"
        >
          {open ? (
            <>
              <X className="w-4 h-4" /> Close Chat
            </>
          ) : (
            <>
              <span className="relative flex items-center justify-center">
                <MessageSquare className="w-4 h-4" />
                <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-green-500 ring-2 ring-[#E5A36B]" />
              </span>
              <span>Ask NEXORA</span>
            </>
          )}
        </button>
      </div>
    </div>
  );
}
