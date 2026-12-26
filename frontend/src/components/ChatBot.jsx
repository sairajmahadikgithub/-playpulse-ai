import React, { useState, useRef, useEffect } from 'react';
import { chatQuery } from '../api.js';

const ABSTAIN_PHRASES = ['insufficient evidence', 'not enough review evidence'];

const isAbstentionText = (text) =>
  typeof text === 'string' &&
  ABSTAIN_PHRASES.some((p) => text.toLowerCase().includes(p));

export default function ChatBot({ packageName }) {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Ask me anything about the reviews — e.g. "What do users say about crashes?" or "What features are most requested?"',
      citations: [],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  async function handleSend() {
    const q = input.trim();
    if (!q || loading) return;
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    setLoading(true);
    try {
      const data = await chatQuery(q, packageName);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: data.answer ?? data.response ?? '',
          citations: data.citations ?? [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: 'Error: could not reach the backend.',
          citations: [],
          isError: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  const isAbstention = (text) => isAbstentionText(text);

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Ask Your Reviews</h2>

      {/* Message history */}
      <div className="border border-gray-800 rounded-lg bg-gray-950 h-[420px] overflow-y-auto p-4 space-y-3">
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${
                msg.role === 'user'
                  ? 'bg-white text-black'
                  : msg.isError
                  ? 'bg-gray-900 text-red-400 border border-gray-800'
                  : 'bg-gray-900 text-gray-200 border border-gray-800'
              }`}
            >
              {msg.role === 'assistant' && isAbstention(msg.text) ? (
                <span className="italic text-gray-500">{msg.text}</span>
              ) : (
                <span>{msg.text}</span>
              )}

              {/* Citations */}
              {msg.citations?.length > 0 && (
                <div className="mt-2 pt-2 border-t border-gray-700 space-y-1">
                  {msg.citations.map((c, ci) => (
                    <div key={ci} className="text-xs text-gray-500">
                      <span className="text-gray-600 font-medium mr-1">[#{c.id ?? c.review_id}]</span>
                      {c.snippet ?? c.text ?? ''}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-900 border border-gray-800 rounded-lg px-3 py-2 text-sm text-gray-500 animate-pulse">
              Thinking…
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input row */}
      <div className="flex gap-2">
        <input
          className="flex-1 bg-black border border-gray-700 rounded px-3 py-2 text-white placeholder-gray-500 text-sm focus:outline-none focus:border-gray-400"
          placeholder="Ask a question about your reviews…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={loading}
        />
        <button
          onClick={handleSend}
          disabled={loading || !input.trim()}
          className="bg-white text-black font-semibold px-4 py-2 rounded text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
        >
          Send
        </button>
      </div>
    </div>
  );
}
