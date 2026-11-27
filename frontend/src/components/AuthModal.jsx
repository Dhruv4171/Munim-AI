import React, { useState, useEffect } from 'react';
import { X, Check, UserPlus, LogIn, Users } from 'lucide-react';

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
            ? 'No account found with this email. Switch to "Create Account" to get started.'
            : res.status === 409
            ? 'An account already exists with this email. Please switch to "Sign In".'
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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-[#1D2A24]/60 backdrop-blur-xs animate-fade-in overflow-y-auto">
      <div className="w-full max-w-[420px] bg-[#FBF8F3] text-[#1D2A24] rounded-[28px] sm:rounded-[36px] p-6 sm:p-7 relative border border-[#E7E1D6] shadow-[0_20px_60px_-15px_rgba(29,42,36,0.25)] flex flex-col gap-5 my-auto">
        {allowClose && (
          <button
            onClick={onClose}
            className="absolute top-5 right-5 w-8 h-8 rounded-full bg-[#F4F0E6] text-[#5A6560] hover:text-[#1D2A24] hover:bg-[#E7E1D6] flex items-center justify-center transition-colors"
            title="Close"
          >
            <X size={18} />
          </button>
        )}

        {/* Brand Header */}
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-2xl bg-[#1F6F54] text-white flex items-center justify-center font-bold text-2xl shadow-sm">
            M
          </div>
          <div>
            <div className="font-bold text-xl leading-tight">Munim</div>
            <div className="text-xs text-[#5A6560]">AI Money Assistant</div>
          </div>
        </div>

        {/* Headline & Value Prop */}
        <div className="flex flex-col gap-1.5">
          <h2 className="text-2xl font-bold leading-tight text-[#1D2A24]">
            {mode === 'signup' ? 'Create Your Account' : 'Welcome back.'}
          </h2>
          <p className="text-sm text-[#5A6560] leading-relaxed">
            {mode === 'signup'
              ? 'Get your isolated PostgreSQL ledger, automated financial tracking, and personal goals.'
              : 'Sign in to access your transactions, charts, and budget insights in chat.'}
          </p>
        </div>

        {/* Benefit Bullet Points */}
        <ul className="flex flex-col gap-2.5 text-xs sm:text-[13px] text-[#1D2A24]">
          <li className="flex items-center gap-2.5">
            <span className="w-6 h-6 rounded-full bg-[#E3F1EA] text-[#14573F] flex items-center justify-center flex-none">
              <Check size={14} strokeWidth={2.4} />
            </span>
            <span>Log spending by typing in English or Hinglish</span>
          </li>
          <li className="flex items-center gap-2.5">
            <span className="w-6 h-6 rounded-full bg-[#E3F1EA] text-[#14573F] flex items-center justify-center flex-none">
              <Check size={14} strokeWidth={2.4} />
            </span>
            <span>See your dashboard and charts right in chat</span>
          </li>
          <li className="flex items-center gap-2.5">
            <span className="w-6 h-6 rounded-full bg-[#E3F1EA] text-[#14573F] flex items-center justify-center flex-none">
              <Check size={14} strokeWidth={2.4} />
            </span>
            <span>Set savings goals and earn reward points</span>
          </li>
        </ul>

        {/* Tab Toggle */}
        <div className="flex rounded-full bg-[#F4F0E6] p-1 border border-[#E7E1D6]">
          <button
            type="button"
            onClick={() => {
              setMode('signup');
              setError(null);
            }}
            className={`flex-1 py-2 text-xs font-semibold rounded-full transition-all flex items-center justify-center gap-1.5 ${
              mode === 'signup'
                ? 'bg-white text-[#1D2A24] shadow-xs'
                : 'text-[#5A6560] hover:text-[#1D2A24]'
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
            className={`flex-1 py-2 text-xs font-semibold rounded-full transition-all flex items-center justify-center gap-1.5 ${
              mode === 'login'
                ? 'bg-white text-[#1D2A24] shadow-xs'
                : 'text-[#5A6560] hover:text-[#1D2A24]'
            }`}
          >
            <LogIn size={14} />
            Sign In
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-2xl bg-[#FBEFD5] border border-[#F2DDB0] text-[#7A4A00] text-xs font-medium">
            {error}
          </div>
        )}

        {/* Form Inputs */}
        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          {mode === 'signup' && (
            <div>
              <label className="block text-xs font-semibold text-[#1D2A24] mb-1">
                Display Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                className="w-full h-11 px-3.5 rounded-2xl bg-white border border-[#CFC7B6] text-[#1D2A24] text-sm focus:outline-none focus:border-[#1F6F54] focus:ring-1 focus:ring-[#1F6F54] transition-all"
                placeholder="e.g. Aman Sharma"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-[#1D2A24] mb-1">
              Email Address
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full h-11 px-3.5 rounded-2xl bg-white border border-[#CFC7B6] text-[#1D2A24] text-sm focus:outline-none focus:border-[#1F6F54] focus:ring-1 focus:ring-[#1F6F54] transition-all"
              placeholder="e.g. aman@example.com"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full h-12 mt-1 rounded-full bg-[#1F6F54] hover:bg-[#185943] text-white font-semibold text-sm transition-all shadow-sm disabled:opacity-50 flex items-center justify-center gap-2 cursor-pointer"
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

        {/* Dev Quick Switcher */}
        {devUsers.length > 0 && (
          <div className="pt-3 border-t border-[#E7E1D6]">
            <div className="flex items-center gap-1.5 text-xs text-[#5A6560] mb-2 font-medium">
              <Users size={14} className="text-[#1F6F54]" />
              <span>Quick switch existing account:</span>
            </div>
            <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto no-scrollbar">
              {devUsers.slice(0, 6).map((u) => (
                <button
                  key={u.email}
                  type="button"
                  onClick={() => handleQuickSwitch(u.email)}
                  disabled={loading}
                  className="px-3 py-1 rounded-full bg-white hover:bg-[#E3F1EA] border border-[#CFC7B6] hover:border-[#1F6F54] text-[#1D2A24] text-xs transition-colors flex items-center gap-1"
                >
                  <span className="font-semibold">{u.name}</span>
                  <span className="text-[10px] text-[#5A6560]">({u.email.split('@')[0]})</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <p className="text-[11px] text-[#5A6560] text-center leading-normal">
          By continuing you agree to the Terms and Privacy Policy, including how your messages are processed by an AI model.
        </p>
      </div>
    </div>
  );
}
