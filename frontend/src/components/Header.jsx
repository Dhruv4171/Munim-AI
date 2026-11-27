import React, { useState } from 'react';
import { Award, LogOut, User, SlidersHorizontal, Sparkles, MessageSquare, Calendar } from 'lucide-react';

export default function Header({ user, onOpenAuth, onLogout, activeTab = 'chat', onSelectTab }) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="border-b border-[#E8ECF2] bg-white/95 backdrop-blur-sm relative z-20 flex-none w-full shadow-xs">
      <div className="max-w-6xl mx-auto w-full flex items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
        {/* Brand Icon + Info */}
        <div className="flex items-center gap-3 min-w-0">
          <img
            src="/munim-avatar.svg"
            alt="Munim jii"
            className="w-10 h-10 rounded-full object-cover shadow-sm flex-none border border-emerald-100"
          />

          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="font-bold text-[17px] text-[#1D2A24] leading-tight">Munim jii</span>
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-[#E3F1EA] text-[#14573F]">
                AI
              </span>
            </div>
            <div className="text-[13px] text-[#5A6560] leading-tight truncate">
              {user ? `Hello, ${user.display_name || user.email.split('@')[0]}` : 'Your personal money assistant'}
            </div>
          </div>
        </div>

        {/* View Switcher Tabs (Chat vs Calendar) */}
        <div className="flex items-center bg-[#F1F4F7] p-1 rounded-xl border border-[#E2E7EC] shadow-xs">
          <button
            type="button"
            onClick={() => onSelectTab && onSelectTab('chat')}
            className={`flex items-center gap-1.5 px-3 sm:px-3.5 py-1.5 rounded-lg text-[13px] font-semibold transition-all cursor-pointer ${
              activeTab === 'chat'
                ? 'bg-white text-[#14573F] shadow-xs'
                : 'text-[#5A6560] hover:text-[#1D2A24]'
            }`}
          >
            <MessageSquare size={14} className={activeTab === 'chat' ? 'text-[#14573F]' : 'text-[#7D8A95]'} />
            <span>Chat</span>
          </button>
          <button
            type="button"
            onClick={() => onSelectTab && onSelectTab('calendar')}
            className={`flex items-center gap-1.5 px-3 sm:px-3.5 py-1.5 rounded-lg text-[13px] font-semibold transition-all cursor-pointer ${
              activeTab === 'calendar'
                ? 'bg-white text-[#14573F] shadow-xs'
                : 'text-[#5A6560] hover:text-[#1D2A24]'
            }`}
          >
            <Calendar size={14} className={activeTab === 'calendar' ? 'text-[#14573F]' : 'text-[#7D8A95]'} />
            <span>Calendar</span>
          </button>
        </div>

        {/* Right Controls */}
        <div className="flex items-center gap-2 flex-none">
        {user ? (
          <>
            {/* Rewards Badge */}
            <div
              className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#FBEFD5] border border-[#F2DDB0] text-[#7A4A00] text-xs font-semibold"
              title="Reward points"
            >
              <Award size={13} />
              <span>{user.points_total || 0}</span>
            </div>

            {/* Menu Trigger */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setMenuOpen(!menuOpen)}
                className="w-10 h-10 rounded-full hover:bg-[#EFEAE0] flex items-center justify-center text-[#1D2A24] transition-colors cursor-pointer"
                title="Account Settings"
              >
                <SlidersHorizontal size={19} />
              </button>

              {menuOpen && (
                <>
                  <div
                    className="fixed inset-0 z-30"
                    onClick={() => setMenuOpen(false)}
                  />
                  <div className="absolute right-0 top-12 z-40 w-52 p-2 rounded-2xl bg-white border border-[#E7E1D6] shadow-xl animate-fade-in flex flex-col gap-1 text-xs">
                    <div className="px-3 py-2 border-b border-[#EFEAE0]">
                      <div className="font-semibold text-[#1D2A24] truncate">
                        {user.display_name || 'Account'}
                      </div>
                      <div className="text-[11px] text-[#5A6560] truncate">{user.email}</div>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setMenuOpen(false);
                        onOpenAuth();
                      }}
                      className="w-full text-left px-3 py-2 rounded-xl hover:bg-[#F4F0E6] text-[#1D2A24] font-medium transition-colors flex items-center gap-2 cursor-pointer"
                    >
                      <User size={14} className="text-[#1F6F54]" />
                      Switch Account
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setMenuOpen(false);
                        onLogout();
                      }}
                      className="w-full text-left px-3 py-2 rounded-xl hover:bg-rose-50 text-rose-600 font-medium transition-colors flex items-center gap-2 cursor-pointer"
                    >
                      <LogOut size={14} />
                      Sign Out
                    </button>
                  </div>
                </>
              )}
            </div>
          </>
        ) : (
          <button
            type="button"
            onClick={onOpenAuth}
            className="h-9 px-4 rounded-full bg-[#1F6F54] hover:bg-[#185943] text-white text-xs font-semibold shadow-sm transition-all flex items-center gap-1.5 cursor-pointer"
          >
            <User size={13} />
            Sign In
          </button>
        )}
      </div>
    </div>
  </header>
);
}
