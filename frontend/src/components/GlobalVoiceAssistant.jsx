import { useState, useEffect, useRef } from 'react';
import { 
  Mic, 
  MicOff, 
  Sparkles, 
  X, 
  CheckCircle2, 
  RotateCcw,
  FileText,
  Save,
  ArrowRight
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { processVoiceNote, createNote, getLeads } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function GlobalVoiceAssistant() {
  const { isAuthenticated } = useAuth();
  const [isOpen, setIsOpen] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState('Speak or dictate customer instructions.');
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [savedNoteId, setSavedNoteId] = useState(null);

  // Structured note fields for user review and editing
  const [noteTitle, setNoteTitle] = useState('');
  const [noteContent, setNoteContent] = useState('');
  const [customerName, setCustomerName] = useState('');
  const [matchedLeadId, setMatchedLeadId] = useState('');
  const [detectedLanguage, setDetectedLanguage] = useState('English');
  const [leads, setLeads] = useState([]);

  const recognitionRef = useRef(null);
  const isListeningRef = useRef(false);
  const committedTextRef = useRef('');
  const sessionFinalTextRef = useRef('');

  // Listen for global open event (e.g. from Dashboard "Record Note" button)
  useEffect(() => {
    const handleOpen = () => {
      setIsOpen(true);
      setSaveSuccess(false);
    };
    window.addEventListener('open-voice-note-maker', handleOpen);
    return () => window.removeEventListener('open-voice-note-maker', handleOpen);
  }, []);

  // Initialize Speech Recognition with continuous accumulated dictation
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition();
      recognition.continuous = true;
      recognition.interimResults = true;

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
        console.warn('Voice note mic error:', e.error);
        if (e.error === 'no-speech' || e.error === 'aborted') {
          return;
        }
        isListeningRef.current = false;
        setIsListening(false);
        setStatusMessage(`Microphone: ${e.error}`);
      };

      recognition.onend = () => {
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

  // Fetch leads for customer linking dropdown
  useEffect(() => {
    if (isAuthenticated && isOpen) {
      getLeads({ limit: 100 })
        .then((data) => setLeads(Array.isArray(data) ? data : []))
        .catch((err) => console.error('Failed to load leads for note maker:', err));
    }
  }, [isAuthenticated, isOpen]);

  // Don't render floating assistant if not authenticated
  if (!isAuthenticated) return null;

  const toggleListening = () => {
    if (!recognitionRef.current) {
      alert('Browser speech recognition unavailable. You can dictate using Wispr Flow directly into the text area.');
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
      setStatusMessage('Recording paused. Click "Process Note" to structure.');
      const full = [committedTextRef.current, sessionFinalTextRef.current].filter(Boolean).join(' ').trim();
      committedTextRef.current = full;
      sessionFinalTextRef.current = '';
      setTranscript(full);
    } else {
      setSaveSuccess(false);
      committedTextRef.current = transcript.trim();
      sessionFinalTextRef.current = '';
      isListeningRef.current = true;
      setIsListening(true);
      setStatusMessage('Listening live... speak customer preferences or feedback.');
      try {
        recognitionRef.current.start();
      } catch (err) {
        console.error('Failed to start speech recognition:', err);
      }
    }
  };

  // Process note using Gemini / NLP pipeline without creating leads/tasks
  const handleProcessNote = async () => {
    if (!transcript.trim()) return;

    try {
      setIsProcessing(true);
      setStatusMessage('Extracting customer requirements and organizing bullets...');

      const res = await processVoiceNote(transcript, 'auto');
      setNoteTitle(res.title || 'Customer Requirements Note');
      setNoteContent(res.processed_content || transcript);
      setCustomerName(res.customer_name || '');
      setMatchedLeadId(res.lead_id || '');
      setDetectedLanguage(res.detected_language || 'English');

      setStatusMessage(`Language: ${res.detected_language}. Review and edit note below.`);
    } catch (err) {
      console.error('Error processing voice note:', err);
      // Fallback
      setNoteTitle('Customer Note');
      setNoteContent(transcript);
      setStatusMessage('Processed locally. Ready to save.');
    } finally {
      setIsProcessing(false);
    }
  };

  // Save permanently to MongoDB in notes collection
  const handleSaveToDatabase = async () => {
    if (!noteTitle.trim() || !noteContent.trim()) {
      alert('Please provide a note title and content.');
      return;
    }

    try {
      setIsSaving(true);
      setStatusMessage('Saving note permanently to MongoDB Atlas...');

      const saved = await createNote({
        title: noteTitle.trim(),
        processed_content: noteContent.trim(),
        original_transcript: transcript.trim() || undefined,
        customer_name: customerName.trim() || undefined,
        lead_id: matchedLeadId || undefined,
        detected_language: detectedLanguage,
      });

      setSavedNoteId(saved.note_id);
      setSaveSuccess(true);
      setStatusMessage('Note saved permanently to MongoDB.');

      // Dispatch event to refresh Notes page and activities
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
    } catch (err) {
      console.error('Failed to save note:', err);
      setStatusMessage('Error saving note to database.');
      alert('Failed to save note to MongoDB. Please check database connection.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = () => {
    isListeningRef.current = false;
    setIsListening(false);
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch (_err) { void _err; }
    }
    committedTextRef.current = '';
    sessionFinalTextRef.current = '';
    setTranscript('');
    setNoteTitle('');
    setNoteContent('');
    setCustomerName('');
    setMatchedLeadId('');
    setSaveSuccess(false);
    setSavedNoteId(null);
    setStatusMessage('Speak or dictate customer instructions.');
  };

  const handleTranscriptChange = (e) => {
    const val = e.target.value;
    setTranscript(val);
    committedTextRef.current = val;
    sessionFinalTextRef.current = '';
  };

  return (
    <>
      {/* Floating Action Button */}
      <div className="fixed bottom-6 right-6 z-50">
        <button
          type="button"
          onClick={() => setIsOpen(!isOpen)}
          aria-label="Open LeadFlow AI Voice Note Maker"
          className="group relative flex items-center justify-center w-14 h-14 sm:w-16 sm:h-16 rounded-full bg-gradient-to-tr from-[#17132E] via-[#7C3AED] to-[#D4AF37] text-[#F2D78B] shadow-2xl hover:scale-108 active:scale-95 transition-all duration-300 border-2 border-[#D4AF37]/40 hover:border-[#F2D78B]"
        >
          {/* Subtle Outer Pulse Ring */}
          <span className="absolute -inset-1 rounded-full bg-[#D4AF37]/30 blur-sm group-hover:bg-[#D4AF37]/50 animate-pulse pointer-events-none" />

          {/* Icon */}
          <div className="relative z-10 flex items-center justify-center">
            {isOpen ? (
              <X className="w-6 h-6 sm:w-7 sm:h-7 text-[#F2D78B]" />
            ) : (
              <>
                <Mic className="w-6 h-6 sm:w-7 sm:h-7 text-[#F2D78B] group-hover:scale-110 transition-transform" />
                <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-[#D4AF37] animate-ping" />
              </>
            )}
          </div>
        </button>
      </div>

      {/* Floating Dedicated Voice Note Maker Drawer / Modal */}
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/50 backdrop-blur-xs animate-in fade-in duration-200">
          <div 
            className="w-full sm:max-w-md bg-white rounded-t-3xl sm:rounded-3xl border border-[#D4AF37]/30 shadow-2xl overflow-hidden flex flex-col max-h-[92vh] animate-in slide-in-from-bottom duration-300"
          >
            {/* Modal Header */}
            <div className="flex items-center justify-between p-4 sm:p-5 bg-gradient-to-r from-[#17132E] via-[#241846] to-[#17132E] text-white border-b border-[#D4AF37]/30">
              <div className="flex items-center gap-2">
                <div className="p-1.5 rounded-lg bg-[#D4AF37]/20 border border-[#D4AF37]/40">
                  <FileText className="w-4 h-4 text-[#F2D78B]" />
                </div>
                <div>
                  <h3 className="text-sm font-extrabold text-white">Voice Note Maker</h3>
                  <p className="text-[10px] text-[#EAE2FF]">Capture extra customer requirements &amp; preferences</p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setIsOpen(false)}
                className="p-1.5 rounded-xl text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Scrollable Body */}
            <div className="p-4 sm:p-5 overflow-y-auto space-y-4 text-left">
              {/* Success Notification */}
              {saveSuccess ? (
                <div className="p-5 rounded-2xl bg-emerald-50 border border-emerald-300 text-center space-y-3 animate-in zoom-in-95">
                  <div className="w-12 h-12 rounded-full bg-emerald-100 border border-emerald-300 flex items-center justify-center mx-auto text-emerald-600">
                    <CheckCircle2 className="w-6 h-6" />
                  </div>
                  <div>
                    <h4 className="text-sm font-black text-emerald-950">Note Permanently Saved!</h4>
                    <p className="text-xs text-emerald-800 font-medium mt-1">
                      Recorded in MongoDB Atlas with ID <span className="font-bold">{savedNoteId}</span>.
                    </p>
                  </div>
                  <div className="flex items-center justify-center gap-2 pt-2">
                    <Link
                      to="/notes"
                      onClick={() => setIsOpen(false)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-[#17132E] bg-gold-metallic shadow-xs"
                    >
                      <span>View in Notes</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                    <button
                      type="button"
                      onClick={handleReset}
                      className="px-3.5 py-2 rounded-xl text-xs font-bold text-slate-600 hover:bg-slate-200"
                    >
                      Record Another
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  {/* Speech Recording Bar */}
                  <div className="flex items-center justify-between gap-3 p-3 rounded-2xl bg-[#FAF9F6] border border-[#D4AF37]/30">
                    <button
                      type="button"
                      onClick={toggleListening}
                      className={`relative flex items-center justify-center w-11 h-11 rounded-xl transition-all shadow-sm ${
                        isListening
                          ? 'bg-rose-500 text-white animate-pulse'
                          : 'bg-[#17132E] text-[#F2D78B] hover:bg-[#7C3AED]'
                      }`}
                    >
                      {isListening ? <MicOff className="w-5 h-5 text-white" /> : <Mic className="w-5 h-5 text-[#F2D78B]" />}
                    </button>

                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-bold text-[#17132E] truncate">
                        {isListening ? 'Listening live...' : 'Click mic to speak'}
                      </p>
                      <p className="text-[10px] text-[#77718B] truncate">
                        {statusMessage}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={handleProcessNote}
                      disabled={isProcessing || !transcript.trim()}
                      className={`inline-flex items-center gap-1 px-3 py-2 rounded-xl text-xs font-extrabold transition-all ${
                        isProcessing || !transcript.trim()
                          ? 'bg-slate-200 text-slate-400 cursor-not-allowed'
                          : 'bg-gold-metallic text-[#17132E] shadow-xs active:scale-95'
                      }`}
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      <span>{isProcessing ? 'Formatting...' : 'Process Note'}</span>
                    </button>
                  </div>

                  {/* Transcript Field */}
                  <div className="space-y-1">
                    <div className="flex items-center justify-between">
                      <label className="text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                        Dictated Customer Info
                      </label>
                      <span className="text-[10px] text-[#7C3AED] font-bold bg-[#EAE2FF] px-2 py-0.5 rounded-full">
                        Wispr Flow Compatible
                      </span>
                    </div>
                    <textarea
                      rows={3}
                      value={transcript}
                      onChange={handleTranscriptChange}
                      placeholder="e.g. Ramesh prefers the second floor, an east-facing flat, car parking and a balcony. He does not want a ground-floor property."
                      className="w-full p-3 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:outline-none leading-relaxed font-sans"
                    />
                  </div>

                  {/* Structured Note Review Fields (Editable) */}
                  {(noteTitle || noteContent) && (
                    <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 animate-in fade-in">
                      <div className="flex items-center justify-between pb-1.5 border-b border-slate-200">
                        <span className="text-[11px] font-black uppercase tracking-wider text-[#7C3AED] flex items-center gap-1">
                          <FileText className="w-3.5 h-3.5" />
                          <span>Review &amp; Edit Before Saving</span>
                        </span>
                        {detectedLanguage && (
                          <span className="text-[10px] font-bold text-[#D4AF37] bg-white px-2 py-0.5 rounded-md border border-[#D4AF37]/30">
                            {detectedLanguage}
                          </span>
                        )}
                      </div>

                      {/* Note Title */}
                      <div className="space-y-1">
                        <label className="text-[10px] font-bold text-[#77718B] uppercase">
                          Note Title
                        </label>
                        <input
                          type="text"
                          value={noteTitle}
                          onChange={(e) => setNoteTitle(e.target.value)}
                          className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs bg-white font-bold text-[#17132E]"
                        />
                      </div>

                      {/* Optional Link to Lead */}
                      <div className="space-y-1">
                        <label className="text-[10px] font-bold text-[#77718B] uppercase flex items-center justify-between">
                          <span>Link to Customer (Optional)</span>
                        </label>
                        <select
                          value={matchedLeadId}
                          onChange={(e) => {
                            const val = e.target.value;
                            setMatchedLeadId(val);
                            const found = leads.find((l) => l.lead_id === val);
                            if (found) setCustomerName(found.customer_name);
                          }}
                          className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs bg-white font-medium"
                        >
                          <option value="">None (General Note)</option>
                          {leads.map((l) => (
                            <option key={l.lead_id} value={l.lead_id}>
                              {l.customer_name} ({l.configuration || l.property_type || 'Lead'})
                            </option>
                          ))}
                        </select>
                      </div>

                      {/* Organized Bullet Requirements */}
                      <div className="space-y-1">
                        <label className="text-[10px] font-bold text-[#77718B] uppercase">
                          Organized Content
                        </label>
                        <textarea
                          rows={4}
                          value={noteContent}
                          onChange={(e) => setNoteContent(e.target.value)}
                          className="w-full p-2.5 rounded-lg border border-slate-200 text-xs bg-white font-medium whitespace-pre-line leading-relaxed"
                        />
                      </div>

                      {/* Save Button */}
                      <button
                        type="button"
                        onClick={handleSaveToDatabase}
                        disabled={isSaving}
                        className="w-full py-2.5 rounded-xl text-xs font-black text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all flex items-center justify-center gap-2"
                      >
                        <Save className="w-4 h-4 text-[#17132E]" />
                        <span>{isSaving ? 'Saving to MongoDB...' : 'Save Note Permanently'}</span>
                      </button>
                    </div>
                  )}

                  {/* Reset action */}
                  {transcript && !saveSuccess && (
                    <div className="flex justify-end pt-1">
                      <button
                        type="button"
                        onClick={handleReset}
                        className="text-[11px] font-bold text-[#77718B] hover:text-[#17132E] flex items-center gap-1"
                      >
                        <RotateCcw className="w-3 h-3" />
                        <span>Clear Note</span>
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
