import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  Mail, 
  Lock, 
  User, 
  ArrowRight, 
  AlertCircle,
  Briefcase,
  ShieldCheck
} from 'lucide-react';
import LeadFlowLogo from '../components/LeadFlowLogo';
import { useAuth } from '../context/AuthContext';

export default function Auth({ initialMode = 'login' }) {
  const [isRegister, setIsRegister] = useState(initialMode === 'register');
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    password: '',
    agency_name: '',
  });
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage('');
    setLoading(true);

    try {
      if (isRegister) {
        if (!formData.name.trim()) {
          throw new Error('Please provide your full name');
        }
        if (formData.password.length < 6) {
          throw new Error('Password must be at least 6 characters');
        }
        await register({
          name: formData.name.trim(),
          email: formData.email.trim(),
          password: formData.password,
          agency_name: formData.agency_name.trim() || undefined,
        });
      } else {
        await login(formData.email.trim(), formData.password);
      }
      navigate('/');
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Authentication failed. Please check credentials.';
      setErrorMessage(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[85vh] flex flex-col justify-center py-8 sm:py-14 px-4 sm:px-6 lg:px-8 animate-in fade-in duration-300">
      {/* Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center space-y-4">
        <div className="flex flex-col items-center gap-1">
          <LeadFlowLogo size="lg" showTagline={false} lightMode={true} />
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#D4AF37] mt-1">
            Speak. Capture. Follow up. Close.
          </span>
        </div>
        
        <div>
          <h2 className="text-2xl sm:text-3xl font-black text-[#17132E] tracking-tight">
            {isRegister ? 'Create Broker Account' : 'Welcome to LeadFlow AI'}
          </h2>
          <p className="mt-1.5 text-xs sm:text-sm text-[#77718B] font-medium leading-relaxed">
            {isRegister
              ? 'Private, isolated voice CRM workspace for independent real estate consultants.'
              : 'Sign in to access your verified client portfolio, audio notes, and calendar.'}
          </p>
        </div>
      </div>

      {/* Luxury Form Card */}
      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-8 px-6 sm:px-10 rounded-3xl border border-[#D4AF37]/30 shadow-luxury space-y-6">
          {errorMessage && (
            <div className="rounded-2xl bg-rose-50 border border-rose-200 p-4 flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
              <p className="text-xs font-bold text-rose-800 leading-relaxed">{errorMessage}</p>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {isRegister && (
              <>
                <div className="space-y-1.5">
                  <label className="block text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                    Your Name / Broker Name *
                  </label>
                  <div className="relative">
                    <User className="w-4 h-4 text-[#77718B] absolute left-3.5 top-3.5" />
                    <input
                      type="text"
                      required
                      placeholder="e.g. Ramesh Reddy"
                      value={formData.name}
                      onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                      className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none transition-all font-medium"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="block text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                    Agency / Consultancy Name (Optional)
                  </label>
                  <div className="relative">
                    <Briefcase className="w-4 h-4 text-[#77718B] absolute left-3.5 top-3.5" />
                    <input
                      type="text"
                      placeholder="e.g. Hyderabad Prime Realty"
                      value={formData.agency_name}
                      onChange={(e) => setFormData({ ...formData, agency_name: e.target.value })}
                      className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none transition-all font-medium"
                    />
                  </div>
                </div>
              </>
            )}

            <div className="space-y-1.5">
              <label className="block text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                Email Address *
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#77718B] absolute left-3.5 top-3.5" />
                <input
                  type="email"
                  required
                  placeholder="broker@example.com"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none transition-all font-medium"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-[11px] font-bold text-[#17132E] uppercase tracking-wider">
                Password *
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#77718B] absolute left-3.5 top-3.5" />
                <input
                  type="password"
                  required
                  minLength={6}
                  placeholder="Minimum 6 characters"
                  value={formData.password}
                  onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                  className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-200 text-xs sm:text-sm text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none transition-all font-medium"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className={`w-full flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-xs sm:text-sm text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98 ${
                loading ? 'opacity-70 cursor-not-allowed' : ''
              }`}
            >
              {loading ? (
                <>
                  <div className="w-4 h-4 border-2 border-[#17132E] border-t-transparent rounded-full animate-spin" />
                  <span>{isRegister ? 'Creating Account...' : 'Authenticating...'}</span>
                </>
              ) : (
                <>
                  <span>{isRegister ? 'Register & Enter Workspace' : 'Sign In to Workspace'}</span>
                  <ArrowRight className="w-4 h-4 text-[#17132E]" />
                </>
              )}
            </button>
          </form>

          <div className="pt-4 border-t border-slate-100 text-center">
            <button
              type="button"
              onClick={() => {
                setIsRegister(!isRegister);
                setErrorMessage('');
              }}
              className="text-xs font-bold text-[#7C3AED] hover:text-[#5B21B6] transition-colors"
            >
              {isRegister
                ? 'Already have an account? Sign in here'
                : "Don't have an account yet? Register for free"}
            </button>
          </div>
        </div>

        {/* Security & Multi-tenancy Callout */}
        <div className="mt-5 flex items-center justify-center gap-2 text-center text-xs text-[#77718B] font-medium">
          <ShieldCheck className="w-4 h-4 text-[#D4AF37]" />
          <span>Multi-tenant encrypted database • Your data is completely isolated</span>
        </div>
      </div>
    </div>
  );
}
