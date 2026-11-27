import React from 'react';
import { Star } from 'lucide-react';

export default function RewardCard({ data }) {
  const { points = 10, kind = 'streak', badge, message } = data || {};
  const title = badge || `Reward earned! +${points} points`;
  const desc = message || `${points} points added for your financial progress. Keep up your saving streak!`;

  return (
    <section
      aria-label="Reward earned"
      className="bg-[#FBEFD5] border border-[#F2DDB0] rounded-[20px] p-4 flex items-center gap-3.5 shadow-sm animate-fade-in text-[#1D2A24]"
    >
      <div
        aria-hidden="true"
        className="w-12 h-12 rounded-full bg-[#F2DDB0] text-[#7A4A00] flex items-center justify-center flex-none shadow-xs"
      >
        <Star size={24} strokeWidth={2.2} fill="#F2DDB0" />
      </div>

      <div className="flex flex-col gap-0.5 min-w-0">
        <div className="text-[16px] font-bold text-[#4F2F00] truncate">
          {title}
        </div>
        <div className="text-[13px] leading-relaxed text-[#7A4A00]">
          {desc}
        </div>
      </div>
    </section>
  );
}

