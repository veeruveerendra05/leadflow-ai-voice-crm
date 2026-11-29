import { useState, useEffect } from 'react';
import { 
  CalendarClock, 
  PhoneCall, 
  CheckCircle2, 
  Clock, 
  Plus, 
  Trash2, 
  X, 
  Check,
  Mic
} from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { getFollowups, createFollowup, markFollowupComplete, deleteFollowup } from '../api/client';

export default function FollowUps() {
  const [searchParams, setSearchParams] = useSearchParams();
  const filterType = searchParams.get('filter') || 'all';

  const [followUps, setFollowUps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [actionSuccess, setActionSuccess] = useState('');

  const [formData, setFormData] = useState({
    customer_name: '',
    phone: '',
    scheduled_at: '',
    notes: '',
    priority: 'high',
  });

  const loadFollowups = async (currentFilter = filterType) => {
    try {
      const params = {};
      if (currentFilter !== 'all') {
        params.filter_type = currentFilter;
      }
      const data = await getFollowups(params);
      setFollowUps(data);
    } catch (err) {
      console.error('Failed to fetch followups:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let ignore = false;
    const fetchInitial = async () => {
      setLoading(true);
      try {
        const params = {};
        if (filterType !== 'all') params.filter_type = filterType;
        const data = await getFollowups(params);
        if (!ignore) setFollowUps(data);
      } catch (err) {
        console.error('Failed to load followups:', err);
      } finally {
        if (!ignore) setLoading(false);
      }
    };

    fetchInitial();

    const handleUpdate = () => {
      const params = {};
      if (filterType !== 'all') params.filter_type = filterType;
      getFollowups(params).then((data) => {
        if (!ignore) setFollowUps(data);
      }).catch(console.error);
    };

    window.addEventListener('crm-data-updated', handleUpdate);
    return () => {
      ignore = true;
      window.removeEventListener('crm-data-updated', handleUpdate);
    };
  }, [filterType]);

  const handleTabChange = (tabId) => {
    setSearchParams(tabId === 'all' ? {} : { filter: tabId });
  };

  const handleToggleComplete = async (fupId, name) => {
    try {
      await markFollowupComplete(fupId);
      setActionSuccess(`Follow-up with ${name} marked as completed`);
      setTimeout(() => setActionSuccess(''), 3000);
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
      await loadFollowups(filterType);
    } catch (err) {
      console.error('Failed to complete followup:', err);
    }
  };

  const handleDeleteFollowup = async (fupId) => {
    if (!window.confirm('Delete this scheduled follow-up reminder?')) return;
    try {
      await deleteFollowup(fupId);
      setActionSuccess('Follow-up deleted');
      setTimeout(() => setActionSuccess(''), 3000);
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
      await loadFollowups(filterType);
    } catch (err) {
      console.error('Failed to delete followup:', err);
    }
  };

  const handleCreateFollowup = async (e) => {
    e.preventDefault();
    if (!formData.customer_name.trim() || !formData.scheduled_at) return;

    try {
      setFormSubmitting(true);
      await createFollowup(formData);
      setIsModalOpen(false);
      setFormData({
        customer_name: '',
        phone: '',
        scheduled_at: '',
        notes: '',
        priority: 'high',
      });
      setActionSuccess('Follow-up reminder scheduled in database');
      setTimeout(() => setActionSuccess(''), 3000);
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
      await loadFollowups(filterType);
    } catch (err) {
      console.error('Failed to schedule followup:', err);
      alert('Error saving follow-up reminder.');
    } finally {
      setFormSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-[#D4AF37]/20">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#17132E]">
              Follow-ups
            </h1>
            <span className="w-2.5 h-2.5 rounded-full bg-[#D4AF37]" />
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setIsModalOpen(true)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
          >
            <Plus className="w-4 h-4 text-[#17132E]" />
            <span>Schedule Reminder</span>
          </button>
        </div>
      </div>

      {actionSuccess && (
        <div className="bg-[#17132E] border border-[#D4AF37]/40 text-[#F2D78B] text-xs px-5 py-3 rounded-2xl font-bold flex items-center gap-2.5 shadow-md">
          <CheckCircle2 className="w-4 h-4 text-[#D4AF37] shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-3 overflow-x-auto text-xs font-semibold">
        {[
          { id: 'all', label: 'All Follow-ups' },
          { id: 'pending', label: 'Pending Actions' },
          { id: 'today', label: "Today's Tasks" },
          { id: 'upcoming', label: 'Upcoming Calendar' },
          { id: 'overdue', label: 'Overdue' },
          { id: 'completed', label: 'Completed' },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => handleTabChange(tab.id)}
            className={`px-4 py-2 rounded-xl transition-all ${
              filterType === tab.id
                ? 'bg-[#17132E] text-[#F2D78B] border border-[#D4AF37]/40 shadow-xs'
                : 'text-[#77718B] hover:text-[#17132E] hover:bg-slate-100'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Follow-up Cards */}
      <div className="space-y-4">
        {loading ? (
          <p className="text-xs text-[#77718B] py-16 text-center">Loading scheduled tasks...</p>
        ) : followUps.length === 0 ? (
          <div className="py-20 px-4 text-center space-y-4 bg-white rounded-3xl border border-slate-200/90 shadow-luxury">
            <div className="w-16 h-16 rounded-full bg-[#EAE2FF] text-[#7C3AED] flex items-center justify-center mx-auto shadow-inner">
              <CalendarClock className="w-8 h-8" />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-extrabold text-[#17132E]">No scheduled follow-ups in this view</h3>
              <p className="text-xs text-[#77718B] max-w-sm mx-auto leading-relaxed">
                Dictate a reminder like: <em>"Schedule site visit with Ramesh Garu on Sunday at 10 AM"</em>.
              </p>
            </div>
            <div className="pt-2 flex items-center justify-center gap-3">
              <Link
                to="/voice"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all"
              >
                <Mic className="w-4 h-4 text-[#17132E]" />
                <span>Dictate Follow-up</span>
              </Link>
            </div>
          </div>
        ) : (
          followUps.map((item) => (
            <div
              key={item.followup_id}
              className={`bg-white rounded-3xl border p-5 sm:p-6 transition-all shadow-luxury hover:border-[#D4AF37]/40 ${
                item.status === 'COMPLETED' ? 'border-slate-200 opacity-60 bg-slate-50/50' : 'border-slate-200/90'
              }`}
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-2 min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-extrabold text-base text-[#17132E]">
                      {item.customer_name}
                    </span>
                    <span className={`text-[10px] font-black px-2.5 py-0.5 rounded-full uppercase tracking-wider ${
                      item.priority === 'high'
                        ? 'bg-rose-50 text-rose-700 border border-rose-200'
                        : item.priority === 'medium'
                        ? 'bg-[#D4AF37]/15 text-[#91671A] border border-[#D4AF37]/30'
                        : 'bg-slate-100 text-slate-700 border border-slate-200'
                    }`}>
                      {item.priority} Priority
                    </span>
                    {item.status === 'COMPLETED' && (
                      <span className="text-[10px] bg-emerald-50 text-emerald-700 border border-emerald-300 font-bold px-2 py-0.5 rounded-full">
                        Completed
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-[#77718B]">
                    <span className="flex items-center gap-1.5 font-bold text-[#17132E]">
                      <Clock className="w-4 h-4 text-[#D4AF37]" />
                      <span>{item.scheduled_at ? item.scheduled_at.replace('T', ' at ').substring(0, 19) : 'Date Pending'}</span>
                    </span>
                    {item.phone && (
                      <span className="flex items-center gap-1.5 font-medium">
                        <PhoneCall className="w-3.5 h-3.5 text-[#7C3AED]" />
                        <span>{item.phone}</span>
                      </span>
                    )}
                  </div>

                  {item.notes && (
                    <p className="text-xs text-[#77718B] bg-[#FAF9F6] p-3 rounded-2xl border border-slate-200/80 italic leading-relaxed">
                      "{item.notes}"
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2 self-start sm:self-center shrink-0">
                  {item.status !== 'COMPLETED' && (
                    <button
                      type="button"
                      onClick={() => handleToggleComplete(item.followup_id, item.customer_name)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-95"
                    >
                      <Check className="w-4 h-4 text-[#17132E]" />
                      <span>Mark Done</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => handleDeleteFollowup(item.followup_id)}
                    className="p-2 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-all border border-transparent hover:border-rose-200"
                    title="Delete Reminder"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Luxury Schedule Reminder Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#17132E]/60 backdrop-blur-sm animate-in fade-in">
          <div className="bg-white rounded-3xl border border-[#D4AF37]/30 max-w-lg w-full p-6 sm:p-8 shadow-2xl space-y-6 relative">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div className="flex items-center gap-2.5">
                <div className="p-2.5 rounded-2xl bg-[#17132E] text-[#F2D78B]">
                  <CalendarClock className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-extrabold text-[#17132E]">Schedule Client Follow-up</h3>
                  <p className="text-xs text-[#77718B]">Stored in your private calendar with IST timezone support</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="p-2 rounded-xl text-slate-400 hover:text-[#17132E] hover:bg-slate-100 transition-all"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateFollowup} className="space-y-4">
              <div className="space-y-1">
                <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                  Client / Customer Name *
                </label>
                <input
                  type="text"
                  required
                  value={formData.customer_name}
                  onChange={(e) => setFormData({ ...formData, customer_name: e.target.value })}
                  placeholder="e.g. Ramesh Garu"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                    Phone Number
                  </label>
                  <input
                    type="text"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    placeholder="+91 98480 12345"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                    Priority
                  </label>
                  <select
                    value={formData.priority}
                    onChange={(e) => setFormData({ ...formData, priority: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs font-bold text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                  >
                    <option value="high">High Priority</option>
                    <option value="medium">Medium Priority</option>
                    <option value="low">Low Priority</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                  Scheduled Date & Time (IST) *
                </label>
                <input
                  type="datetime-local"
                  required
                  value={formData.scheduled_at}
                  onChange={(e) => setFormData({ ...formData, scheduled_at: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                />
              </div>

              <div className="space-y-1">
                <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                  Follow-up Notes & Purpose
                </label>
                <textarea
                  rows={3}
                  value={formData.notes}
                  onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                  placeholder="Confirm 3BHK flat site visit, discuss price margin, bring floor plan brochure..."
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                />
              </div>

              <div className="pt-3 flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2.5 rounded-xl text-xs font-bold text-[#77718B] hover:text-[#17132E] hover:bg-slate-100 transition-all"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={formSubmitting}
                  className="px-6 py-2.5 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
                >
                  {formSubmitting ? 'Scheduling...' : 'Save Reminder'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
