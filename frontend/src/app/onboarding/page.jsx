'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { Bot, SendHorizontal } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import useAuthStore from '@/store/useAuthStore';

export default function OnboardingPage() {
  const router = useRouter();
  const { clearFirstLogin, token } = useAuthStore();

  const [messages,  setMessages]  = useState([]);
  const [options,   setOptions]   = useState([]);   // [{label, text}]
  const [input,     setInput]     = useState('');
  const [loading,   setLoading]   = useState(false);
  const [isDone,    setIsDone]    = useState(false);
  const messagesEndRef = useRef(null);
  const hasInit = useRef(false); // 防止 StrictMode 双调

  // Zustand hydrate 完成后触发第一条请求
  useEffect(() => {
    if (token && !hasInit.current) {
      hasInit.current = true;
      sendMessage(null);
    }
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  const scrollBottom = () =>
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });

  useEffect(() => { scrollBottom(); }, [messages]);

  const addMessage = (role, text) =>
    setMessages(prev => [...prev, { role, text }]);

  const sendMessage = async (userText) => {
    if (loading) return;
    if (userText !== null) {
      addMessage('user', userText);
      setInput('');
    }
    setOptions([]);
    setLoading(true);

    try {
      const res = await fetch('/api/onboarding/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message: userText || '' }),
      });

      const done = res.headers.get('X-Onboarding-IsDone') === 'true';

      // SSE 流收集：\r 是换行占位符，[DONE] 是结束信号
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let reply = '';

      outer: while (true) {
        const { value, done: streamDone } = await reader.read();
        if (streamDone) break;
        const chunk = decoder.decode(value, { stream: true });
        for (const line of chunk.split('\n')) {
          if (!line.startsWith('data: ')) continue;
          const text = line.slice(6);
          if (text === '[DONE]') break outer;
          // '\\n' 是占位符，还原为真实换行
          reply += text === '\\n' ? '\n' : text;
        }
      }

      // 从正确换行的 reply 中解析 **A** /**B**/**C** 选项
      const optionRegex = /\*\*(A|B|C)\*\*\s+(.+)/g;
      const parsedOptions = [];
      let m;
      while ((m = optionRegex.exec(reply)) !== null) {
        parsedOptions.push({ key: m[1], text: m[2].trim() });
      }

      addMessage('assistant', reply);
      if (parsedOptions.length) setOptions(parsedOptions);

      if (done) {
        setIsDone(true);
        clearFirstLogin();
      }
    } catch (err) {
      addMessage('assistant', '网络异常，请稍后重试。');
    } finally {
      setLoading(false);
    }
  };

  const handleOption = (optText) => sendMessage(optText);

  const handleSend = () => {
    const text = input.trim();
    if (!text) return;
    sendMessage(text);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-violet-50 via-slate-50 to-indigo-50 flex flex-col items-center justify-center py-8 px-4">
      <div className="w-full max-w-xl flex flex-col bg-white rounded-2xl shadow-lg overflow-hidden" style={{ height: '80vh' }}>
        {/* Header */}
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-100 bg-gradient-to-r from-violet-600 to-indigo-600">
          <div className="w-9 h-9 rounded-xl bg-white/20 flex items-center justify-center">
            <Bot size={20} className="text-white" />
          </div>
          <div>
            <p className="text-white font-semibold text-sm">职橙 · 初始评估</p>
            <p className="text-violet-200 text-xs">根据你的回答定制专属 AI 陪伴风格</p>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
          {messages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={[
                'max-w-[80%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap',
                msg.role === 'user'
                  ? 'bg-violet-600 text-white rounded-br-sm'
                  : 'bg-slate-100 text-slate-800 rounded-bl-sm',
              ].join(' ')}>
                {msg.role === 'user' ? (
                  <span>{msg.text}</span>
                ) : (
                  <div className="prose prose-sm max-w-none prose-p:my-1 prose-strong:text-violet-700 prose-hr:my-2">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.text}
                    </ReactMarkdown>
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="bg-slate-100 px-4 py-2.5 rounded-2xl rounded-bl-sm">
                <div className="flex gap-1">
                  {[0, 1, 2].map(n => (
                    <span key={n} className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce"
                      style={{ animationDelay: `${n * 0.15}s` }} />
                  ))}
                </div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* 选项按钮组：独立成块，点击即选 */}
        {options.length > 0 && !isDone && (
          <div className="px-5 pb-3 pt-1 space-y-2 border-t border-slate-100">
            <p className="text-xs text-slate-400 pt-2">点击选项直接作答：</p>
            {options.map((opt) => (
              <button
                key={opt.key}
                onClick={() => handleOption(opt.key)}
                disabled={loading}
                className="w-full flex items-start gap-3 px-4 py-3 bg-white border border-violet-200 text-slate-700 rounded-xl text-sm hover:bg-violet-50 hover:border-violet-400 transition text-left disabled:opacity-50"
              >
                <span className="shrink-0 w-6 h-6 rounded-lg bg-violet-600 text-white text-xs font-bold flex items-center justify-center">{opt.key}</span>
                <span className="leading-relaxed">{opt.text}</span>
              </button>
            ))}
          </div>
        )}

        {/* 完成 CTA */}
        {isDone && (
          <div className="px-5 py-4 border-t border-slate-100 bg-violet-50 flex flex-col items-center gap-2">
            <p className="text-sm text-violet-700 font-medium">评估完成！你的专属 AI 陪伴风格已生成 🎉</p>
            <button
              onClick={() => router.push('/')}
              className="px-8 py-2.5 bg-gradient-to-r from-violet-600 to-indigo-600 text-white rounded-xl text-sm font-semibold hover:from-violet-700 hover:to-indigo-700 transition">
              开始使用
            </button>
          </div>
        )}

        {/* 输入框：支持自由输入，选项按钮已在上方 */}
        {!isDone && (
          <div className="px-4 py-3 border-t border-slate-100 flex gap-2">
            <input
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
              placeholder={options.length ? '或用自己的话回答…' : '输入回答…'}
              className="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-violet-400 focus:border-transparent"
            />
            <button
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="w-10 h-10 rounded-xl bg-violet-600 flex items-center justify-center text-white hover:bg-violet-700 disabled:opacity-40 transition">
              <SendHorizontal size={17} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
