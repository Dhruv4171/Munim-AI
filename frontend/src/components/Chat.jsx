import React, { useState, useEffect, useRef } from 'react';
import CardRenderer from './Cards/CardRenderer';
import { ArrowUp, Loader2 } from 'lucide-react';

let _msgCounter = 0;
const nextMsgId = () => `msg-${++_msgCounter}`;

const STARTER_CHIPS = [
  'Dashboard dekho',
  'Is hafte ka kharcha',
  'Kharcha jodo',
  'Goals dekho',
  'Language badlo',
  'spent 450 on groceries',
  'save 30000 for Goa trip',
];

const makeWelcomeMessage = () => ({
  id: 'welcome',
  role: 'assistant',
  content: 'Namaste! Main hoon Munim jii, aapka personal finance dost.\n\nAap mujhse kis language me baat karna pasand karenge? / In which language are you comfortable talking?',
  cards: [
    {
      type: 'quick_replies',
      version: 1,
      data: {
        chips: [
          { label: 'Hinglish', text: 'Hinglish' },
          { label: 'English', text: 'English' },
          { label: 'हिंदी (Hindi)', text: 'हिंदी' },
        ],
      },
    },
  ],
  time: formatTime(),
});

const formatTime = (d = new Date()) => {
  try {
    return d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', hour12: true });
  } catch {
    return 'Just now';
  }
};

function FormattedText({ text }) {
  if (!text) return null;
  const lines = text.split('\n');
  return (
    <div className="space-y-1">
      {lines.map((line, lIdx) => {
        if (!line.trim()) return <div key={lIdx} className="h-1" />;
        const parts = line.split(/(\*\*.*?\*\*|\*.*?\*)/g);
        return (
          <p key={lIdx} className="leading-relaxed">
            {parts.map((part, pIdx) => {
              if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
                return (
                  <strong key={pIdx} className="font-semibold text-[#1E293B]">
                    {part.slice(2, -2)}
                  </strong>
                );
              }
              if (part.startsWith('*') && part.endsWith('*') && part.length >= 2) {
                return (
                  <em key={pIdx} className="italic text-[#475569]">
                    {part.slice(1, -1)}
                  </em>
                );
              }
              return part;
            })}
          </p>
        );
      })}
    </div>
  );
}

export default function Chat({ user, onRequireAuth }) {
  const [messages, setMessages] = useState([makeWelcomeMessage()]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isStreaming]);

  // Reset messages when user changes/logs out (ephemeral session)
  useEffect(() => {
    setMessages([makeWelcomeMessage()]);
  }, [user]);

  // Read Server-Sent Events stream
  const consumeStream = async (response) => {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    const assistantMsg = {
      id: nextMsgId(),
      role: 'assistant',
      content: '',
      cards: [],
      time: formatTime(),
    };

    setMessages((prev) => [...prev, assistantMsg]);

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop() || '';

      for (const block of lines) {
        if (!block.trim()) continue;

        let eventType = 'message';
        let dataStr = '';

        for (const line of block.split('\n')) {
          if (line.startsWith('event: ')) {
            eventType = line.slice(7).trim();
          } else if (line.startsWith('data: ')) {
            dataStr = line.slice(6).trim();
          }
        }

        if (!dataStr) continue;

        try {
          const parsed = JSON.parse(dataStr);

          if (eventType === 'card') {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, cards: [...m.cards, parsed] } : m
              )
            );
          } else if (eventType === 'token') {
            const tokenText = parsed.text || '';
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, content: m.content + tokenText } : m
              )
            );
          } else if (eventType === 'error') {
            const errorMsg = parsed.message || 'Error occurred';
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id
                  ? { ...m, content: (m.content ? m.content + '\n' : '') + `⚠️ ${errorMsg}` }
                  : m
              )
            );
          } else if (eventType === 'done') {
            // stream finished — nothing extra needed; the while loop will end on next read
          }
        } catch (e) {
          console.error('SSE parse error:', e, dataStr);
        }
      }
    }
  };

  const handleSendMessage = async (textToSend) => {
    const text = (textToSend || input).trim();
    if (!text || isStreaming) return;

    if (!user) {
      onRequireAuth();
      return;
    }

    const userMsg = {
      id: nextMsgId(),
      role: 'user',
      content: text,
      cards: [],
      time: formatTime(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setIsStreaming(true);

    try {
      const res = await fetch('/api/v1/chat/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: text }),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData?.error?.message || 'Failed to send message');
      }

      await consumeStream(res);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: nextMsgId(),
          role: 'assistant',
          content: `⚠️ ${err.message}`,
          cards: [],
        },
      ]);
    } finally {
      setIsStreaming(false);
    }
  };

  const handleCardAction = async (actionType, payload) => {
    if (!user) {
      onRequireAuth();
      return;
    }

    if (actionType === 'confirm') {
      setIsStreaming(true);
      try {
        const res = await fetch(`/api/v1/pending-actions/${payload.actionId}/confirm`, {
          method: 'POST',
        });
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData?.error?.message || 'Confirmation failed');
        }
        await consumeStream(res);
      } catch (err) {
        setMessages((prev) => [
          ...prev,
          {
            id: nextMsgId(),
            role: 'assistant',
            content: `⚠️ ${err.message}`,
            cards: [],
          },
        ]);
      } finally {
        setIsStreaming(false);
      }
    } else if (actionType === 'cancel') {
      try {
        await fetch(`/api/v1/pending-actions/${payload.actionId}/reject`, {
          method: 'POST',
        });
        setMessages((prev) => [
          ...prev,
          {
            id: nextMsgId(),
            role: 'assistant',
            content: 'Draft cancelled.',
            cards: [],
          },
        ]);
      } catch (e) {
        console.error(e);
      }
    } else if (actionType === 'send_text') {
      handleSendMessage(payload.text);
    }
  };

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[#FAFBFD] w-full overflow-hidden">
      {/* Scrollable messages container */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden">
        <div className="max-w-4xl mx-auto w-full p-4 sm:p-6 flex flex-col gap-4">
          {messages.map((msg) => (
            <div key={msg.id} className="w-full animate-fade-in">
              {msg.role === 'user' ? (
                <div className="flex items-start justify-end gap-3 w-full my-1.5">
                  {/* Timestamp on the left of user bubble */}
                  <span className="text-[12px] text-[#9AA5B5] font-normal select-none mt-2 flex-none whitespace-nowrap">
                    {msg.time || formatTime()}
                  </span>

                  {/* User Message Bubble */}
                  <div className="max-w-[78%] sm:max-w-[70%] bg-[#F5F6F8] text-[#334155] px-5 py-3 sm:px-6 sm:py-3.5 rounded-[22px] text-[15px] sm:text-[15.5px] leading-relaxed shadow-[0_1px_2px_rgba(0,0,0,0.02)] break-words font-normal">
                    <FormattedText text={msg.content} />
                  </div>

                  {/* User Avatar */}
                  <div className="flex-none mt-0.5">
                    <img
                      src="/user-avatar.svg"
                      alt={user?.display_name || 'You'}
                      title={user?.display_name || 'You'}
                      className="w-10 h-10 sm:w-11 sm:h-11 rounded-full object-cover shadow-[0_4px_12px_rgba(0,0,0,0.08)] border border-white"
                    />
                  </div>
                </div>
              ) : (
                <div className="flex flex-col gap-2.5 w-full my-1.5">
                  <div className="flex items-start justify-start gap-3 w-full">
                    {/* Munim jii Avatar */}
                    <div className="flex-none mt-0.5">
                      <img
                        src="/munim-avatar.svg"
                        alt="Munim jii"
                        title="Munim jii"
                        className="w-10 h-10 sm:w-11 sm:h-11 rounded-full object-cover shadow-[0_4px_12px_rgba(0,0,0,0.08)] border border-white"
                      />
                    </div>

                    {/* Assistant Message Bubble */}
                    {msg.content && (
                      <div className="max-w-[78%] sm:max-w-[70%] bg-[#EEF5FF] text-[#334155] px-5 py-3 sm:px-6 sm:py-3.5 rounded-[22px] text-[15px] sm:text-[15.5px] leading-relaxed shadow-[0_1px_2px_rgba(0,0,0,0.02)] break-words font-normal">
                        <FormattedText text={msg.content} />
                      </div>
                    )}

                    {/* Timestamp on the right of assistant bubble */}
                    <span className="text-[12px] text-[#9AA5B5] font-normal select-none mt-2 flex-none whitespace-nowrap">
                      {msg.time || formatTime()}
                    </span>
                  </div>

                  {/* Attached Cards */}
                  {msg.cards && msg.cards.length > 0 && (
                    <div className="flex flex-col gap-3 w-full pl-12 sm:pl-14">
                      {msg.cards.map((card, idx) => (
                        <CardRenderer
                          key={`${msg.id}-card-${idx}`}
                          card={card}
                          onAction={handleCardAction}
                        />
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {isStreaming && (
            <div className="flex items-center justify-start gap-3 w-full animate-fade-in my-1.5">
              <div className="flex-none">
                <img
                  src="/munim-avatar.svg"
                  alt="Munim jii"
                  className="w-10 h-10 sm:w-11 sm:h-11 rounded-full object-cover shadow-[0_4px_12px_rgba(0,0,0,0.08)] border border-white"
                />
              </div>
              <div className="bg-[#EEF5FF] text-[#475569] rounded-[22px] px-5 py-3 flex items-center gap-2.5 text-[14px] shadow-[0_1px_2px_rgba(0,0,0,0.02)]">
                <Loader2 size={16} className="animate-spin text-[#3B82F6]" />
                <span>Munim jii is thinking...</span>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      {/* Bottom Area: Quick Reply Chips + Input Pill */}
      <div className="border-t border-[#E8ECF2] bg-white/90 backdrop-blur-sm flex-none w-full shadow-[0_-4px_16px_rgba(0,0,0,0.02)] z-10">
        <div className="max-w-4xl mx-auto w-full px-4 py-3 sm:px-6 sm:py-3.5 flex flex-col gap-2.5">
          {/* Quick Chips Rail */}
          <div className="flex gap-2 overflow-x-auto no-scrollbar py-1 px-0.5">
            {STARTER_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => handleSendMessage(chip)}
                className="h-9 px-4 rounded-full border border-[#E2E8F0] bg-white hover:bg-[#EEF5FF] hover:border-[#93C5FD] hover:text-[#1D4ED8] text-[#334155] text-[13px] font-medium whitespace-nowrap transition-all shadow-xs flex-none active:scale-95 cursor-pointer flex items-center"
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
            className="relative flex items-center w-full"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Try: spent 450 on groceries or save 30000..."
              className="w-full h-[52px] sm:h-14 pl-5 sm:pl-6 pr-14 rounded-full border border-[#E2E8F0] bg-white text-[#1E293B] placeholder-[#94A3B8] text-[15px] sm:text-[16px] focus:outline-none focus:border-[#3B82F6] focus:ring-2 focus:ring-[#3B82F6]/15 transition-all shadow-xs"
            />

            <button
              type="submit"
              disabled={!input.trim() || isStreaming}
              aria-label="Send message"
              className="absolute right-2 top-1/2 -translate-y-1/2 w-9 h-9 sm:w-10 sm:h-10 rounded-full bg-[#1F6F54] hover:bg-[#185943] text-white flex items-center justify-center cursor-pointer disabled:opacity-30 disabled:hover:bg-[#1F6F54] transition-all active:scale-95 shadow-xs"
            >
              <ArrowUp size={19} strokeWidth={2.4} />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
