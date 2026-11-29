import { useState, useEffect } from 'react';
import { Activity, Clock, CheckCircle2, Mic, Trash2, AlertCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getActivities, deleteActivity } from '../api/client';

export default function Activities() {
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [deleteConfirmId, setDeleteConfirmId] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [actionMessage, setActionMessage] = useState('');

  const loadActivities = () => {
    getActivities(50)
      .then((data) => {
        setActivities(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error('Failed to load activities:', err);
        setLoading(false);
      });
  };

  useEffect(() => {
    loadActivities();
  }, []);

  const handleDelete = async (id) => {
    try {
      setIsDeleting(true);
      await deleteActivity(id);
      setDeleteConfirmId(null);
      setActionMessage('Activity removed from history.');
      loadActivities();
      setTimeout(() => setActionMessage(''), 3000);
    } catch (err) {
      console.error('Failed to delete activity:', err);
      alert('Unable to delete activity. Please check connection.');
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto animate-in fade-in duration-300">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-[#D4AF37]/20">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#17132E]">
              Activities
            </h1>
            <span className="w-2.5 h-2.5 rounded-full bg-[#D4AF37]" />
          </div>
        </div>
      </div>

      {/* Action Notification */}
      {actionMessage && (
        <div className="rounded-2xl bg-emerald-50 border border-emerald-300 p-3.5 flex items-center gap-2 text-xs font-bold text-emerald-900 shadow-sm animate-in fade-in">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{actionMessage}</span>
        </div>
      )}

      {/* Activity Timeline Card */}
      <div className="bg-white rounded-3xl border border-slate-200/90 p-6 sm:p-8 shadow-luxury space-y-6">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-[#7C3AED]" />
            <h3 className="text-sm font-extrabold text-[#17132E]">Audit Trail Timeline</h3>
          </div>
          <span className="text-xs font-bold text-[#7C3AED]">
            {activities.length} Recorded Events
          </span>
        </div>

        {loading ? (
          <p className="text-xs text-[#77718B] py-16 text-center">Loading audit log...</p>
        ) : activities.length === 0 ? (
          <div className="py-20 px-4 text-center space-y-4">
            <div className="w-16 h-16 rounded-full bg-[#EAE2FF] text-[#7C3AED] flex items-center justify-center mx-auto shadow-inner">
              <Activity className="w-8 h-8" />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-extrabold text-[#17132E]">No activity recorded yet</h3>
              <p className="text-xs text-[#77718B] max-w-sm mx-auto leading-relaxed">
                Every voice dictation, lead creation, and status transition will be securely logged here in your personal audit trail.
              </p>
            </div>
            <div className="pt-2 flex items-center justify-center gap-3">
              <Link
                to="/voice"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all"
              >
                <Mic className="w-4 h-4 text-[#17132E]" />
                <span>Dictate First Note</span>
              </Link>
            </div>
          </div>
        ) : (
          <div className="relative border-l-2 border-[#7C3AED]/30 ml-4 sm:ml-5 space-y-6 py-2">
            {activities.map((act) => (
              <div key={act.activity_id} className="relative pl-6 sm:pl-7 group">
                {/* Node icon with gold accent */}
                <div className="absolute -left-[17px] top-1 w-8 h-8 rounded-full bg-[#17132E] border-2 border-[#D4AF37] flex items-center justify-center text-[#F2D78B] shadow-sm shadow-[#D4AF37]/30 group-hover:scale-110 transition-transform">
                  <CheckCircle2 className="w-4 h-4 text-[#D4AF37]" />
                </div>

                <div className="space-y-2 min-w-0 bg-[#FAF9F6] p-4 sm:p-5 rounded-2xl border border-slate-200/80 hover:border-[#D4AF37]/40 transition-all">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-extrabold text-sm text-[#17132E]">{act.action}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-black uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-[#7C3AED]/15 text-[#7C3AED] border border-[#7C3AED]/30">
                        {act.intent}
                      </span>
                      <button
                        type="button"
                        onClick={() => setDeleteConfirmId(act.activity_id)}
                        title="Remove activity from history"
                        className="p-1 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors opacity-75 group-hover:opacity-100"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 text-xs text-[#77718B]">
                    <span className="flex items-center gap-1 font-medium">
                      <Clock className="w-3.5 h-3.5 text-[#D4AF37]" />
                      <span>{act.created_at ? act.created_at.replace('T', ' at ').substring(0, 19) : ''}</span>
                    </span>
                    {act.customer_name && (
                      <span className="font-bold text-[#17132E]">
                        • Prospect: {act.customer_name} {act.lead_id ? `(${act.lead_id})` : ''}
                      </span>
                    )}
                  </div>

                  {act.transcript && (
                    <p className="text-xs text-[#171717] bg-white p-3 rounded-xl border border-slate-200/70 italic break-words leading-relaxed">
                      "{act.transcript}"
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Delete Confirmation Modal */}
      {deleteConfirmId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in duration-200">
          <div className="bg-white rounded-3xl border border-[#D4AF37]/30 p-6 max-w-sm w-full space-y-4 shadow-2xl animate-in zoom-in-95 duration-200 text-center">
            <div className="w-12 h-12 rounded-2xl bg-rose-50 border border-rose-200 flex items-center justify-center mx-auto text-rose-600">
              <AlertCircle className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-bold text-[#17132E]">Remove Activity Entry?</h3>
              <p className="text-xs text-[#77718B] leading-relaxed">
                This will hide this entry from your audit trail. Associated customer leads and follow-up records will remain unaffected.
              </p>
            </div>
            <div className="flex items-center justify-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => setDeleteConfirmId(null)}
                className="px-4 py-2 rounded-xl text-xs font-bold text-[#77718B] hover:bg-slate-100 transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleDelete(deleteConfirmId)}
                disabled={isDeleting}
                className="px-5 py-2 rounded-xl text-xs font-extrabold text-white bg-rose-600 hover:bg-rose-700 shadow-sm transition-all active:scale-95"
              >
                {isDeleting ? 'Removing...' : 'Yes, Remove'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
