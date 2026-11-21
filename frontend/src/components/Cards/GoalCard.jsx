import React from 'react';
import { formatRupees, formatDate } from '../../utils/format';
import { Target, PlusCircle, CheckCircle } from 'lucide-react';

export default function GoalCard({ data, onAction }) {
  const { id, name, target_minor, saved_minor, target_date, progress_pct, on_track, status } = data;
  const isAchieved = status === 'achieved' || (progress_pct >= 100);

  return (
    <div className="glass-card p-4 animate-fade-in space-y-3 border-cyan-500/20 max-w-lg w-full">
      <div className="flex items-center justify-between pb-2 border-b border-white/10">
        <div className="flex items-center gap-2">
          <Target size={16} className="text-cyan-400" />
          <span className="text-sm font-bold text-white">{name}</span>
        </div>
        <span className={`text-[10px] px-2 py-0.5 rounded font-semibold uppercase ${
          isAchieved
            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
            : on_track
            ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'
            : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
        }`}>
          {isAchieved ? 'Achieved' : on_track ? 'On Track' : 'Behind Pace'}
        </span>
      </div>

      <div className="flex justify-between items-baseline text-xs">
        <span className="text-slate-400">Progress</span>
        <span className="font-bold text-white">
          {formatRupees(saved_minor || 0)} <span className="text-slate-500 font-normal">of {formatRupees(target_minor)}</span>
        </span>
      </div>

      <div className="h-2 w-full bg-slate-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${isAchieved ? 'bg-emerald-400' : 'bg-gradient-to-r from-cyan-400 to-blue-500'}`}
          style={{ width: `${Math.min(progress_pct || 0, 100)}%` }}
        />
      </div>

      <div className="flex items-center justify-between pt-1 text-[11px] text-slate-400">
        <span>{target_date ? `Target: ${formatDate(target_date)}` : 'Ongoing goal'}</span>
        <button
          onClick={() => onAction('quick_reply', { text: `put 1000 into ${name}` })}
          className="text-cyan-400 hover:text-cyan-300 font-medium inline-flex items-center gap-1"
        >
          <PlusCircle size={12} /> Add money
        </button>
      </div>
    </div>
  );
}

