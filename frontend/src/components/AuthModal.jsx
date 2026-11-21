import React, { useState, useEffect } from 'react';
import { X, Sparkles, UserPlus, LogIn, Users, CheckCircle2 } from 'lucide-react';

export default function AuthModal({
  isOpen,
  initialMode = 'signup',
  allowClose = true,
  onClose,
  onLoginSuccess,
}) {
  const [mode, setMode] = useState(initialMode); // 'signup' | 'login'
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [devUsers, setDevUsers] = useState([]);

  useEffect(() => {
    setMode(initialMode);
    setError(null);
  }, [initialMode, isOpen]);

  // Load existing accounts for quick-switching in local dev
  useEffect(() => {
    if (!isOpen) return;
    fetch('/api/v1/auth/dev-users')
      .then((res) => (res.ok ? res.json() : []))
      .then((users) => setDevUsers(users))
      .catch(() => setDevUsers([]));
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    const cleanEmail = email.trim().toLowerCase();
    const cleanName = name.trim();

    try {
      const endpoint = mode === 'signup' ? '/api/v1/auth/signup' : '/api/v1/auth/login';
      const body = mode === 'signup'
        ? { email: cleanEmail, name: cleanName }
        : { email: cleanEmail };

      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      const text = await res.text();
      let data = null;
      try {
        data = JSON.parse(text);
      } catch {
        data = null;
      }

      if (!res.ok) {
        const errorMsg =
          data?.error?.message ||
          (res.status === 404
            ? 'No account found with this email. Please switch to Create Account.'
            : res.status === 409
            ? 'An account already exists with this email. Please switch to Sign In.'
            : `Server error (${res.status})`);
        throw new Error(errorMsg);
      }

      onLoginSuccess(data);
    } catch (err) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const handleQuickSwitch = async (targetEmail) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: targetEmail.toLowerCase() }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.error?.message || 'Login failed');
      }
      onLoginSuccess(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-fade-in">
      <div className="glass-card w-full max-w-md p-6 relative border-slate-700/80 shadow-2xl">
        {allowClose && (
          <button
            onClick={onClose}
            className="absolute top-4 right-4 text-slate-400 hover:text-white transition-colors"
          >
            <X size={18} />
          </button>
        )}

        <div className="space-y-1 mb-5">
          <div className="flex items-center gap-2 text-cyan-400">
            <Sparkles size={18} />
            <span className="text-xs font-bold uppercase tracking-wider">Munim Money Assistant</span>
          </div>
          <h2 className="text-xl font-bold text-white">
            {mode === 'signup' ? 'Create Your Account' : 'Sign In to Your Account'}
          </h2>
          <p className="text-xs text-slate-400">
            {mode === 'signup'
              ? 'Each user gets an isolated PostgreSQL ledger, personal goals, and automated RLS security.'
              : 'Welcome back! Sign in to access your financial records and transactions.'}
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="flex rounded-lg bg-slate-900/90 p-1 mb-5 border border-white/5">
          <button
            type="button"
            onClick={() => {
              setMode('signup');
              setError(null);
            }}
            className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition-all flex items-center justify-center gap-1.5 ${
              mode === 'signup'
                ? 'bg-cyan-500 text-slate-950 shadow-md shadow-cyan-500/20'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <UserPlus size={14} />
            Create Account
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition-all flex items-center justify-center gap-1.5 ${
              mode === 'login'
                ? 'bg-cyan-500 text-slate-950 shadow-md shadow-cyan-500/20'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <LogIn size={14} />
            Sign In
          </button>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'signup' && (
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Display Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                className="w-full px-3 py-2 rounded-lg bg-slate-900/80 border border-white/10 text-white text-sm focus:outline-none focus:border-cyan-400 transition-colors"
                placeholder="e.g. Aman Sharma"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Email Address
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full px-3 py-2 rounded-lg bg-slate-900/80 border border-white/10 text-white text-sm focus:outline-none focus:border-cyan-400 transition-colors"
              placeholder="e.g. aman@example.com"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white font-semibold text-sm transition-all shadow-lg shadow-cyan-500/20 disabled:opacity-50 flex items-center justify-center gap-2"
          >
            {loading ? (
              <span className="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : mode === 'signup' ? (
              <>
                <UserPlus size={16} />
                Create Account
              </>
            ) : (
              <>
                <LogIn size={16} />
                Sign In
              </>
            )}
          </button>
        </form>

        {/* Quick Account Switcher for Dev / Testing */}
        {devUsers.length > 0 && (
          <div className="mt-6 pt-5 border-t border-white/10">
            <div className="flex items-center gap-1.5 text-xs text-slate-400 mb-2">
              <Users size={14} className="text-cyan-400" />
              <span>Or switch to an existing account:</span>
            </div>
            <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto pr-1">
              {devUsers.slice(0, 6).map((u) => (
                <button
                  key={u.email}
                  type="button"
                  onClick={() => handleQuickSwitch(u.email)}
                  disabled={loading}
                  className="px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-300 hover:text-cyan-300 text-xs transition-colors flex items-center gap-1"
                >
                  <span className="font-medium">{u.name}</span>
                  <span className="text-[10px] text-slate-500 font-mono">({u.email.split('@')[0]})</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="mt-5 text-center">
          {mode === 'signup' ? (
            <p className="text-xs text-slate-400">
              Already have an account?{' '}
              <button
                type="button"
                onClick={() => {
                  setMode('login');
                  setError(null);
                }}
                className="text-cyan-400 hover:underline font-medium"
              >
                Sign In
              </button>
            </p>
          ) : (
            <p className="text-xs text-slate-400">
              Don't have an account yet?{' '}
              <button
                type="button"
                onClick={() => {
                  setMode('signup');
                  setError(null);
                }}
                className="text-cyan-400 hover:underline font-medium"
              >
                Create Account
              </button>
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
