import React, { useState, useEffect, useRef } from 'react';
import CardRenderer from './Cards/CardRenderer';
import { Send, Sparkles, Loader2 } from 'lucide-react';

const STARTER_CHIPS = [
  'Show dashboard',
  'spent 450 on groceries at dmart',
  'sabzi 200',
  'salary aaya 50000',
  'my goals',
];

export default function Chat({ user, onRequireAuth }) {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      content: 'Hello! I am Munim, your personal money assistant. How can I help you today?',
      cards: [
        {
          type: 'quick_replies',
          data: {
            chips: STARTER_CHIPS.map((c) => ({ label: c, text: c })),
          },
        },
      ],
    },
  ]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Read Server-Sent Events stream
  const consumeStream = async (response) => {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    const assistantMsg = {
      id: `msg-${Date.now()}`,
      role: 'assistant',
      content: '',
      cards: [],
    };

    setMessages((prev) => [...prev, assistantMsg]);

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop(); // keep remainder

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
      id: `user-${Date.now()}`,
      role: 'user',
      content: text,
      cards: [],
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
          id: `err-${Date.now()}`,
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
        const res = await fetch(`/api/v1/pending-actions/${payload.pending_action_id}/confirm`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ overrides: payload.overrides }),
        });
        if (!res.ok) throw new Error('Confirmation failed');
        await consumeStream(res);
      } catch (err) {
        console.error(err);
      } finally {
        setIsStreaming(false);
      }
      return;
    }

    if (actionType === 'reject') {
      try {
        await fetch(`/api/v1/pending-actions/${payload.pending_action_id}/reject`, {
          method: 'POST',
        });
      } catch (err) {
        console.error(err);
      }
      return;
    }

    if (actionType === 'quick_reply') {
      handleSendMessage(payload.text);
      return;
    }

    // Default chat action
    setIsStreaming(true);
    try {
      const res = await fetch('/api/v1/chat/actions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: actionType, ...payload }),
      });
      if (!res.ok) throw new Error('Action failed');
      await consumeStream(res);
    } catch (err) {
      console.error(err);
    } finally {
      setIsStreaming(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col justify-between max-w-2xl w-full mx-auto h-[calc(100vh-65px)] overflow-hidden">
      {/* Message feed */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          return (
            <div
              key={msg.id}
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'} space-y-2`}
            >
              {msg.content && (
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                    isUser
                      ? 'bg-gradient-to-r from-cyan-600 to-blue-600 text-white rounded-br-sm'
                      : 'bg-slate-800/90 text-slate-100 border border-white/10 rounded-bl-sm'
                  }`}
                >
                  {msg.content}
                </div>
              )}

              {msg.cards && msg.cards.length > 0 && (
                <div className="w-full space-y-2.5">
                  {msg.cards.map((card, cIdx) => (
                    <CardRenderer
                      key={cIdx}
                      card={card}
                      onAction={handleCardAction}
                    />
                  ))}
                </div>
              )}
            </div>
          );
        })}

        {isStreaming && (
          <div className="flex items-center gap-2 text-xs text-cyan-400 py-1">
            <Loader2 size={14} className="animate-spin" />
            <span>Munim is thinking...</span>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div className="p-3 border-t border-white/10 glass bg-slate-950/80">
        {/* Suggestion Chips */}
        <div className="flex gap-2 overflow-x-auto pb-2 scrollbar-none">
          {STARTER_CHIPS.map((chip, idx) => (
            <button
              key={idx}
              onClick={() => handleSendMessage(chip)}
              className="chip text-xs py-1 px-3 whitespace-nowrap shrink-0"
            >
              {chip}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSendMessage();
          }}
          className="flex items-center gap-2 pt-1"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isStreaming}
            placeholder="Type spending, e.g. 'spent 450 on groceries' or 'show dashboard'..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-white/10 text-white text-sm focus:outline-none focus:border-cyan-400 transition-colors placeholder:text-slate-500"
          />

          <button
            type="submit"
            disabled={!input.trim() || isStreaming}
            className="btn btn-primary p-2.5 rounded-xl disabled:opacity-40"
          >
            <Send size={16} />
          </button>
        </form>
      </div>
    </div>
  );
}

