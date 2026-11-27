import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import Chat from './components/Chat';
import CalendarView from './components/CalendarView';
import AuthModal from './components/AuthModal';

export default function App() {
  const [user, setUser] = useState(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState('signup'); // 'signup' | 'login'
  const [activeTab, setActiveTab] = useState('chat'); // 'chat' | 'calendar'
  const [loading, setLoading] = useState(true);

  const fetchSession = async () => {
    try {
      const res = await fetch('/api/v1/auth/session');
      if (res.ok) {
        const data = await res.json();
        setUser(data);
      } else {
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
    <div className="w-full h-[100dvh] flex flex-col bg-[#FAFBFD] text-[#1D2A24] overflow-hidden">
      <Header
        user={user}
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        onOpenAuth={() => openAuth('signup')}
        onLogout={handleLogout}
      />

      <main className="flex-1 flex flex-col min-h-0 overflow-hidden relative w-full">
        <div className={`h-full flex flex-col ${activeTab === 'chat' ? 'block' : 'hidden'}`}>
          <Chat
            user={user}
            onRequireAuth={() => openAuth('signup')}
          />
        </div>

        {activeTab === 'calendar' && (
          <CalendarView user={user} />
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
