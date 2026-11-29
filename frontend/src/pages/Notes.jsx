import { useState, useEffect, useRef, useCallback } from 'react';
import { 
  FileText, 
  Plus, 
  Search, 
  Trash2, 
  Edit3, 
  X, 
  Mic, 
  MicOff, 
  Clock, 
  User, 
  AlertCircle,
  Sparkles,
  CheckCircle2,
  ChevronRight
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { getNotes, createNote, updateNote, deleteNote, processVoiceNote, getLeads } from '../api/client';

export default function Notes() {
  const [notes, setNotes] = useState([]);
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  // Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingNote, setEditingNote] = useState(null);
  const [deleteConfirmId, setDeleteConfirmId] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [isProcessingAI, setIsProcessingAI] = useState(false);

  // Form State
  const [formData, setFormData] = useState({
    title: '',
    customer_name: '',
    lead_id: '',
    processed_content: '',
    original_transcript: '',
    detected_language: 'English',
  });

  // Voice recording state in modal
  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef(null);
  const isListeningRef = useRef(false);
  const committedTextRef = useRef('');
  const sessionFinalTextRef = useRef('');

  const fetchNotesAndLeads = useCallback(async () => {
    setLoading(true);
    setErrorMessage('');
    try {
      const notesData = await getNotes({ search: searchQuery.trim() || undefined });
      setNotes(Array.isArray(notesData) ? notesData : []);
      setErrorMessage('');
    } catch (err) {
      console.error('Failed to load notes:', err);
      setErrorMessage('Unable to retrieve notes from database.');
    } finally {
      setLoading(false);
    }

    try {
      const leadsData = await getLeads({ limit: 100 });
      setLeads(Array.isArray(leadsData) ? leadsData : []);
    } catch (leadErr) {
      console.warn('Non-fatal: Could not load leads list for dropdown:', leadErr);
    }
  }, [searchQuery]);

  useEffect(() => {
    let ignore = false;
    const load = async () => {
      try {
        const notesData = await getNotes({ search: searchQuery.trim() || undefined });
        if (!ignore) {
          setNotes(Array.isArray(notesData) ? notesData : []);
          setErrorMessage('');
        }
      } catch (err) {
        if (!ignore) {
          console.error('Failed to load notes:', err);
          setErrorMessage('Unable to retrieve notes from database.');
        }
      } finally {
        if (!ignore) setLoading(false);
      }

      try {
        const leadsData = await getLeads({ limit: 100 });
        if (!ignore) setLeads(Array.isArray(leadsData) ? leadsData : []);
      } catch (leadErr) {
        console.warn('Non-fatal: Could not load leads list:', leadErr);
      }
    };

    load();
    const handleUpdate = () => {
      load();
    };
    window.addEventListener('crm-data-updated', handleUpdate);
    return () => {
      ignore = true;
      window.removeEventListener('crm-data-updated', handleUpdate);
    };
  }, [searchQuery]);

  // Speech recognition setup with accumulated dictation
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

        setFormData((prev) => ({
          ...prev,
          original_transcript: display
        }));
      };

      recognition.onerror = (e) => {
        console.warn('Speech error in notes modal:', e.error);
        if (e.error === 'no-speech' || e.error === 'aborted') {
          return;
        }
        isListeningRef.current = false;
        setIsListening(false);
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

  const toggleListening = () => {
    if (!recognitionRef.current) {
      alert('Browser speech recognition not available. Please type or paste your note.');
      return;
    }
    if (isListeningRef.current) {
      isListeningRef.current = false;
      setIsListening(false);
      try {
        recognitionRef.current.stop();
      } catch (err) {
        console.warn('Stop recognition error:', err);
      }
      const full = [committedTextRef.current, sessionFinalTextRef.current].filter(Boolean).join(' ').trim();
      committedTextRef.current = full;
      sessionFinalTextRef.current = '';
      setFormData((prev) => ({
        ...prev,
        original_transcript: full
      }));
    } else {
      committedTextRef.current = (formData.original_transcript || '').trim();
      sessionFinalTextRef.current = '';
      isListeningRef.current = true;
      setIsListening(true);
      try {
        recognitionRef.current.start();
      } catch (err) {
        console.error('Failed to start speech in note:', err);
      }
    }
  };

  // Process dictated transcript into title + bullet points
  const handleProcessDictation = async () => {
    if (!formData.original_transcript.trim()) return;
    try {
      setIsProcessingAI(true);
      const res = await processVoiceNote(formData.original_transcript);
      setFormData((prev) => ({
        ...prev,
        title: prev.title.trim() ? prev.title : res.title,
        processed_content: res.processed_content,
        customer_name: prev.customer_name || res.customer_name || '',
        lead_id: prev.lead_id || res.lead_id || '',
        detected_language: res.detected_language || 'English'
      }));
      setActionSuccess('Dictated text organized into structured requirements.');
      setTimeout(() => setActionSuccess(''), 4000);
    } catch (err) {
      console.error('Note AI processing error:', err);
      // Fallback: format lines
      if (!formData.processed_content) {
        setFormData((prev) => ({
          ...prev,
          processed_content: prev.original_transcript
        }));
      }
    } finally {
      setIsProcessingAI(false);
    }
  };

  const handleOpenCreateModal = () => {
    setEditingNote(null);
    setFormData({
      title: '',
      customer_name: '',
      lead_id: '',
      processed_content: '',
      original_transcript: '',
      detected_language: 'English',
    });
    setIsModalOpen(true);
  };

  const handleOpenEditModal = (note) => {
    setEditingNote(note);
    setFormData({
      title: note.title,
      customer_name: note.customer_name || '',
      lead_id: note.lead_id || '',
      processed_content: note.processed_content,
      original_transcript: note.original_transcript || '',
      detected_language: note.detected_language || 'English',
    });
    setIsModalOpen(true);
  };

  const handleCustomerSelect = (e) => {
    const selectedLeadId = e.target.value;
    if (!selectedLeadId) {
      setFormData((prev) => ({ ...prev, lead_id: '', customer_name: '' }));
      return;
    }
    const selectedLead = leads.find((l) => l.lead_id === selectedLeadId);
    if (selectedLead) {
      setFormData((prev) => ({
        ...prev,
        lead_id: selectedLead.lead_id,
        customer_name: selectedLead.customer_name,
        title: prev.title.trim() ? prev.title : `${selectedLead.customer_name} — Additional Requirements`
      }));
    }
  };

  const handleSaveNote = async (e) => {
    e.preventDefault();
    if (!formData.title.trim() || !formData.processed_content.trim()) {
      alert('Please provide both a note title and content.');
      return;
    }

    try {
      setSubmitting(true);
      if (editingNote) {
        await updateNote(editingNote.note_id, {
          title: formData.title.trim(),
          processed_content: formData.processed_content.trim(),
          original_transcript: formData.original_transcript.trim() || undefined,
          customer_name: formData.customer_name || undefined,
          lead_id: formData.lead_id || undefined,
        });
        setActionSuccess('Note updated successfully.');
      } else {
        await createNote({
          title: formData.title.trim(),
          processed_content: formData.processed_content.trim(),
          original_transcript: formData.original_transcript.trim() || undefined,
          customer_name: formData.customer_name || undefined,
          lead_id: formData.lead_id || undefined,
          detected_language: formData.detected_language || 'English',
        });
        setActionSuccess('Note saved successfully to database.');
      }

      setIsModalOpen(false);
      fetchNotesAndLeads();
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
      setTimeout(() => setActionSuccess(''), 4000);
    } catch (err) {
      console.error('Failed to save note:', err);
      alert('Failed to save note. Please check connection.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteNote = async (noteId) => {
    try {
      await deleteNote(noteId);
      setDeleteConfirmId(null);
      fetchNotesAndLeads();
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
      setActionSuccess('Note deleted.');
      setTimeout(() => setActionSuccess(''), 3000);
    } catch (err) {
      console.error('Failed to delete note:', err);
      alert('Failed to delete note.');
    }
  };

  const formatDate = (isoStr) => {
    if (!isoStr) return '';
    try {
      const d = new Date(isoStr);
      return d.toLocaleDateString('en-IN', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return isoStr;
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-[#D4AF37]/20">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#17132E]">
              Customer Notes
            </h1>
            <span className="w-2.5 h-2.5 rounded-full bg-[#D4AF37] shadow-[0_0_8px_#D4AF37]" />
          </div>
        </div>

        <button
          type="button"
          onClick={handleOpenCreateModal}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
        >
          <Plus className="w-4 h-4 text-[#17132E]" />
          <span>Add Note</span>
        </button>
      </div>

      {/* Success Banner */}
      {actionSuccess && (
        <div className="rounded-2xl bg-emerald-50 border border-emerald-300 p-3.5 flex items-center gap-2 text-xs font-bold text-emerald-900 shadow-sm animate-in fade-in">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {/* Search Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-3 shadow-luxury flex items-center gap-2.5">
        <Search className="w-4 h-4 text-[#77718B] shrink-0 ml-1.5" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search notes by customer, requirement, floor preference, or keywords..."
          className="w-full text-xs sm:text-sm text-[#171717] bg-transparent focus:outline-none placeholder-[#77718B]/70 font-medium"
        />
        {searchQuery && (
          <button
            type="button"
            onClick={() => setSearchQuery('')}
            className="p-1 rounded-lg hover:bg-slate-100 text-[#77718B]"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Notes State Handling: Loading, Database Error with Retry, Empty State, or Grid */}
      {loading ? (
        <div className="text-center py-16">
          <div className="w-10 h-10 border-3 border-[#7C3AED] border-t-[#D4AF37] rounded-full animate-spin mx-auto mb-3" />
          <p className="text-xs font-bold text-[#77718B] uppercase tracking-wider">Loading Notes...</p>
        </div>
      ) : errorMessage ? (
        /* Database Error State with Retry */
        <div className="bg-white rounded-3xl border border-amber-300 p-8 sm:p-12 text-center shadow-luxury max-w-xl mx-auto my-8 space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-amber-50 border border-amber-300 flex items-center justify-center mx-auto text-amber-600">
            <AlertCircle className="w-7 h-7" />
          </div>
          <div>
            <h3 className="text-base sm:text-lg font-black text-[#17132E]">Database Connection Issue</h3>
            <p className="text-xs sm:text-sm text-[#77718B] mt-1 max-w-sm mx-auto font-medium">
              {errorMessage}
            </p>
          </div>
          <button
            type="button"
            onClick={fetchNotesAndLeads}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all"
          >
            <span>Retry Connection</span>
          </button>
        </div>
      ) : notes.length === 0 ? (
        /* Professional Empty State - Only shown when DB confirmed zero notes */
        <div className="bg-white rounded-3xl border border-slate-200/90 p-12 text-center shadow-luxury max-w-xl mx-auto my-8 space-y-4">
          <div className="w-16 h-16 rounded-2xl bg-[#7C3AED]/10 border border-[#D4AF37]/30 flex items-center justify-center mx-auto text-[#7C3AED]">
            <FileText className="w-8 h-8 text-[#7C3AED]" />
          </div>
          <div>
            <h3 className="text-base sm:text-lg font-black text-[#17132E]">No Customer Notes Yet</h3>
            <p className="text-xs sm:text-sm text-[#77718B] mt-1 max-w-sm mx-auto font-medium">
              Record special property preferences, east-facing requests, parking, or site visit feedback without creating new leads.
            </p>
          </div>
          <button
            type="button"
            onClick={handleOpenCreateModal}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic shadow-gold-button transition-all"
          >
            <Plus className="w-4 h-4 text-[#17132E]" />
            <span>Create Your First Note</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {notes.map((note) => (
            <div
              key={note.note_id}
              className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-luxury flex flex-col justify-between hover:shadow-xl hover:border-[#D4AF37]/50 transition-all group"
            >
              <div className="space-y-3">
                {/* Header row: Customer badge & Actions */}
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {note.customer_name ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#7C3AED]/10 border border-[#7C3AED]/20 text-[11px] font-bold text-[#7C3AED]">
                        <User className="w-3 h-3" />
                        <span>{note.customer_name}</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 text-[11px] font-semibold text-[#77718B]">
                        General Note
                      </span>
                    )}
                    {note.detected_language && note.detected_language !== 'English' && (
                      <span className="px-2 py-0.5 rounded-md bg-[#FAF9F6] border border-[#D4AF37]/30 text-[10px] font-bold text-[#D4AF37]">
                        {note.detected_language}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1 opacity-80 group-hover:opacity-100 transition-opacity">
                    <button
                      type="button"
                      onClick={() => handleOpenEditModal(note)}
                      title="Edit Note"
                      className="p-1.5 rounded-lg text-[#77718B] hover:text-[#7C3AED] hover:bg-slate-100 transition-colors"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteConfirmId(note.note_id)}
                      title="Delete Note"
                      className="p-1.5 rounded-lg text-[#77718B] hover:text-rose-600 hover:bg-rose-50 transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Title */}
                <h3 className="text-sm font-extrabold text-[#17132E] leading-snug">
                  {note.title}
                </h3>

                {/* Formatted Content */}
                <div className="text-xs text-[#171717] bg-[#FAF9F6] border border-slate-100 rounded-xl p-3 font-medium whitespace-pre-line leading-relaxed">
                  {note.processed_content}
                </div>

                {/* Original Transcript if available */}
                {note.original_transcript && note.original_transcript !== note.processed_content && (
                  <details className="text-[11px] text-[#77718B]">
                    <summary className="cursor-pointer font-semibold hover:text-[#7C3AED]">
                      View spoken transcript
                    </summary>
                    <p className="mt-1 p-2 rounded-lg bg-slate-50 italic border border-slate-100 text-slate-600">
                      &quot;{note.original_transcript}&quot;
                    </p>
                  </details>
                )}
              </div>

              {/* Footer info: Date & Linked Lead */}
              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-[#77718B]">
                <div className="flex items-center gap-1 font-medium">
                  <Clock className="w-3 h-3 text-[#D4AF37]" />
                  <span>{formatDate(note.created_at)}</span>
                </div>
                {note.lead_id && (
                  <Link
                    to="/leads"
                    className="text-[10px] font-bold text-[#7C3AED] hover:underline flex items-center gap-0.5"
                  >
                    <span>Lead File</span>
                    <ChevronRight className="w-3 h-3" />
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteConfirmId && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in">
          <div className="bg-white rounded-3xl border border-slate-200 p-6 max-w-sm w-full shadow-2xl space-y-4">
            <h4 className="text-base font-extrabold text-[#17132E]">Delete Note?</h4>
            <p className="text-xs text-[#77718B] font-medium leading-relaxed">
              Are you sure you want to delete this note? This action will permanently remove it from MongoDB.
            </p>
            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setDeleteConfirmId(null)}
                className="px-4 py-2 rounded-xl text-xs font-bold text-[#77718B] hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleDeleteNote(deleteConfirmId)}
                className="px-4 py-2 rounded-xl text-xs font-extrabold text-white bg-rose-600 hover:bg-rose-700 shadow-sm"
              >
                Delete Note
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Create / Edit Note Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto animate-in fade-in">
          <div className="bg-white rounded-3xl border border-[#D4AF37]/30 p-6 sm:p-8 max-w-lg w-full shadow-2xl space-y-5 my-8">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-[#7C3AED]" />
                <h3 className="text-base sm:text-lg font-black text-[#17132E]">
                  {editingNote ? 'Edit Customer Note' : 'Create Customer Note'}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSaveNote} className="space-y-4">
              {/* Optional Voice Dictation Bar in Modal */}
              <div className="p-3.5 rounded-2xl bg-[#FAF9F6] border border-[#D4AF37]/30 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={toggleListening}
                    className={`p-2.5 rounded-xl transition-all ${
                      isListening
                        ? 'bg-rose-500 text-white animate-pulse shadow-sm shadow-rose-500/50'
                        : 'bg-[#17132E] text-[#F2D78B] hover:bg-[#7C3AED]'
                    }`}
                    title={isListening ? 'Stop voice recording' : 'Dictate note by voice'}
                  >
                    {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                  </button>
                  <div>
                    <p className="text-[11px] font-bold text-[#17132E]">
                      {isListening ? 'Listening live...' : 'Dictate by Voice'}
                    </p>
                    <p className="text-[10px] text-[#77718B]">
                      Browser speech or Wispr Flow supported
                    </p>
                  </div>
                </div>

                {formData.original_transcript && (
                  <button
                    type="button"
                    onClick={handleProcessDictation}
                    disabled={isProcessingAI}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold bg-gold-metallic text-[#17132E] shadow-xs active:scale-95"
                  >
                    <Sparkles className="w-3.5 h-3.5 text-[#17132E]" />
                    <span>{isProcessingAI ? 'Organizing...' : 'Format with AI'}</span>
                  </button>
                )}
              </div>

              {/* Dictated text box if present */}
              {formData.original_transcript && (
                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-[#77718B] uppercase tracking-wider">
                    Spoken Transcript
                  </label>
                  <textarea
                    rows={2}
                    value={formData.original_transcript}
                    onChange={(e) => setFormData({ ...formData, original_transcript: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 text-xs bg-slate-50 focus:bg-white focus:outline-none"
                    placeholder="Verbatim transcript"
                  />
                </div>
              )}

              {/* Note Title */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                  Note Title *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Ramesh — Additional Property Requirements"
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:outline-none font-medium"
                />
              </div>

              {/* Link to Customer */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-[#17132E] uppercase tracking-wider flex items-center justify-between">
                  <span>Associated Customer (Optional)</span>
                  <span className="text-[10px] text-[#77718B] font-normal">Select from your leads</span>
                </label>
                <select
                  value={formData.lead_id}
                  onChange={handleCustomerSelect}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:outline-none font-medium"
                >
                  <option value="">None (General Note)</option>
                  {leads.map((l) => (
                    <option key={l.lead_id} value={l.lead_id}>
                      {l.customer_name} ({l.configuration || l.property_type || 'Lead'})
                    </option>
                  ))}
                </select>
              </div>

              {/* Processed Content / Requirements */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                  Organized Content &amp; Requirements *
                </label>
                <textarea
                  rows={5}
                  required
                  placeholder="- Second-floor preference&#10;- East-facing flat&#10;- Car parking required&#10;- Balcony required&#10;- Avoid ground-floor properties"
                  value={formData.processed_content}
                  onChange={(e) => setFormData({ ...formData, processed_content: e.target.value })}
                  className="w-full p-3.5 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:outline-none font-medium leading-relaxed"
                />
              </div>

              {/* Action Buttons */}
              <div className="flex items-center justify-end gap-2.5 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2.5 rounded-xl text-xs font-bold text-[#77718B] hover:bg-slate-100 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-6 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all"
                >
                  {submitting ? 'Saving...' : editingNote ? 'Update Note' : 'Save Note to Database'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
