import React from 'react';
import { formatRupees } from '../../utils/format';

export default function SpendingCard({ data }) {
  const { period, total_minor = 0, items = [] } = data;
  const maxSpent = items.reduce((max, it) => Math.max(max, it.spent_minor || 0), 1);

  return (
    <section
      aria-label="Spending by category"
      className="bg-white border border-[#E7E1D6] rounded-[20px] p-4 flex flex-col gap-3 shadow-sm animate-fade-in text-[#1D2A24]"
    >
      <div className="flex items-center justify-between pb-2 border-b border-[#EFEAE0]">
        <span className="text-[14px] font-bold text-[#1D2A24]">
          Spending Breakdown
        </span>
        <span className="text-[14px] font-bold text-[#1F6F54]">
          {formatRupees(total_minor)}
        </span>
      </div>

      <div className="flex flex-col gap-2">
        {items.map((item, idx) => {
          const pct = Math.min(100, Math.round(((item.spent_minor || 0) / maxSpent) * 100));
          return (
            <div key={idx} className="flex items-center gap-2.5 text-[13px]">
              <div className="w-20 truncate text-[#1D2A24] font-medium">{item.category}</div>
              <div className="flex-1 h-2 rounded-full bg-[#EFEAE0] overflow-hidden">
                <div
                  className="h-full bg-[#1F6F54] rounded-full"
                  style={{ width: `${Math.max(4, pct)}%` }}
                />
              </div>
              <div className="w-16 text-right font-semibold text-[#1D2A24]">
                {formatRupees(item.spent_minor || 0)}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
