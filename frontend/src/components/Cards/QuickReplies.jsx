import React from 'react';

export default function QuickReplies({ data, onAction }) {
  const chips = data?.chips || [];
  if (!chips.length) return null;

  return (
    <div className="flex flex-wrap gap-2 py-1 animate-fade-in">
      {chips.map((chip, idx) => (
        <button
          key={idx}
          onClick={() => onAction('quick_reply', { text: chip.text || chip.label })}
          className="chip hover:scale-105 active:scale-95"
        >
          {chip.label}
        </button>
      ))}
    </div>
  );
}

