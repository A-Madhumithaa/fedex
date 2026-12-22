import React, { useEffect, useRef, useState } from 'react';
import { Send, Sparkles, Trash2, AlertTriangle, Bot, User as UserIcon, Mic, MicOff, Volume2, VolumeX, Square } from 'lucide-react';
import { api } from '../services/api';
import type { Application, Incident } from '../types';
import { GlassCard, PageHeader } from '../components/ui';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

const SUGGESTED_QUESTIONS = [
  'Why is my application slow?',
  'What caused this incident?',
  'Show me the evidence for this diagnosis',
  'Which specialist agents identified the problem?',
  'Have we seen this issue before?',
  'What should I investigate next?',
];

export function ChatPage({
  selectedApp,
  defaultIncidentId,
  notify,
}: {
  selectedApp: Application | null;
  defaultIncidentId: string | null;
  notify: (t: 'success' | 'error' | 'info' | 'warning', msg: string) => void;
}) {
  const [messages, setMessages] = useState<any[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [incidentId, setIncidentId] = useState<string>(defaultIncidentId || '');
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [provider, setProvider] = useState<any>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const load = async () => {
    try {
      const [h, incRes] = await Promise.all([
        api.chatHistory(selectedApp?.id),
        api.listIncidents({ application_id: selectedApp?.id }),
      ]);
      setMessages(h.messages || []);
      setProvider(h.llm_provider || null);
      setIncidents(incRes.incidents || []);
      if (!incidentId && incRes.incidents?.length) {
        setIncidentId(incRes.incidents[0].id);
      }
    } catch (e: any) {
      notify('error', e.message);
    }
  };

  useEffect(() => {
    load();
  }, [selectedApp?.id]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, busy]);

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
      notify('error', e.message);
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

  const clearHistory = async () => {
    voice.stopSpeaking();
    await api.clearChat();
    setMessages([]);
    notify('info', 'Chat history cleared.');
  };

  return (
    <div className="space-y-4 flex flex-col h-[calc(100vh-110px)]">
      <PageHeader
        title="Ask NEXORA"
        subtitle="Evidence-grounded natural-language assistant. Answers strictly from connected app records and flags missing evidence honestly."
        right={
          <div className="flex items-center gap-2">
            <select value={incidentId} onChange={(e) => setIncidentId(e.target.value)} className="rounded-xl bg-navy-950 border border-slate-700 px-3 py-2 text-xs text-white max-w-[240px]">
              <option value="">All App Context</option>
              {incidents.map((i) => <option key={i.id} value={i.id}>{i.id} — {i.title.slice(0, 30)}</option>)}
            </select>
            <button
              type="button"
              onClick={voice.toggleAutoSpeak}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-semibold transition-colors ${
                voice.autoSpeak
                  ? 'bg-[#C47A45]/20 border-[#E5A36B]/55 text-[#E5A36B]'
                  : 'bg-navy-900 border-slate-700 text-slate-400 hover:text-white'
              }`}
              title={voice.autoSpeak ? 'Mute automatic voice replies' : 'Enable automatic voice replies'}
            >
              {voice.autoSpeak ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
              <span className="hidden sm:inline">{voice.autoSpeak ? 'Voice On' : 'Voice Off'}</span>
            </button>
            <button onClick={clearHistory} className="p-2 rounded-xl border border-slate-700 bg-navy-900 text-slate-400 hover:text-rose-300" title="Clear chat">
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        }
      />

      <GlassCard className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 py-2.5 border-b border-slate-800/80 flex items-center justify-between text-[11px] bg-navy-950/60">
          <span className="inline-flex items-center gap-1.5 text-cyan-300">
            <Sparkles className="w-3.5 h-3.5" /> Engine: <strong>{provider?.model || 'NEXORA Evidence-Grounded Engine'}</strong>
          </span>
          <span className="text-slate-400">Zero hallucination guard: cites stored IDs only</span>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-cyan-500/20 to-violet-500/20 border border-cyan-400/35 flex items-center justify-center text-cyan-300 mb-3">
                <Bot className="w-7 h-7" />
              </div>
              <h3 className="font-display text-lg font-bold text-white">Ask about your application or active incident</h3>
              <p className="text-xs text-slate-400 max-w-md mt-1 mb-5">
                Every response is strictly grounded in stored evidence, agent findings, and incident memory for {selectedApp?.name || 'your app'}.
              </p>
              <div className="flex flex-wrap justify-center gap-2 max-w-xl">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    onClick={() => send(q)}
                    className="px-3 py-1.5 rounded-full bg-navy-900 border border-cyan-400/25 text-xs text-cyan-200 hover:bg-cyan-500/15 transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {m.role !== 'user' && (
                <div className="w-8 h-8 rounded-xl bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center text-cyan-300 shrink-0">
                  <Bot className="w-4 h-4" />
                </div>
              )}
              <div className={`max-w-[78%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                m.role === 'user'
                  ? 'bg-gradient-to-r from-cyan-600/30 to-blue-600/30 border border-cyan-400/35 text-white'
                  : 'bg-navy-900/80 border border-slate-700/60 text-slate-200'
              }`}>
                {m.content}
                {m.role !== 'user' && voice.ttsSupported && (
                  <div className="mt-2 flex items-center justify-end">
                    <button
                      type="button"
                      onClick={() =>
                        voice.speakingId === String(m.id)
                          ? voice.stopSpeaking()
                          : voice.speak(m.content, String(m.id))
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-950/70 border border-slate-700 text-[11px] text-[#E5A36B] hover:border-[#E5A36B] transition-colors"
                      title={voice.speakingId === String(m.id) ? 'Stop speaking' : 'Listen to reply'}
                    >
                      {voice.speakingId === String(m.id) ? (
                        <><Square className="w-3 h-3 fill-current" /> Stop</>
                      ) : (
                        <><Volume2 className="w-3 h-3" /> Listen</>
                      )}
                    </button>
                  </div>
                )}
                {m.evidence_gap_flag && m.role !== 'user' && (
                  <div className="mt-2.5 flex items-center gap-1.5 text-[11px] text-amber-300 bg-amber-500/10 border border-amber-400/25 rounded-lg px-2.5 py-1">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" /> Missing evidence noted — conclusions kept conservative.
                  </div>
                )}
                {m.citations?.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {m.citations.map((c: any, idx: number) => (
                      <span key={idx} className="px-2 py-0.5 rounded-md bg-navy-950 border border-cyan-400/25 font-mono text-[10px] text-cyan-200">
                        {c.id} · {c.label}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              {m.role === 'user' && (
                <div className="w-8 h-8 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-300 shrink-0">
                  <UserIcon className="w-4 h-4" />
                </div>
              )}
            </div>
          ))}
          {busy && <div className="text-xs text-cyan-300 animate-pulse pl-11">Checking stored evidence and reasoning...</div>}
          <div ref={bottomRef} />
        </div>

        {voice.listening && (
          <div className="px-4 py-2 border-t border-red-500/40 bg-red-500/12 flex items-center justify-between text-xs text-red-300">
            <span className="inline-flex items-center gap-2 font-medium">
              <span className="w-2.5 h-2.5 rounded-full bg-red-500 animate-ping" />
              Listening… speak your question clearly
            </span>
            <button type="button" onClick={voice.stopListening} className="underline hover:text-white">
              Stop Listening
            </button>
          </div>
        )}

        <div className="p-3 border-t border-slate-800 bg-navy-950/70">
          <form onSubmit={(e) => { e.preventDefault(); send(); }} className="flex items-center gap-2">
            <button
              type="button"
              onClick={voice.toggleListening}
              title={voice.listening ? 'Stop listening' : 'Speak your question (Voice Assistant)'}
              className={`p-2.5 rounded-xl border transition-all shrink-0 inline-flex items-center gap-1.5 text-xs font-semibold ${
                voice.listening
                  ? 'bg-red-500/20 border-red-400 text-red-300 animate-pulse shadow-[0_0_18px_rgba(239,68,68,0.45)]'
                  : 'bg-[#173D2B] border-[#26734D]/60 text-[#E5A36B] hover:border-[#E5A36B]'
              }`}
            >
              {voice.listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              <span className="hidden sm:inline">{voice.listening ? 'Listening' : 'Speak'}</span>
            </button>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={voice.listening ? 'Listening…' : "Ask or speak why it's slow, which agent found it, show evidence, or what to check next..."}
              className="flex-1 rounded-xl bg-navy-900 border border-slate-700 px-4 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
            <button disabled={busy || !input.trim()} type="submit" className="px-4 py-2.5 rounded-xl bg-[#C47A45] hover:bg-[#E5A36B] text-[#0B1712] text-sm font-bold disabled:opacity-50 inline-flex items-center gap-1.5 transition-colors">
              <Send className="w-4 h-4" /> Ask
            </button>
          </form>
        </div>
      </GlassCard>
    </div>
  );
}
