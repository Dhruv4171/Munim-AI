import React from 'react';
import { formatRupees } from '../../utils/format';
import { PiggyBank, ArrowUpRight, ArrowDownRight } from 'lucide-react';

export default function SavingsCard({ data }) {
  const { period, saved_minor, previous_saved_minor, change_pct, basis } = data;
  const isPositive = (change_pct || 0) >= 0;

  return (
    <div className="glass-card p-4 animate-fade-in space-y-3 border-slate-700/60 max-w-lg w-full">
      <div className="flex items-center justify-between pb-2 border-b border-white/10">
        <div className="flex items-center gap-2">
          <PiggyBank size={16} className="text-emerald-400" />
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Savings Summary
          </span>
        </div>
        <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-400 capitalize">
          {period?.key ? period.key.replace('_', ' ') : 'Period'}
        </span>
      </div>

      <div className="flex items-baseline justify-between">
        <div className="text-2xl font-bold text-emerald-400">
          {formatRupees(saved_minor || 0)}
        </div>
        {change_pct != null && (
          <div className={`flex items-center text-xs font-semibold ${isPositive ? 'text-emerald-400' : 'text-rose-400'}`}>
            {isPositive ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
            <span>{Math.abs(change_pct)}% vs prev</span>
          </div>
        )}
      </div>

      {basis && (
        <div className="text-[11px] text-slate-500 italic">
          Calculated basis: {basis.replace(/_/g, ' ')}
        </div>
      )}
    </div>
  );
}

