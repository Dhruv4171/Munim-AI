import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import Chat from './components/Chat';
import AuthModal from './components/AuthModal';

export default function App() {
  const [user, setUser] = useState(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState('signup'); // 'signup' | 'login'
  const [loading, setLoading] = useState(true);

  const fetchSession = async () => {
    try {
      const res = await fetch('/api/v1/auth/session');
      if (res.ok) {
        const data = await res.json();
        setUser(data);
      } else {
        // Do NOT silently auto-login. Prompt user to create account or log in.
        setUser(null);
        setAuthModalOpen(true);
      }
    } catch (e) {
      console.warn('Session check failed:', e);
      setUser(null);
      setAuthModalOpen(true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSession();
  }, []);

  const handleLogout = async () => {
    try {
      await fetch('/api/v1/auth/session', { method: 'DELETE' });
    } catch (e) {
      console.error('Logout error:', e);
    } finally {
      setUser(null);
      setAuthMode('login');
      setAuthModalOpen(true);
    }
  };

  const openAuth = (mode = 'signup') => {
    setAuthMode(mode);
    setAuthModalOpen(true);
  };

  return (
    <div className="flex flex-col h-screen w-full bg-[#0a0e17] text-white overflow-hidden">
      <Header
        user={user}
        onOpenAuth={() => openAuth('signup')}
        onLogout={handleLogout}
      />

      <main className="flex-1 flex flex-col min-h-0 overflow-hidden relative">
        <Chat
          user={user}
          onRequireAuth={() => openAuth('signup')}
        />

        {!loading && !user && (
          <div className="absolute top-4 left-1/2 -translate-x-1/2 z-10 px-4 py-2 rounded-xl bg-slate-900/90 border border-cyan-500/30 backdrop-blur-md shadow-xl flex items-center gap-3 text-xs">
            <span className="text-slate-300">Sign in to start tracking your money with private RLS isolation</span>
            <div className="flex items-center gap-2">
              <button
                onClick={() => openAuth('signup')}
                className="px-2.5 py-1 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold transition-colors"
              >
                Create Account
              </button>
              <button
                onClick={() => openAuth('login')}
                className="px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-white font-medium transition-colors"
              >
                Sign In
              </button>
            </div>
          </div>
        )}
      </main>

      <AuthModal
        isOpen={authModalOpen}
        initialMode={authMode}
        allowClose={Boolean(user)}
        onClose={() => setAuthModalOpen(false)}
        onLoginSuccess={(profile) => {
          setUser(profile);
          setAuthModalOpen(false);
        }}
      />
    </div>
  );
}
