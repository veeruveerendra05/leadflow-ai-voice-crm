import { useState, useEffect, useRef } from 'react';
import { 
  Mic, 
  MicOff, 
  Sparkles, 
  RotateCcw, 
  CheckCircle2, 
  Globe, 
  Building2, 
  MapPin, 
  Calendar, 
  IndianRupee, 
  Phone, 
  AlertTriangle, 
  Volume2, 
  VolumeX, 
  Clock,
  Languages
} from 'lucide-react';
import { processVoice, executeVoice, getVoiceHistory } from '../api/client';

export default function VoiceAssistant() {
  const [transcript, setTranscript] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isExecuting, setIsExecuting] = useState(false);
  const [statusMessage, setStatusMessage] = useState('Ready for voice input or Wispr Flow dictation.');
  const [processedResult, setProcessedResult] = useState(null);
  const [executionResult, setExecutionResult] = useState(null);
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [voiceHistory, setVoiceHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  // Load recent voice history on mount
  useEffect(() => {
    let ignore = false;
    getVoiceHistory(5)
      .then((data) => {
        if (!ignore) {
          setVoiceHistory(data);
          setHistoryLoading(false);
        }
      })
      .catch((err) => {
        console.warn('Failed to load voice history:', err);
        if (!ignore) setHistoryLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, []);

  const refreshVoiceHistory = async () => {
    try {
      const data = await getVoiceHistory(5);
      setVoiceHistory(data);
    } catch (err) {
      console.warn('Failed to refresh voice history:', err);
    }
  };

  const recognitionRef = useRef(null);
  const isListeningRef = useRef(false);
  const committedTextRef = useRef('');
  const sessionFinalTextRef = useRef('');

  // Continuous speech recognition handling with pause tolerance and accumulated transcript preservation
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = 'en-IN';

      recognition.onresult = (event) => {
        let interim = '';
        let newFinal = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const res = event.results[i];
          const text = res[0].transcript;
          if (res.isFinal) {
            newFinal += ' ' + text;
          } else {
            interim += ' ' + text;
          }
        }

        if (newFinal) {
          sessionFinalTextRef.current = (sessionFinalTextRef.current + newFinal).trim();
        }

        const base = [committedTextRef.current, sessionFinalTextRef.current].filter(Boolean).join(' ').trim();
        const display = interim.trim() ? (base ? `${base} ${interim.trim()}` : interim.trim()) : base;
        setTranscript(display);
      };

      recognition.onerror = (e) => {
        console.warn('Speech recognition status/error:', e.error);
        if (e.error === 'no-speech' || e.error === 'aborted') {
          // Do not kill session on brief pauses in speech
          return;
        }
        isListeningRef.current = false;
        setIsListening(false);
        setStatusMessage(`Microphone: ${e.error}`);
      };

      recognition.onend = () => {
        // If user still intends to record, automatically restart (handles browser pause/silence timeouts)
        if (isListeningRef.current) {
          if (sessionFinalTextRef.current) {
            committedTextRef.current = [committedTextRef.current, sessionFinalTextRef.current].filter(Boolean).join(' ').trim();
            sessionFinalTextRef.current = '';
          }
          try {
            recognition.start();
          } catch {
            setTimeout(() => {
              if (isListeningRef.current) {
                try { recognition.start(); } catch (_err) { void _err; }
              }
            }, 250);
          }
        } else {
          setIsListening(false);
        }
      };

      recognitionRef.current = recognition;
    }
  }, []);

  const toggleListening = () => {
    if (!recognitionRef.current) {
      alert('Browser speech recognition not available. Please dictate using Wispr Flow directly into the text box.');
      return;
    }
    if (isListeningRef.current) {
      isListeningRef.current = false;
      setIsListening(false);
      try {
        recognitionRef.current.stop();
      } catch (err) {
        console.warn('Recognition stop error:', err);
      }
      setStatusMessage('Voice recognition paused.');
      const full = [committedTextRef.current, sessionFinalTextRef.current].filter(Boolean).join(' ').trim();
      committedTextRef.current = full;
      sessionFinalTextRef.current = '';
      setTranscript(full);
    } else {
      // Preserve any previously dictated, manual, or Wispr Flow text
      committedTextRef.current = transcript.trim();
      sessionFinalTextRef.current = '';
      isListeningRef.current = true;
      setIsListening(true);
      setStatusMessage('Listening live... speak naturally in any language.');
      try {
        recognitionRef.current.start();
      } catch (err) {
        console.error('Failed to start recognition:', err);
      }
    }
  };

  // Process transcript with FastAPI backend + Gemini Automatic Language Detection
  const handleProcessTranscript = async () => {
    if (!transcript.trim()) return;

    try {
      setIsProcessing(true);
      setStatusMessage('Auto-detecting language & structuring parameters with AI Core...');
      setExecutionResult(null);

      const response = await processVoice(transcript, 'auto');
      setProcessedResult(response);
      setStatusMessage(
        `Language: ${response.detected_language} (${response.detected_script}) — ${(response.confidence * 100).toFixed(0)}% AI confidence.`
      );

      // Auto-execute unambiguous completion commands after processing without requiring manual Mark Done
      if (response.intent === 'COMPLETE_FOLLOWUP' && !response.clarification_needed) {
        setStatusMessage('Completing follow-up in database...');
        const execRes = await executeVoice({
          intent: response.intent,
          entities: response.entities,
          confirmed: true,
          transcript: transcript,
          sub_actions: response.sub_actions,
          detected_language: response.detected_language,
          detected_language_code: response.detected_language_code,
        });
        setExecutionResult(execRes);
        setStatusMessage(execRes.speech_feedback || 'Follow-up marked as completed.');

        if (ttsEnabled && typeof window !== 'undefined' && 'speechSynthesis' in window) {
          window.speechSynthesis.cancel();
          const utterance = new SpeechSynthesisUtterance(execRes.speech_feedback);
          utterance.rate = 1.0;
          utterance.pitch = 1.0;
          utterance.lang = execRes.detected_language_code || response.detected_language_code || 'en-IN';
          window.speechSynthesis.speak(utterance);
        }

        window.dispatchEvent(new CustomEvent('crm-data-updated'));
        await refreshVoiceHistory();
      }
    } catch (error) {
      console.error('Voice processing failed:', error);
      setStatusMessage('Voice processing encountered an issue. Check connection.');
    } finally {
      setIsProcessing(false);
    }
  };

  // Execute confirmed CRM action
  const handleExecuteAction = async () => {
    if (!processedResult) return;

    try {
      setIsExecuting(true);
      setStatusMessage('Committing lead and scheduling follow-up in MongoDB Atlas...');

      const response = await executeVoice({
        intent: processedResult.intent,
        entities: processedResult.entities,
        confirmed: true,
        transcript: transcript,
        sub_actions: processedResult.sub_actions,
        detected_language: processedResult.detected_language,
        detected_language_code: processedResult.detected_language_code,
      });

      setExecutionResult(response);
      setStatusMessage(response.speech_feedback || 'Action executed successfully.');

      // Play audio TTS feedback in detected language if enabled
      if (ttsEnabled && typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(response.speech_feedback);
        utterance.rate = 1.0;
        utterance.pitch = 1.0;
        utterance.lang = response.detected_language_code || processedResult.detected_language_code || 'en-IN';
        window.speechSynthesis.speak(utterance);
      }

      // Reload audit history and inform CRM pages to refresh
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
      await refreshVoiceHistory();
    } catch (error) {
      console.error('Voice execution failed:', error);
      setStatusMessage('Error executing action in CRM.');
    } finally {
      setIsExecuting(false);
    }
  };

  const handleReset = () => {
    isListeningRef.current = false;
    setIsListening(false);
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch (_err) {
        void _err;
      }
    }
    committedTextRef.current = '';
    sessionFinalTextRef.current = '';
    setTranscript('');
    setProcessedResult(null);
    setExecutionResult(null);
    setStatusMessage('Ready for input.');
  };

  const handleTranscriptChange = (e) => {
    const val = e.target.value;
    setTranscript(val);
    committedTextRef.current = val;
    sessionFinalTextRef.current = '';
  };

  return (
    <div className="max-w-5xl mx-auto space-y-5 animate-in fade-in duration-300">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#D4AF37]/20">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-[#17132E]">
              Voice Assistant
            </h1>
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-widest bg-[#7C3AED]/15 text-[#7C3AED] border border-[#7C3AED]/30">
              <Sparkles className="w-3 h-3 text-[#D4AF37]" />
              Universal Multilingual
            </span>
          </div>
          <p className="text-xs sm:text-sm text-[#77718B] mt-0.5">
            Automatic language detection for real estate CRM voice commands
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* TTS Audio Confirmation Toggle */}
          <button
            type="button"
            onClick={() => setTtsEnabled(!ttsEnabled)}
            className={`flex items-center gap-2 px-3.5 py-1.5 rounded-xl text-xs font-bold border transition-all ${
              ttsEnabled
                ? 'bg-[#17132E] text-[#F2D78B] border-[#D4AF37]/40 shadow-xs'
                : 'bg-white text-[#77718B] border-slate-200'
            }`}
            title="Toggle Voice Audio TTS responses"
          >
            {ttsEnabled ? <Volume2 className="w-4 h-4 text-[#D4AF37]" /> : <VolumeX className="w-4 h-4 text-slate-400" />}
            <span>Spoken TTS: {ttsEnabled ? 'ON' : 'OFF'}</span>
          </button>
        </div>
      </div>

      {/* Compact Interactive AI Voice Orb Stage */}
      <div className="relative rounded-2xl bg-midnight-card border border-[#D4AF37]/25 py-4 px-6 sm:py-5 sm:px-8 shadow-xl overflow-hidden text-center flex flex-col items-center justify-center">
        {/* Decorative Golden Ambient Gradients */}
        <div className="absolute top-0 right-0 -mr-16 -mt-16 w-56 h-56 rounded-full bg-[#7C3AED]/20 blur-2xl pointer-events-none" />
        <div className="absolute bottom-0 left-0 -ml-16 -mb-16 w-56 h-56 rounded-full bg-[#D4AF37]/15 blur-2xl pointer-events-none" />

        {/* Central Compact AI Orb Assembly */}
        <div className="relative z-10 w-28 h-28 sm:w-32 sm:h-32 flex items-center justify-center my-1.5">
          {/* Outer Champagne Gold Orbit Ring */}
          <div 
            className={`absolute inset-0 rounded-full border border-dashed border-[#F2D78B]/40 animate-orb-ring-reverse ${
              isListening ? 'border-[#F2D78B] scale-105' : ''
            }`}
          />

          {/* Secondary Gold Orbital Ring */}
          <div 
            className={`absolute inset-2 rounded-full border border-[#D4AF37]/30 animate-orb-ring ${
              isListening ? 'border-[#D4AF37]/70' : ''
            }`}
          >
            <span className="absolute top-0 left-1/2 -ml-1 -mt-1 w-2 h-2 rounded-full bg-[#F2D78B] shadow-[0_0_6px_#F2D78B]" />
            <span className="absolute bottom-0 right-1/2 -mr-1 -mb-1 w-1.5 h-1.5 rounded-full bg-[#7C3AED] shadow-[0_0_4px_#7C3AED]" />
          </div>

          {/* Interactive Core AI Orb Button */}
          <button
            type="button"
            onClick={toggleListening}
            disabled={isProcessing}
            aria-label={isListening ? 'Stop recording voice' : 'Start voice dictation'}
            className={`relative z-20 w-20 h-20 sm:w-24 sm:h-24 rounded-full flex flex-col items-center justify-center transition-all duration-300 transform active:scale-95 cursor-pointer group ${
              isProcessing
                ? 'bg-gradient-to-tr from-[#7C3AED] via-[#91671A] to-[#D4AF37] animate-pulse shadow-[0_0_35px_rgba(212,175,55,0.4)]'
                : isListening
                ? 'bg-gradient-to-tr from-rose-600 via-[#7C3AED] to-[#D4AF37] shadow-[0_0_40px_rgba(212,175,55,0.5)] scale-102'
                : 'bg-gradient-to-tr from-[#17132E] via-[#7C3AED] to-[#D4AF37] hover:scale-105 shadow-[0_0_30px_rgba(124,58,237,0.45)]'
            }`}
          >
            {/* Inner Rim */}
            <div className="absolute inset-1 rounded-full bg-gradient-to-br from-[#17132E] via-[#1f193d] to-[#17132E] flex flex-col items-center justify-center p-2 text-center">
              {isProcessing ? (
                <>
                  <div className="w-5 h-5 sm:w-6 sm:h-6 border-2 border-[#F2D78B] border-t-transparent rounded-full animate-spin mb-0.5" />
                  <span className="text-[9px] font-black uppercase tracking-widest text-[#F2D78B]">AI Structuring</span>
                </>
              ) : isListening ? (
                <>
                  <MicOff className="w-5 h-5 sm:w-6 sm:h-6 text-rose-400 animate-bounce mb-0.5" />
                  <span className="text-[9px] font-black uppercase tracking-widest text-rose-300">Tap to Stop</span>
                </>
              ) : (
                <>
                  <div className="relative">
                    <Mic className="w-5 h-5 sm:w-6 sm:h-6 text-[#F2D78B] group-hover:scale-110 transition-transform mb-0.5" />
                    <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-[#D4AF37] shadow-[0_0_6px_#D4AF37] animate-ping" />
                  </div>
                  <span className="text-[9px] font-black uppercase tracking-widest text-[#F8E6B6]">Tap to Speak</span>
                </>
              )}
            </div>
          </button>
        </div>

        {/* Compact Waveform / Processing Indicator */}
        <div className="mt-2 flex items-center justify-center gap-1 h-6">
          {isListening ? (
            [16, 24, 12, 28, 20, 24, 14, 26, 12, 22, 18].map((h, i) => (
              <span
                key={i}
                className="w-1 bg-gradient-to-t from-[#7C3AED] via-[#D4AF37] to-[#F2D78B] rounded-full animate-wave-bar"
                style={{
                  height: `${h}px`,
                  animationDelay: `${i * 90}ms`,
                }}
              />
            ))
          ) : isProcessing ? (
            <div className="flex items-center gap-1.5 text-xs font-bold text-[#F2D78B] animate-pulse">
              <Sparkles className="w-3.5 h-3.5 text-[#D4AF37]" />
              <span>Universal Multilingual AI processing speech...</span>
            </div>
          ) : (
            <div className="flex items-center gap-1">
              {[8, 12, 8, 14, 10, 12, 8, 10].map((h, i) => (
                <span
                  key={i}
                  className="w-0.5 bg-[#B49AFF]/30 rounded-full"
                  style={{ height: `${h}px` }}
                />
              ))}
            </div>
          )}
        </div>

        {/* Compact Status Badge */}
        <div className="mt-2 inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-semibold bg-[#17132E]/90 border border-[#D4AF37]/30 text-[#EAE2FF]">
          <span className={`w-1.5 h-1.5 rounded-full ${isListening ? 'bg-rose-400 animate-ping' : isProcessing ? 'bg-[#D4AF37] animate-spin' : 'bg-[#D4AF37]'}`} />
          <span>{statusMessage}</span>
        </div>
      </div>

      {/* Automatic Language Detection & Dictation Studio */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-5 sm:p-6 shadow-luxury space-y-4">
        {/* Automatic Language Detection Active Indicator */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <Globe className="w-4 h-4 text-[#D4AF37]" />
            <div>
              <h3 className="text-xs sm:text-sm font-bold text-[#17132E]">Automatic Language Detection</h3>
            </div>
          </div>

          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#FAF9F6] border border-[#D4AF37]/40 text-[11px] font-bold text-[#17132E]">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-[#D4AF37] font-black">Auto-Detect Active</span>
          </div>
        </div>

        {/* Dictation Box */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E] flex items-center gap-1.5">
              <span>Dictated Transcript / Field Notes</span>
              <span className="text-[9px] text-[#7C3AED] bg-[#EAE2FF]/60 px-2 py-0.5 rounded-full font-bold">
                Wispr Flow Compatible
              </span>
            </label>
            {transcript && (
              <span className="text-[11px] text-[#77718B] font-medium">
                {transcript.split(/\s+/).filter(Boolean).length} words
              </span>
            )}
          </div>

          <div className="relative">
            <textarea
              rows={3}
              value={transcript}
              onChange={handleTranscriptChange}
              placeholder="Speak naturally in any language..."
              className="w-full rounded-xl border border-slate-200/90 bg-[#FAF9F6] p-3 text-xs sm:text-sm text-[#171717] placeholder-[#77718B]/70 focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none transition-all leading-relaxed font-sans"
            />
          </div>

          {/* Action Row */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleProcessTranscript}
                disabled={isProcessing || !transcript.trim()}
                className={`inline-flex items-center gap-2 px-6 py-3 rounded-xl text-xs sm:text-sm font-extrabold transition-all transform ${
                  isProcessing || !transcript.trim()
                    ? 'bg-slate-200 text-slate-400 cursor-not-allowed'
                    : 'bg-gold-metallic bg-gold-metallic-hover text-[#17132E] shadow-gold-button active:scale-98'
                }`}
              >
                {isProcessing ? (
                  <>
                    <div className="w-4 h-4 border-2 border-[#17132E] border-t-transparent rounded-full animate-spin" />
                    <span>Detecting Language & Extracting...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4 text-[#17132E]" />
                    <span>Process Voice Note</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1.5 px-4 py-3 rounded-xl text-xs sm:text-sm font-bold text-[#77718B] hover:text-[#17132E] hover:bg-slate-100 transition-all border border-slate-200"
              >
                <RotateCcw className="w-4 h-4" />
                <span>Reset</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Clarification Alert Banner */}
      {processedResult?.clarification_needed && (
        <div className="bg-amber-50/90 border border-amber-300 rounded-2xl p-5 flex items-start gap-3.5 shadow-sm animate-in fade-in">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <h4 className="text-xs font-bold text-amber-900 uppercase tracking-wider">
              Clarification Needed Before CRM Commit
            </h4>
            <p className="text-xs text-amber-800 leading-relaxed font-medium">
              {processedResult.clarification_question || 'Some critical lead details were ambiguous in the spoken voice note. Please review the extracted preview below before confirming.'}
            </p>
          </div>
        </div>
      )}

      {/* Extracted Entities Preview Card */}
      {processedResult && (
        <div className="bg-white rounded-3xl border border-[#D4AF37]/30 p-6 sm:p-8 shadow-luxury space-y-6 animate-in fade-in duration-200">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider px-3 py-1 rounded-full bg-[#7C3AED]/15 text-[#7C3AED] border border-[#7C3AED]/30">
                  {processedResult.intent}
                </span>
                <span className="text-xs font-bold px-3 py-1 rounded-full bg-[#17132E] text-[#F2D78B] border border-[#D4AF37]/40 flex items-center gap-1.5">
                  <Globe className="w-3.5 h-3.5 text-[#D4AF37]" />
                  Detected: {processedResult.detected_language} ({processedResult.detected_script})
                </span>
                <span className="text-xs text-[#77718B]">
                  Confidence: <span className="font-bold text-[#17132E]">{(processedResult.confidence * 100).toFixed(0)}%</span>
                </span>
              </div>
              <h3 className="text-xl font-extrabold text-[#17132E] mt-1.5">
                Extracted CRM Record (Standardized English)
              </h3>
            </div>

            <button
              type="button"
              disabled={isExecuting}
              onClick={handleExecuteAction}
              className={`inline-flex items-center gap-2 px-6 py-3 rounded-xl font-extrabold text-xs sm:text-sm text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98 ${
                isExecuting ? 'opacity-70 cursor-not-allowed' : ''
              }`}
            >
              {isExecuting ? (
                <>
                  <div className="w-4 h-4 border-2 border-[#17132E] border-t-transparent rounded-full animate-spin" />
                  <span>Saving to MongoDB Atlas...</span>
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4 text-[#17132E]" />
                  <span>Confirm & Save to CRM</span>
                </>
              )}
            </button>
          </div>

          {/* Spoken Voice Assistant Feedback (In User's Detected Spoken Language) */}
          {processedResult.speech_summary && (
            <div className="p-4 rounded-2xl bg-gradient-to-r from-[#17132E]/5 via-[#7C3AED]/5 to-[#D4AF37]/10 border border-[#D4AF37]/30 flex items-start gap-3">
              <Languages className="w-4 h-4 text-[#7C3AED] shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <span className="text-[10px] font-bold uppercase tracking-wider text-[#7C3AED]">
                  Voice Assistant Response ({processedResult.detected_language})
                </span>
                <p className="text-xs font-semibold text-[#17132E]">
                  "{processedResult.speech_summary}"
                </p>
              </div>
            </div>
          )}

          {/* Bento-Grid of Extracted Fields (In Standardized English) */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div className="p-4 rounded-2xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
              <span className="text-[11px] font-bold text-[#77718B] uppercase tracking-wider">
                Customer Name (Preserved)
              </span>
              <p className="text-base font-extrabold text-[#17132E]">
                {processedResult.entities.customer_name || 'Prospect'}
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
              <span className="text-[11px] font-bold text-[#77718B] uppercase tracking-wider flex items-center gap-1.5">
                <Building2 className="w-3.5 h-3.5 text-[#7C3AED]" /> Configuration / Type
              </span>
              <p className="text-base font-extrabold text-[#17132E]">
                {processedResult.entities.configuration || processedResult.entities.property_type || 'Apartment'}
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
              <span className="text-[11px] font-bold text-[#77718B] uppercase tracking-wider flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-[#7C3AED]" /> Target Locality
              </span>
              <p className="text-base font-extrabold text-[#17132E]">
                {processedResult.entities.location || 'Preferred Location'}
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-gradient-to-br from-[#17132E] to-[#241846] text-white border border-[#D4AF37]/30 space-y-1 shadow-sm">
              <span className="text-[11px] font-bold text-[#F2D78B] uppercase tracking-wider flex items-center gap-1.5">
                <IndianRupee className="w-3.5 h-3.5 text-[#D4AF37]" /> Budget (Normalized)
              </span>
              <p className="text-lg font-black text-white">
                {processedResult.entities.budget_formatted || (processedResult.entities.budget_inr ? `₹${processedResult.entities.budget_inr}` : 'Not specified')}
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
              <span className="text-[11px] font-bold text-[#77718B] uppercase tracking-wider flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-[#7C3AED]" /> Scheduled Follow-up (IST)
              </span>
              <p className="text-sm font-extrabold text-[#17132E]">
                {processedResult.entities.follow_up_at
                  ? processedResult.entities.follow_up_at.replace('T', ' at ').substring(0, 19)
                  : 'No scheduled callback'}
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
              <span className="text-[11px] font-bold text-[#77718B] uppercase tracking-wider flex items-center gap-1.5">
                <Phone className="w-3.5 h-3.5 text-[#7C3AED]" /> Contact Phone
              </span>
              <p className="text-sm font-extrabold text-[#17132E]">
                {processedResult.entities.phone || '+91 (Captured on call)'}
              </p>
            </div>
          </div>

          {/* Dictated Requirements Snippet in Standardized English */}
          <div className="bg-[#FAF9F6] rounded-2xl p-4 border border-slate-200 text-xs text-[#171717]">
            <span className="font-bold text-[#17132E] block mb-1">Standardized CRM Requirements (English):</span>
            <p className="italic text-[#77718B] leading-relaxed">
              "{processedResult.entities.requirements || transcript}"
            </p>
          </div>
        </div>
      )}

      {/* Execution Success Feedback Banner */}
      {executionResult && (
        <div className="bg-[#17132E] text-white border border-[#D4AF37]/50 rounded-3xl p-6 shadow-xl flex items-start gap-4 animate-in fade-in">
          <div className="p-2.5 rounded-2xl bg-[#D4AF37] text-[#17132E] shrink-0 mt-0.5">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <h4 className="text-sm font-black uppercase tracking-wider text-[#F2D78B]">
                {executionResult.action_performed}
              </h4>
              <span className="text-[10px] bg-emerald-500/20 text-emerald-300 font-extrabold px-2 py-0.5 rounded-full">
                Saved to MongoDB Atlas
              </span>
              {executionResult.detected_language && (
                <span className="text-[10px] bg-[#7C3AED]/30 text-[#EAE2FF] font-bold px-2 py-0.5 rounded-full">
                  {executionResult.detected_language}
                </span>
              )}
            </div>
            <p className="text-xs sm:text-sm text-[#EAE2FF] leading-relaxed font-medium">
              {executionResult.speech_feedback}
            </p>
          </div>
        </div>
      )}

      {/* Audit History Timeline */}
      <div className="bg-white rounded-3xl border border-slate-200/90 p-6 sm:p-8 shadow-luxury space-y-4">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100">
          <div>
            <h3 className="text-base font-extrabold text-[#17132E] flex items-center gap-2">
              <Clock className="w-4 h-4 text-[#7C3AED]" />
              Voice Command Audit History
            </h3>
            <p className="text-xs text-[#77718B]">Chronological log of voice notes and executed CRM transitions</p>
          </div>
          <button
            onClick={refreshVoiceHistory}
            className="text-xs font-bold text-[#7C3AED] hover:text-[#5B21B6] transition-colors"
          >
            Refresh History
          </button>
        </div>

        {historyLoading ? (
          <p className="text-xs text-[#77718B] py-4 text-center">Loading audit log...</p>
        ) : voiceHistory.length === 0 ? (
          <div className="text-center py-8 text-xs text-[#77718B] space-y-1">
            <p className="font-semibold text-[#17132E]">No voice actions recorded yet.</p>
            <p>Every voice dictation and lead creation will appear here in chronological order.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {voiceHistory.map((item) => (
              <div key={item.activity_id} className="py-3 flex items-center justify-between gap-4 text-xs">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-[#17132E]">{item.action}</span>
                    <span className="text-[10px] bg-[#7C3AED]/10 text-[#7C3AED] font-bold px-2 py-0.5 rounded-md">
                      {item.intent}
                    </span>
                  </div>
                  {item.transcript && (
                    <p className="text-[#77718B] truncate max-w-xl italic">
                      "{item.transcript}"
                    </p>
                  )}
                </div>
                <span className="text-[#77718B] text-[11px] shrink-0 font-medium">
                  {item.created_at ? item.created_at.substring(11, 16) : ''}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
