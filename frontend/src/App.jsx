import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import Chat from './components/Chat';
import AuthModal from './components/AuthModal';

export default function App() {
  const [user, setUser] = useState(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [loading, setLoading] = useState(true);

  const fetchSession = async () => {
    try {
      const res = await fetch('/api/v1/auth/session');
      if (res.ok) {
        const data = await res.json();
        setUser(data);
      } else {
        // Auto sign-in with default dev account for seamless experience
        const devLogin = await fetch('/api/v1/auth/dev-login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'dhruv@example.com', name: 'Dhruv' }),
        });
        if (devLogin.ok) {
          const devData = await devLogin.json();
          setUser(devData);
        }
      }
    } catch (e) {
      console.warn('Session check:', e);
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
      setUser(null);
      setAuthModalOpen(true);
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="flex flex-col h-screen w-full bg-[#0a0e17] text-white overflow-hidden">
      <Header
        user={user}
        onOpenAuth={() => setAuthModalOpen(true)}
        onLogout={handleLogout}
      />

      <main className="flex-1 flex flex-col min-h-0 overflow-hidden">
        <Chat
          user={user}
          onRequireAuth={() => setAuthModalOpen(true)}
        />
      </main>

      <AuthModal
        isOpen={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onLoginSuccess={(profile) => {
          setUser(profile);
          setAuthModalOpen(false);
        }}
      />
    </div>
  );
}

