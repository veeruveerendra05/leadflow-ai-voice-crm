import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { 
  Users, 
  Mic, 
  CalendarClock, 
  MapPin, 
  Building2, 
  CheckCircle2, 
  Clock, 
  AlertCircle,
  TrendingUp,
  ChevronRight,
  ArrowUpRight
} from 'lucide-react';
import { getAnalytics, markFollowupComplete } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function Dashboard() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const { user } = useAuth();

  const fetchDashboardData = () => {
    getAnalytics()
      .then((data) => {
        setAnalytics(data);
        setErrorMessage('');
        setLoading(false);
      })
      .catch((err) => {
        console.error('Failed to load dashboard analytics:', err);
        setErrorMessage('Unable to connect to database or fetch CRM statistics.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchDashboardData();
    const handleUpdate = () => fetchDashboardData();
    window.addEventListener('crm-data-updated', handleUpdate);
    return () => window.removeEventListener('crm-data-updated', handleUpdate);
  }, []);

  const handleToggleTask = async (taskId) => {
    try {
      await markFollowupComplete(taskId);
      fetchDashboardData();
      window.dispatchEvent(new CustomEvent('crm-data-updated'));
    } catch (err) {
      console.error('Failed to complete task:', err);
    }
  };

  const statusDistribution = analytics?.lead_status_distribution || {};
  const totalLeadsCount = analytics?.total_leads || 0;
  const totalFollowupsCount = analytics?.total_followups ?? ((analytics?.completed_followups || 0) + (analytics?.pending_followups || analytics?.upcoming_followups || 0));
  const completedFollowupsCount = analytics?.completed_followups || 0;
  const pendingFollowupsCount = analytics?.pending_followups ?? analytics?.upcoming_followups ?? 0;

  const pipelineStages = [
    { key: 'NEW', label: 'New Inquiries', color: 'bg-[#B49AFF]' },
    { key: 'WARM', label: 'Under Negotiation', color: 'bg-[#7C3AED]' },
    { key: 'CONTACTED', label: 'Site Visits', color: 'bg-[#F2D78B]' },
    { key: 'CLOSED_WON', label: 'Deals Closed', color: 'bg-emerald-500' },
  ];

  // 4 Top Clickable Summary Cards
  const topSummaryCards = [
    { 
      title: 'Total Leads', 
      value: loading ? '...' : totalLeadsCount, 
      subtext: 'All active database records', 
      to: '/leads',
      icon: Users, 
      accentColor: 'text-[#7C3AED]',
      accentBg: 'bg-[#7C3AED]/10',
      borderAccent: 'border-l-4 border-l-[#7C3AED] hover:border-[#7C3AED]'
    },
    { 
      title: 'Total Follow-ups', 
      value: loading ? '...' : totalFollowupsCount, 
      subtext: 'All scheduled follow-ups', 
      to: '/follow-ups',
      icon: CalendarClock, 
      accentColor: 'text-[#D4AF37]',
      accentBg: 'bg-[#D4AF37]/10',
      borderAccent: 'border-l-4 border-l-[#D4AF37] hover:border-[#D4AF37]'
    },
    { 
      title: 'Completed Follow-ups', 
      value: loading ? '...' : completedFollowupsCount, 
      subtext: 'Finished callbacks & meetings', 
      to: '/follow-ups?filter=completed',
      icon: CheckCircle2, 
      accentColor: 'text-emerald-600',
      accentBg: 'bg-emerald-50',
      borderAccent: 'border-l-4 border-l-emerald-500 hover:border-emerald-500'
    },
    { 
      title: 'Pending Follow-ups', 
      value: loading ? '...' : pendingFollowupsCount, 
      subtext: 'Awaiting broker action', 
      to: '/follow-ups?filter=pending',
      icon: Clock, 
      accentColor: 'text-amber-600',
      accentBg: 'bg-amber-50',
      borderAccent: 'border-l-4 border-l-amber-500 hover:border-amber-500'
    },
  ];

  return (
    <div className="space-y-7 animate-in fade-in duration-300">
      {/* Error Alert Banner */}
      {errorMessage && (
        <div className="rounded-2xl bg-amber-50 border border-amber-300 p-4 flex items-center justify-between text-xs text-amber-900 shadow-sm">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span className="font-medium">{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={fetchDashboardData}
            className="font-bold underline text-amber-800 hover:text-amber-950"
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* Greeting Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-[#D4AF37]/20">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#17132E]">
              Welcome back, {user?.name || 'Field Broker'}
            </h1>
            <span className="w-2.5 h-2.5 rounded-full bg-[#D4AF37] shadow-[0_0_8px_#D4AF37]" />
          </div>
          <p className="text-xs sm:text-sm text-[#77718B] mt-1 font-medium">
            {user?.agency_name ? `${user.agency_name} • ` : ''}Executive Real Estate Pipeline Workspace
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/voice"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
          >
            <Mic className="w-4 h-4 text-[#17132E]" />
            <span>Speak Voice Note</span>
          </Link>
        </div>
      </div>

      {/* 4 Clickable Summary Cards At The Top */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
        {topSummaryCards.map((card, idx) => {
          const Icon = card.icon;
          return (
            <Link 
              key={idx}
              to={card.to}
              className={`group bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/90 shadow-luxury flex flex-col justify-between transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl cursor-pointer ${card.borderAccent}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] sm:text-xs font-bold text-[#77718B] uppercase tracking-wider">
                  {card.title}
                </span>
                <div className="flex items-center gap-1.5">
                  <div className={`p-2 rounded-xl ${card.accentBg} shrink-0`}>
                    <Icon className={`w-4 h-4 ${card.accentColor}`} />
                  </div>
                  <ArrowUpRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-[#D4AF37] transition-colors" />
                </div>
              </div>
              <div className="mt-3">
                <span className="text-2xl sm:text-3xl font-black text-[#17132E] tracking-tight group-hover:text-[#7C3AED] transition-colors">
                  {card.value}
                </span>
                <p className="mt-1 text-[11px] text-[#77718B] font-medium truncate">
                  {card.subtext}
                </p>
              </div>
            </Link>
          );
        })}
      </div>

      {/* Real Sales Pipeline Progression Strip */}
      <div className="bg-white rounded-3xl border border-slate-200/90 p-6 sm:p-7 shadow-luxury space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
          <div>
            <h3 className="text-base font-extrabold text-[#17132E] flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-[#7C3AED]" />
              Real Deal Pipeline Breakdown
            </h3>
            <p className="text-xs text-[#77718B]">Dynamic status distribution from your database records</p>
          </div>
          <span className="text-xs font-bold text-[#7C3AED]">
            {totalLeadsCount} Total Leads Tracked
          </span>
        </div>

        {totalLeadsCount === 0 ? (
          <p className="text-xs text-[#77718B] py-3 text-center">
            Pipeline will populate automatically as you record your first prospect.
          </p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
            {pipelineStages.map((stage) => {
              const count = statusDistribution[stage.key] || 0;
              const pct = totalLeadsCount > 0 ? Math.round((count / totalLeadsCount) * 100) : 0;
              return (
                <div key={stage.key} className="p-3.5 rounded-2xl bg-[#FAF9F6] border border-slate-200/80 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-[#77718B] uppercase tracking-wider">
                      {stage.label}
                    </span>
                    <span className="text-xs font-extrabold text-[#17132E]">{count}</span>
                  </div>
                  <div className="w-full bg-slate-200 h-2 rounded-full overflow-hidden">
                    <div 
                      className={`h-full rounded-full transition-all duration-500 ${stage.color}`}
                      style={{ width: `${Math.max(pct, count > 0 ? 10 : 0)}%` }}
                    />
                  </div>
                  <span className="text-[10px] text-[#77718B] font-semibold">{pct}% of pipeline</span>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Main Grid: Recent Leads & Scheduled Tasks */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 sm:gap-8">
        {/* Left Column: Recent Leads */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white rounded-3xl border border-slate-200/90 p-6 sm:p-7 shadow-luxury space-y-5">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <h3 className="text-base font-extrabold text-[#17132E]">Recent Spoken Leads</h3>
                <p className="text-xs text-[#77718B]">Transcribed on-field conversations and properties</p>
              </div>
              <Link 
                to="/leads" 
                className="text-xs font-bold text-[#7C3AED] hover:text-[#5B21B6] flex items-center gap-1 transition-colors"
              >
                <span>Full Ledger</span> <ChevronRight className="w-4 h-4" />
              </Link>
            </div>

            {loading ? (
              <p className="text-xs text-[#77718B] py-12 text-center">Loading recent leads...</p>
            ) : !analytics || analytics.recent_leads.length === 0 ? (
              <div className="py-12 px-4 text-center space-y-3">
                <div className="w-14 h-14 rounded-full bg-[#EAE2FF] text-[#7C3AED] flex items-center justify-center mx-auto shadow-inner">
                  <Users className="w-7 h-7" />
                </div>
                <h4 className="text-sm font-extrabold text-[#17132E]">No leads in your CRM yet</h4>
                <p className="text-xs text-[#77718B] max-w-sm mx-auto leading-relaxed">
                  Start dictating a voice note from your latest site visit or customer call.
                </p>
                <div className="pt-2">
                  <Link
                    to="/voice"
                    className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all"
                  >
                    <Mic className="w-4 h-4 text-[#17132E]" />
                    <span>Dictate First Lead</span>
                  </Link>
                </div>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {analytics.recent_leads.map((lead) => (
                  <div key={lead.lead_id} className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 group">
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-extrabold text-sm text-[#17132E] group-hover:text-[#7C3AED] transition-colors">
                          {lead.customer_name}
                        </span>
                        <span className={`text-[10px] font-black px-2.5 py-0.5 rounded-full uppercase tracking-wider ${
                          lead.status === 'HOT'
                            ? 'bg-rose-50 text-rose-700 border border-rose-200'
                            : lead.status === 'WARM'
                            ? 'bg-[#D4AF37]/15 text-[#91671A] border border-[#D4AF37]/30'
                            : 'bg-[#7C3AED]/10 text-[#7C3AED] border border-[#7C3AED]/20'
                        }`}>
                          {lead.status}
                        </span>
                        <span className="text-[11px] text-[#77718B]">• {lead.language || 'English'}</span>
                      </div>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#77718B]">
                        <span className="flex items-center gap-1">
                          <MapPin className="w-3.5 h-3.5 text-[#7C3AED]" />
                          <span>{lead.location || 'Local locality'}</span>
                        </span>
                        <span className="flex items-center gap-1 font-bold text-[#17132E]">
                          <Building2 className="w-3.5 h-3.5 text-[#D4AF37]" />
                          <span>{lead.budget_formatted || 'Budget noted'}</span>
                        </span>
                      </div>

                      {lead.requirements && (
                        <p className="text-xs text-[#77718B] italic max-w-xl truncate">
                          "{lead.requirements}"
                        </p>
                      )}
                    </div>

                    <div className="flex items-center gap-2 self-start sm:self-center shrink-0">
                      <span className="text-[11px] font-bold text-[#17132E] bg-[#FAF9F6] border border-slate-200 px-3 py-1.5 rounded-xl">
                        {lead.configuration || lead.property_type}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Scheduled Follow-ups & Agent Tools */}
        <div className="space-y-6">
          {/* Field Agent Tip Box (Exchanged Position) */}
          <div className="rounded-3xl bg-midnight-card border border-[#D4AF37]/30 p-6 text-white space-y-3 shadow-luxury">
            <div className="flex items-center gap-2">
              <div className="p-2 rounded-xl bg-[#7C3AED] text-white">
                <Mic className="w-4 h-4" />
              </div>
              <h4 className="text-xs font-black uppercase tracking-wider text-[#F2D78B]">
                Field Agent Tip
              </h4>
            </div>
            <p className="text-xs text-[#EAE2FF]/85 leading-relaxed">
              Wrap up client calls with voice notes. Dictate: <em>"Client Srinivas called, looking for 3BHK in Gachibowli, budget 1.8 Cr, follow up Friday 3pm"</em>.
            </p>
            <button
              type="button"
              onClick={() => window.dispatchEvent(new CustomEvent('open-voice-note-maker'))}
              className="inline-flex items-center gap-1.5 text-xs font-extrabold text-[#F2D78B] hover:text-white pt-1 transition-colors cursor-pointer"
            >
              <span>Record Note</span> <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Today's Action Tasks (Exchanged Position) */}
          <div className="bg-white rounded-3xl border border-slate-200/90 p-6 sm:p-7 shadow-luxury space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div>
                <h3 className="text-base font-extrabold text-[#17132E]">Today's Action Tasks</h3>
                <p className="text-xs text-[#77718B]">Scheduled callbacks & visits</p>
              </div>
              <Link 
                to="/follow-ups" 
                className="text-xs font-bold text-[#7C3AED] hover:text-[#5B21B6] transition-colors"
              >
                View all
              </Link>
            </div>

            {loading ? (
              <p className="text-xs text-[#77718B] py-8 text-center">Loading tasks...</p>
            ) : !analytics || analytics.today_tasks.length === 0 ? (
              <div className="py-10 px-4 text-center space-y-2">
                <div className="w-12 h-12 rounded-full bg-[#EAE2FF] text-[#7C3AED] flex items-center justify-center mx-auto">
                  <CheckCircle2 className="w-6 h-6 text-[#7C3AED]" />
                </div>
                <h4 className="text-xs font-bold text-[#17132E]">All tasks cleared for today</h4>
                <p className="text-[11px] text-[#77718B] max-w-xs mx-auto leading-relaxed">
                  You're all caught up! Spoken follow-up reminders will appear here automatically.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {analytics.today_tasks.map((task) => (
                  <div key={task.followup_id} className="py-3.5 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-xs font-extrabold text-[#17132E]">{task.customer_name}</p>
                        <p className="text-xs text-[#77718B] flex items-center gap-1.5 mt-0.5">
                          <Clock className="w-3.5 h-3.5 text-[#D4AF37]" />
                          <span>{task.scheduled_at ? task.scheduled_at.replace('T', ' at ').substring(0, 16) : 'Scheduled'}</span>
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleToggleTask(task.followup_id)}
                        className="text-[11px] font-bold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover px-3 py-1.5 rounded-xl transition-all flex items-center gap-1 shrink-0 shadow-2xs active:scale-95"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5 text-[#17132E]" />
                        <span>Done</span>
                      </button>
                    </div>
                    {task.notes && (
                      <p className="text-[11px] text-[#77718B] bg-[#FAF9F6] p-2 rounded-xl border border-slate-200/80 italic">
                        "{task.notes}"
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
