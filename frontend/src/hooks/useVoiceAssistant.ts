import { useCallback, useEffect, useRef, useState } from 'react';

function cleanForSpeech(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, ' code snippet omitted ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/^#{1,6}\s*/gm, '')
    .replace(/^[-•*]\s*/gm, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

export function useVoiceAssistant({
  onInterim,
  onFinal,
  onError,
}: {
  onInterim?: (text: string) => void;
  onFinal: (text: string) => void;
  onError?: (msg: string) => void;
}) {
  const [listening, setListening] = useState(false);
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState<boolean>(() => {
    try {
      return localStorage.getItem('nexora_voice_autospeak') !== 'false';
    } catch {
      return true;
    }
  });

  const recognitionRef = useRef<any>(null);
  const onInterimRef = useRef(onInterim);
  const onFinalRef = useRef(onFinal);
  const onErrorRef = useRef(onError);
  onInterimRef.current = onInterim;
  onFinalRef.current = onFinal;
  onErrorRef.current = onError;

  const sttSupported =
    typeof window !== 'undefined' &&
    Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

  useEffect(() => {
    try {
      localStorage.setItem('nexora_voice_autospeak', String(autoSpeak));
    } catch {
      /* ignore storage errors */
    }
  }, [autoSpeak]);

  const stopSpeaking = useCallback(() => {
    if (ttsSupported) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        /* ignore */
      }
    }
    setSpeakingId(null);
  }, [ttsSupported]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        /* ignore */
      }
      recognitionRef.current = null;
    }
    setListening(false);
  }, []);

  const speak = useCallback(
    (text: string, id = 'latest') => {
      if (!ttsSupported) {
        onErrorRef.current?.('Voice playback is not supported in this browser.');
        return;
      }
      stopSpeaking();
      const clean = cleanForSpeech(text);
      if (!clean) return;
      const utter = new SpeechSynthesisUtterance(clean);
      utter.rate = 1.02;
      utter.pitch = 1.0;
      const voices = window.speechSynthesis.getVoices?.() || [];
      const preferred =
        voices.find((v) => /en[-_](US|GB|IN)/i.test(v.lang) && /natural|google|samantha|aria|zira|david/i.test(v.name)) ||
        voices.find((v) => /^en/i.test(v.lang));
      if (preferred) utter.voice = preferred;
      utter.onstart = () => setSpeakingId(id);
      utter.onend = () => setSpeakingId(null);
      utter.onerror = () => setSpeakingId(null);
      try {
        window.speechSynthesis.speak(utter);
      } catch {
        setSpeakingId(null);
      }
    },
    [ttsSupported, stopSpeaking]
  );

  const startListening = useCallback(() => {
    if (!sttSupported) {
      onErrorRef.current?.('Voice input requires Chrome or Edge (Web Speech API).');
      return;
    }
    stopSpeaking();
    stopListening();
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const rec = new SpeechRec();
    rec.lang = 'en-US';
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;

    let finalText = '';
    rec.onstart = () => setListening(true);
    rec.onresult = (event: any) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const res = event.results[i];
        const chunk = res[0]?.transcript || '';
        if (res.isFinal) {
          finalText += chunk;
        } else {
          interim += chunk;
        }
      }
      const preview = (finalText + interim).trim();
      if (preview) onInterimRef.current?.(preview);
    };
    rec.onerror = (event: any) => {
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        onErrorRef.current?.('Microphone permission denied. Allow mic access in your browser to use voice.');
      } else if (event.error && event.error !== 'no-speech' && event.error !== 'aborted') {
        onErrorRef.current?.(`Voice input error: ${event.error}`);
      }
      setListening(false);
      recognitionRef.current = null;
    };
    rec.onend = () => {
      setListening(false);
      recognitionRef.current = null;
      const clean = finalText.trim();
      if (clean) onFinalRef.current(clean);
    };

    recognitionRef.current = rec;
    try {
      rec.start();
    } catch {
      setListening(false);
      recognitionRef.current = null;
    }
  }, [sttSupported, stopListening, stopSpeaking]);

  const toggleListening = useCallback(() => {
    if (listening) stopListening();
    else startListening();
  }, [listening, startListening, stopListening]);

  const toggleAutoSpeak = useCallback(() => {
    setAutoSpeak((prev) => {
      if (prev) stopSpeaking();
      return !prev;
    });
  }, [stopSpeaking]);

  useEffect(() => {
    return () => {
      stopListening();
      stopSpeaking();
    };
  }, [stopListening, stopSpeaking]);

  return {
    sttSupported,
    ttsSupported,
    listening,
    speakingId,
    autoSpeak,
    startListening,
    stopListening,
    toggleListening,
    speak,
    stopSpeaking,
    toggleAutoSpeak,
  };
}
