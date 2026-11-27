import React, { useState } from 'react';
import { formatRupees, formatDate } from '../../utils/format';
import { Plus, X, ArrowUpRight } from 'lucide-react';

const PRESET_AMOUNTS = [500, 1000, 2000, 5000];

export default function GoalCard({ data, onAction }) {
  const {
    id,
    name = 'Savings Goal',
    target_minor = 3000000,
    saved_minor = 0,
    target_date,
    progress_pct,
    on_track = true,
    status,
    weekly_suggestion_minor,
  } = data;

  const [showAddForm, setShowAddForm] = useState(false);
  const [customAmount, setCustomAmount] = useState('');

  const pct = Math.min(100, Math.max(0, progress_pct != null ? progress_pct : Math.round((saved_minor / (target_minor || 1)) * 100)));
  const isAchieved = status === 'achieved' || pct >= 100;

  // Suggest weekly amount if not provided
  const weeklyAmt = weekly_suggestion_minor
    ? formatRupees(weekly_suggestion_minor)
    : formatRupees(Math.max(50000, Math.round((target_minor - saved_minor) / 12)));

  const handleAddCustomAmount = (e) => {
    e?.preventDefault();
    const cleanNum = parseFloat(customAmount);
    if (!cleanNum || cleanNum <= 0) return;
    onAction('send_text', { text: `put ${cleanNum} into ${name}` });
    setShowAddForm(false);
    setCustomAmount('');
  };

  const handleQuickPreset = (preset) => {
    onAction('send_text', { text: `put ${preset} into ${name}` });
    setShowAddForm(false);
    setCustomAmount('');
  };

  return (
    <section
      aria-label={`${name} goal`}
      className="bg-white border border-[#E7E1D6] rounded-[20px] p-4 flex flex-col gap-3.5 shadow-sm animate-fade-in text-[#1D2A24]"
    >
      {/* Donut and Title Header */}
      <div className="flex items-center gap-4">
        {/* Conic Donut */}
        <div
          role="img"
          aria-label={`${pct} percent saved`}
          className="w-[84px] h-[84px] rounded-full flex items-center justify-center flex-none shadow-xs"
          style={{
            background: `conic-gradient(#1F6F54 0 ${pct}%, #EFEAE0 0)`,
          }}
        >
          <div className="w-16 h-16 rounded-full bg-white flex items-center justify-center text-[18px] font-bold text-[#1D2A24]">
            {pct}%
          </div>
        </div>

        {/* Info */}
        <div className="flex flex-col gap-1 min-w-0">
          <div className="text-[18px] font-bold text-[#1D2A24] leading-tight truncate">{name}</div>
          <div className="text-[14px] text-[#5A6560]">
            {formatRupees(saved_minor)} of {formatRupees(target_minor)}
          </div>
          <div className="self-start text-[12px] font-semibold text-[#14573F] bg-[#E3F1EA] px-2.5 py-1 rounded-full">
            {isAchieved
              ? 'Achieved 🎉'
              : on_track
              ? target_date ? `On track · by ${formatDate(target_date)}` : 'On track'
              : 'Behind pace'}
          </div>
        </div>
      </div>

      {/* Advisory Note */}
      <div className="text-[14px] leading-relaxed text-[#1D2A24]">
        {!isAchieved ? (
          <>
            Save about {weeklyAmt} a week to reach it{target_date ? ` by ${formatDate(target_date)}` : ''}.
            {pct < 75 ? ' Next milestone: 75%.' : ' Almost there!'}
          </>
        ) : (
          'Congratulations! You have reached your savings goal target!'
        )}
      </div>

      {/* Interactive Custom Amount Section */}
      {showAddForm ? (
        <div className="bg-[#FBF8F3] border border-[#E7E1D6] rounded-[16px] p-3 flex flex-col gap-2.5 animate-fade-in">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#1D2A24]">
              Add money to {name}
            </span>
            <button
              type="button"
              onClick={() => {
                setShowAddForm(false);
                setCustomAmount('');
              }}
              className="text-[#5A6560] hover:text-[#1D2A24] p-1"
            >
              <X size={15} />
            </button>
          </div>

          {/* Quick preset chips */}
          <div className="flex gap-1.5 flex-wrap">
            {PRESET_AMOUNTS.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => handleQuickPreset(preset)}
                className="px-2.5 py-1 rounded-full bg-white border border-[#CFC7B6] hover:bg-[#E3F1EA] hover:border-[#1F6F54] hover:text-[#14573F] text-xs font-semibold transition-colors shadow-xs"
              >
                +₹{preset.toLocaleString('en-IN')}
              </button>
            ))}
          </div>

          {/* Custom amount input */}
          <form onSubmit={handleAddCustomAmount} className="flex gap-2 items-center">
            <div className="relative flex-1">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-sm font-semibold text-[#5A6560]">
                ₹
              </span>
              <input
                type="number"
                min="1"
                step="any"
                value={customAmount}
                onChange={(e) => setCustomAmount(e.target.value)}
                placeholder="Custom amount..."
                autoFocus
                className="w-full h-10 pl-7 pr-3 rounded-full bg-white border border-[#D9D2C4] text-sm text-[#1D2A24] focus:outline-none focus:border-[#1F6F54] shadow-xs"
              />
            </div>
            <button
              type="submit"
              disabled={!customAmount || parseFloat(customAmount) <= 0}
              className="h-10 px-4 rounded-full bg-[#1F6F54] hover:bg-[#185943] text-white text-xs font-semibold transition-all disabled:opacity-40 shadow-sm flex items-center gap-1 cursor-pointer"
            >
              <span>Add</span>
              <ArrowUpRight size={14} />
            </button>
          </form>
        </div>
      ) : (
        /* Action Buttons */
        <div className="flex gap-2 pt-1">
          <button
            type="button"
            onClick={() => setShowAddForm(true)}
            className="flex-1 h-12 rounded-full border-none bg-[#1F6F54] hover:bg-[#185943] text-white text-[15px] font-semibold cursor-pointer transition-all active:scale-95 shadow-sm flex items-center justify-center gap-1.5"
          >
            <Plus size={16} strokeWidth={2.4} />
            <span>Add money</span>
          </button>

          <button
            type="button"
            onClick={() => onAction('send_text', { text: 'my goals' })}
            className="h-12 px-5 rounded-full border border-[#CFC7B6] bg-white hover:bg-[#F4F0E6] text-[#1D2A24] text-[15px] font-medium cursor-pointer transition-all active:scale-95"
          >
            All goals
          </button>
        </div>
      )}
    </section>
  );
}
