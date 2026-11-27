import React from 'react';

export default function QuickReplies({ data, onAction }) {
  const chips = data?.chips || [];
  if (!chips.length) return null;

  return (
    <div className="flex flex-wrap gap-2 py-1 animate-fade-in">
      {chips.map((chip, idx) => (
        <button
          key={idx}
          type="button"
          onClick={() =>
            onAction('send_text', { text: chip.text || chip.label })
          }
          className="h-10 px-4 rounded-full border border-[#CFC7B6] bg-white hover:bg-[#E3F1EA] hover:border-[#1F6F54] hover:text-[#14573F] text-[#1D2A24] text-[13px] font-medium whitespace-nowrap transition-all shadow-xs active:scale-95 cursor-pointer"
        >
          {chip.label}
        </button>
      ))}
    </div>
  );
}
