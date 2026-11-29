import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Navbar from './components/Navbar';
import GlobalVoiceAssistant from './components/GlobalVoiceAssistant';
import Dashboard from './pages/Dashboard';
import VoiceAssistant from './pages/VoiceAssistant';
import Leads from './pages/Leads';
import FollowUps from './pages/FollowUps';
import Notes from './pages/Notes';
import Activities from './pages/Activities';
import Auth from './pages/Auth';
import { AuthProvider, useAuth } from './context/AuthContext';

function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center gap-4">
        <div className="relative w-12 h-12">
          <div className="absolute inset-0 rounded-full border-2 border-[#D4AF37]/30 animate-ping" />
          <div className="w-12 h-12 border-3 border-[#7C3AED] border-t-[#D4AF37] rounded-full animate-spin" />
        </div>
        <p className="text-xs font-bold uppercase tracking-widest text-[#7C3AED]">
          Authenticating Broker Workspace...
        </p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

function AppRoutes() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="min-h-screen bg-[#FAF9F6] text-[#171717] flex flex-col font-sans selection:bg-[#7C3AED]/20 selection:text-[#17132E]">
      {/* Navigation Bar */}
      <Navbar />

      {/* Main Workspace Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-3 sm:px-6 lg:px-8 py-6 sm:py-8 pb-28 md:pb-10">
        <Routes>
          {/* Public Auth Routes */}
          <Route 
            path="/login" 
            element={isAuthenticated ? <Navigate to="/" replace /> : <Auth initialMode="login" />} 
          />
          <Route 
            path="/register" 
            element={isAuthenticated ? <Navigate to="/" replace /> : <Auth initialMode="register" />} 
          />

          {/* Protected CRM Routes */}
          <Route 
            path="/" 
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/voice" 
            element={
              <ProtectedRoute>
                <VoiceAssistant />
              </ProtectedRoute>
            } 
          />
          <Route path="/voice-assistant" element={<Navigate to="/voice" replace />} />
          <Route 
            path="/leads" 
            element={
              <ProtectedRoute>
                <Leads />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/follow-ups" 
            element={
              <ProtectedRoute>
                <FollowUps />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/notes" 
            element={
              <ProtectedRoute>
                <Notes />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/activities" 
            element={
              <ProtectedRoute>
                <Activities />
              </ProtectedRoute>
            } 
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>

      {/* Global Floating Voice Assistant on every page */}
      <GlobalVoiceAssistant />

      {/* Luxury Royal Violet & Champagne Gold Footer */}
      <footer className="border-t border-[#D4AF37]/20 bg-[#17132E] py-6 text-xs text-[#B49AFF] mt-auto">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="font-bold text-white tracking-tight">Luxury</span>
            <span className="font-extrabold text-[#F2D78B]">CRM</span>
            <span className="text-[#D4AF37]/60">•</span>
            <span className="text-[#EAE2FF]/80 italic">AI Real Estate Platform</span>
          </div>
          <div className="flex items-center gap-4 text-[11px] text-[#B49AFF]/75">
            <span>Enterprise Multi-Tenant Real Estate CRM</span>
            <span className="hidden sm:inline text-[#D4AF37]/50">•</span>
            <span className="hidden sm:inline">Telugu • Hindi • English Voice AI</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
