import { useState } from 'react';
import { NavLink, Link, useNavigate } from 'react-router-dom';
import { 
  Mic, 
  LayoutDashboard, 
  Users, 
  CalendarClock, 
  FileText,
  Activity, 
  Menu, 
  X,
  LogOut
} from 'lucide-react';
import LeadFlowLogo from './LeadFlowLogo';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/voice', label: 'Voice Assistant', icon: Mic, highlight: true },
    { to: '/leads', label: 'Leads', icon: Users },
    { to: '/follow-ups', label: 'Follow-ups', icon: CalendarClock },
    { to: '/notes', label: 'Notes', icon: FileText },
    { to: '/activities', label: 'Activities', icon: Activity },
  ];

  return (
    <>
      <header className="sticky top-0 z-40 bg-[#17132E]/95 backdrop-blur-md border-b border-[#D4AF37]/20 shadow-md shadow-[#17132E]/30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16 sm:h-18">
            {/* Logo & Brand Name */}
            <div className="flex items-center gap-3 shrink-0">
              <NavLink to="/" className="flex items-center">
                <LeadFlowLogo size="md" showTagline={false} />
              </NavLink>
            </div>

            {/* Desktop Navigation Links */}
            <nav className="hidden md:flex items-center gap-1.5 lg:gap-3">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs lg:text-sm font-semibold transition-all duration-200 ${
                        isActive
                          ? 'bg-[#7C3AED]/25 text-[#F2D78B] border border-[#D4AF37]/40 shadow-xs shadow-[#D4AF37]/15'
                          : item.highlight
                          ? 'text-[#F2D78B] hover:text-white hover:bg-white/5 border border-transparent'
                          : 'text-[#EAE2FF]/75 hover:text-white hover:bg-white/5 border border-transparent'
                      }`
                    }
                  >
                    <Icon className={`w-4 h-4 ${item.highlight ? 'text-[#D4AF37]' : ''}`} />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>

            {/* User Profile & Authentication Actions */}
            <div className="flex items-center gap-3">
              {isAuthenticated && user ? (
                <div className="flex items-center gap-3">
                  <div className="hidden sm:block text-right">
                    <p className="text-xs font-bold text-white leading-tight flex items-center justify-end gap-1.5">
                      <span>{user.name}</span>
                      <span className="w-1.5 h-1.5 rounded-full bg-[#D4AF37]" />
                    </p>
                    <p className="text-[10px] text-[#B49AFF] font-medium truncate max-w-[130px]">
                      {user.agency_name || user.email}
                    </p>
                  </div>
                  <button
                    onClick={handleLogout}
                    title="Sign Out"
                    className="p-2 rounded-xl text-[#B49AFF] hover:text-[#F2D78B] hover:bg-white/10 transition-all border border-transparent hover:border-[#D4AF37]/30"
                  >
                    <LogOut className="w-4 h-4" />
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <Link
                    to="/login"
                    className="px-3.5 py-1.5 rounded-xl text-xs font-bold text-[#EAE2FF] hover:text-white hover:bg-white/5 transition-all"
                  >
                    Sign In
                  </Link>
                  <Link
                    to="/register"
                    className="px-4 py-1.5 rounded-xl text-xs font-bold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
                  >
                    Join
                  </Link>
                </div>
              )}

              {/* Mobile Hamburger Toggle */}
              <button
                type="button"
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                className="md:hidden p-2 rounded-xl text-[#EAE2FF] hover:text-white hover:bg-white/10 transition-all border border-[#D4AF37]/20"
                aria-label="Toggle Navigation Menu"
              >
                {mobileMenuOpen ? <X className="w-5 h-5 text-[#F2D78B]" /> : <Menu className="w-5 h-5" />}
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Dropdown Menu */}
        {mobileMenuOpen && (
          <div className="md:hidden border-t border-[#D4AF37]/20 bg-[#17132E] px-4 pt-3 pb-5 space-y-2 animate-in slide-in-from-top-2 duration-200">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                      isActive
                        ? 'bg-[#7C3AED]/30 text-[#F2D78B] border border-[#D4AF37]/40 shadow-xs'
                        : 'text-[#EAE2FF]/80 hover:text-white hover:bg-white/5'
                    }`
                  }
                >
                  <Icon className="w-4 h-4 text-[#D4AF37]" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}

            {isAuthenticated && user ? (
              <div className="pt-3 mt-2 border-t border-[#D4AF37]/20 flex items-center justify-between">
                <div>
                  <p className="text-xs font-bold text-white">{user.name}</p>
                  <p className="text-[10px] text-[#B49AFF]">{user.agency_name || user.email}</p>
                </div>
                <button
                  onClick={() => {
                    setMobileMenuOpen(false);
                    handleLogout();
                  }}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-rose-300 bg-rose-950/40 border border-rose-500/30"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Sign Out
                </button>
              </div>
            ) : (
              <div className="pt-3 mt-2 border-t border-[#D4AF37]/20 flex items-center gap-2">
                <Link
                  to="/login"
                  onClick={() => setMobileMenuOpen(false)}
                  className="flex-1 text-center py-2 rounded-xl text-xs font-bold text-[#EAE2FF] bg-white/5"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileMenuOpen(false)}
                  className="flex-1 text-center py-2 rounded-xl text-xs font-bold text-[#17132E] bg-gold-metallic"
                >
                  Register
                </Link>
              </div>
            )}
          </div>
        )}
      </header>

      {/* Floating Bottom Quick Navigation for Field Mobile Experience */}
      <nav className="md:hidden fixed bottom-2.5 left-2.5 right-2.5 z-40 bg-[#17132E]/95 backdrop-blur-lg border border-[#D4AF37]/30 rounded-2xl px-1.5 py-1.5 flex items-center justify-around shadow-xl shadow-black/40">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center py-1 px-1.5 rounded-xl transition-all relative ${
                  isActive
                    ? 'text-[#F2D78B]'
                    : 'text-[#B49AFF]/70 hover:text-white'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon className={`w-4 h-4 sm:w-5 sm:h-5 ${item.highlight ? 'text-[#D4AF37]' : ''}`} />
                  <span className="text-[8.5px] sm:text-[10px] font-bold mt-0.5 tracking-tight truncate max-w-[48px] sm:max-w-none text-center">
                    {item.label === 'Voice Assistant' ? 'Voice' : item.label === 'Follow-ups' ? 'Follows' : item.label}
                  </span>
                  {isActive && (
                    <span className="w-1 h-1 rounded-full bg-[#D4AF37] shadow-[0_0_6px_#D4AF37] mt-0.5" />
                  )}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>
    </>
  );
}
