import React from 'react';
import { formatRupees } from '../../utils/format';

export default function SavingsCard({ data }) {
  const { period, saved_minor = 0, previous_saved_minor, change_pct } = data;
  const isPositive = (change_pct || 0) >= 0;

  return (
    <section
      aria-label="Savings summary"
      className="bg-[#E3F1EA] border border-[#1F6F54]/30 rounded-[20px] p-4 flex flex-col gap-2 shadow-sm animate-fade-in text-[#14573F]"
    >
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-semibold text-[#3F5249]">Savings Summary</span>
        <span className="text-[11px] font-semibold bg-white/70 px-2 py-0.5 rounded-full text-[#14573F] capitalize">
          {period?.key ? period.key.replace('_', ' ') : 'This month'}
        </span>
      </div>

      <div className="flex items-baseline justify-between">
        <div className="text-[28px] font-bold text-[#14573F]">
          {formatRupees(saved_minor)}
        </div>
        {change_pct != null && (
          <div className="text-xs font-semibold text-[#14573F]">
            {isPositive ? '↑' : '↓'} {Math.abs(change_pct)}% vs prev
          </div>
        )}
      </div>

      <div className="text-[12px] text-[#3F5249]">
        Great pace! Consistent savings help you reach goals earlier.
      </div>
    </section>
  );
}
