import React from 'react';
import { formatRupees } from '../../utils/format';
import { PieChart } from 'lucide-react';

export default function SpendingCard({ data }) {
  const { period, total_minor, items = [] } = data;

  return (
    <div className="glass-card p-4 animate-fade-in space-y-3 border-slate-700/60 max-w-lg w-full">
      <div className="flex items-center justify-between pb-2 border-b border-white/10">
        <div className="flex items-center gap-2">
          <PieChart size={15} className="text-cyan-400" />
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Spending by Category
          </span>
        </div>
        <span className="text-xs font-bold text-white">
          {formatRupees(total_minor || 0)}
        </span>
      </div>

      <div className="space-y-2.5">
        {items.map((item, idx) => (
          <div key={idx} className="space-y-1">
            <div className="flex justify-between text-xs">
              <span className="text-slate-300 font-medium">{item.category}</span>
              <div className="flex items-center gap-2">
                <span className="text-white font-semibold">{formatRupees(item.spent_minor)}</span>
                <span className="text-slate-500 text-[11px]">({item.share_pct}%)</span>
              </div>
            </div>
            <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
              <div
                className="h-full bg-cyan-400 rounded-full"
                style={{ width: `${Math.min(item.share_pct || 0, 100)}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

