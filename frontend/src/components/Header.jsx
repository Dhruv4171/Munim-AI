import React from 'react';
import { Award, LogOut, User, Sparkles } from 'lucide-react';

export default function Header({ user, onOpenAuth, onLogout }) {
  return (
    <header className="glass sticky top-0 z-20 px-4 py-3 border-b border-white/10 flex items-center justify-between">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-cyan-500 to-blue-600 flex items-center justify-center font-bold text-white shadow-lg shadow-cyan-500/20">
          ₹
        </div>
        <div>
          <div className="flex items-center gap-1.5 font-bold text-base tracking-tight text-white">
            <span>Munim</span>
            <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">
              v2
            </span>
          </div>
          <p className="text-[11px] text-slate-400">AI Money Assistant</p>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {user ? (
          <>
            <div className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500/10 border border-amber-500/20 text-amber-300 text-xs font-semibold">
              <Award size={13} />
              <span>{user.points_total || 0} pts</span>
            </div>

            <div className="flex items-center gap-2 pl-1">
              <span className="text-xs font-medium text-slate-300 hidden sm:inline">
                {user.display_name || user.email.split('@')[0]}
              </span>
              <button
                onClick={onLogout}
                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                title="Sign out"
              >
                <LogOut size={16} />
              </button>
            </div>
          </>
        ) : (
          <button
            onClick={onOpenAuth}
            className="btn btn-primary text-xs py-1.5 px-3"
          >
            <User size={14} />
            Sign In
          </button>
        )}
      </div>
    </header>
  );
}

