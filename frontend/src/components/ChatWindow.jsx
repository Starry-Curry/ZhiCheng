/**
 * ChatWindow.jsx — 主聊天窗口组件
 *
 * 功能：
 *   1. 顶部情绪指示灯（MoodIndicator）：可切换三种情绪状态
 *   2. 聊天消息列表：区分用户/AI 气泡，支持时间戳
 *   3. 流式打字机效果：通过 ReadableStream 接收 SSE 数据，逐字显示 AI 回复
 *   4. 输入框：支持 Enter 发送（Shift+Enter 换行）
 *   5. 加载/推理状态指示器：显示"AI 思考中…"三点动画
 *
 * 数据流：
 *   用户输入 → POST /api/chat（含情绪状态）
 *   → SSE StreamingResponse → ReadableStream Reader
 *   → 逐字 append 到最后一条 AI 消息 → 渲染打字机效果
 *
 * 状态管理（全在本地 useState，无需 Redux）：
 *   messages      : 所有消息列表 [{id, role, content, timestamp}]
 *   inputValue    : 输入框当前值
 *   currentMood   : 当前情绪状态（同步给 MoodIndicator）
 *   isStreaming    : AI 是否正在输出流式回复
 *   isThinking    : 等待第一个 token 到来的"思考中"状态
 */

'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { Send, Bot, User, Sparkles, Trash2 } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import MoodIndicator from './MoodIndicator';
import useChatStore, { hydrateMessages } from '@/store/useChatStore';

// 最大保留的对话历史条数（发给后端，控制 Token 消耗）
const MAX_HISTORY_TO_SEND = 10;

/**
 * 生成消息唯一 ID
 */
let msgIdCounter = 0;
const genId = () => `msg_${Date.now()}_${++msgIdCounter}`;

/**
 * 格式化时间戳
 */
const formatTime = (date) =>
  date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });

/**
 * @param {Object} props
 * @param {string} props.userId - 当前用户 ID
 */
export default function ChatWindow({ userId }) {
  // ---- 持久化 store ---- //
  const {
    getMessages,
    addMessage, appendToLast, updateMessage,
    currentMood, setMood, clearMessages,
  } = useChatStore();
  const messages = hydrateMessages(getMessages(userId));

  // ---- 局部临时状态 ---- //
  const [inputValue, setInputValue]  = useState('');
  const [isStreaming, setIsStreaming] = useState(false);  // AI 正在流式输出
  const [isThinking, setIsThinking]  = useState(false);  // 等待第一个 token

  // ---- Refs ---- //
  const messagesEndRef = useRef(null);   // 自动滚动锚点
  const textareaRef    = useRef(null);   // 输入框 ref（自动聚焦）
  const abortCtrlRef   = useRef(null);   // AbortController（用于中断流式请求）

  // ---- 自动滚动到底部 ---- //
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // ---- 发送消息核心逻辑 ---- //
  const sendMessage = useCallback(async () => {
    const text = inputValue.trim();
    if (!text || isStreaming) return;

    // 1. 立即将用户消息渲染到界面
    const userMsg = {
      id: genId(),
      role: 'user',
      content: text,
      timestamp: new Date(),
    };
    addMessage(userId, userMsg);
    setInputValue('');
    setIsThinking(true);

    // 2. 预先插入一条空的 AI 消息气泡（稍后用流式内容填充）
    const aiMsgId = genId();
    addMessage(userId, { id: aiMsgId, role: 'assistant', content: '', timestamp: new Date() });

    // 3. 构造发给后端的对话历史（最近 N 条，排除刚插入的空 AI 消息）
    const historyToSend = messages
      .filter((m) => m.role === 'user' || (m.role === 'assistant' && m.content))
      .slice(-MAX_HISTORY_TO_SEND)
      .map((m) => ({ role: m.role, content: m.content }));

    // 4. 发起 SSE 流式请求
    abortCtrlRef.current = new AbortController();

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: abortCtrlRef.current.signal,
        body: JSON.stringify({
          user_id: userId,
          message: text,
          current_emotion: currentMood,
          chat_history: historyToSend,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      // 5. 读取 SSE 流
      const reader  = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let   buffer  = '';

      setIsThinking(false);
      setIsStreaming(true);

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // SSE 数据按 \n\n 分割
        const lines = buffer.split('\n\n');
        buffer = lines.pop() ?? '';   // 最后一段可能不完整，保留到下一次拼接

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const chunk = line.slice(6);   // 去掉 "data: " 前缀

          if (chunk === '[DONE]') {
            // 流式输出结束
            setIsStreaming(false);
            break;
          }

          // 将 chunk 追加到 AI 消息内容
          appendToLast(userId, aiMsgId, chunk);
        }
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        // 用户主动中断，不做任何提示
        return;
      }
      console.error('[ChatWindow] 请求失败:', err);
      // 将错误信息写入 AI 消息气泡
      updateMessage(userId, aiMsgId, '抱歉，好像网络出了点问题，稍后再试试？😅');
    } finally {
      setIsThinking(false);
      setIsStreaming(false);
      textareaRef.current?.focus();
    }
  }, [inputValue, isStreaming, messages, userId, currentMood, addMessage, appendToLast, updateMessage]);

  // ---- 键盘事件处理 ---- //
  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    },
    [sendMessage]
  );

  // ---- 中断流式输出 ---- //
  const handleAbort = () => {
    abortCtrlRef.current?.abort();
    setIsStreaming(false);
    setIsThinking(false);
  };

  // ---- 渲染单条消息气泡 ---- //
  const renderMessage = (msg) => {
    const isAI = msg.role === 'assistant';

    return (
      <div
        key={msg.id}
        className={[
          'flex gap-3 animate-fade-in-up',
          isAI ? 'flex-row' : 'flex-row-reverse',
        ].join(' ')}
      >
        {/* 头像 */}
        <div
          className={[
            'w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5',
            isAI
              ? 'bg-gradient-to-br from-violet-500 to-indigo-600 text-white'
              : 'bg-gradient-to-br from-slate-400 to-slate-500 text-white',
          ].join(' ')}
        >
          {isAI ? <Bot size={16} /> : <User size={16} />}
        </div>

        {/* 消息体 */}
        <div className={['flex flex-col gap-1 max-w-[75%]', isAI ? 'items-start' : 'items-end'].join(' ')}>
          <div
            className={[
              'px-4 py-2.5 rounded-2xl text-sm leading-relaxed break-words',
              isAI
                ? 'bg-white text-slate-800 shadow-sm border border-slate-100 rounded-tl-sm prose prose-sm prose-slate max-w-none'
                : 'bg-gradient-to-br from-violet-500 to-indigo-600 text-white rounded-tr-sm whitespace-pre-wrap',
            ].join(' ')}
          >
            {isAI ? (
              <>
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    // 链接新标签页打开
                    a: ({ node, ...props }) => (
                      <a {...props} target="_blank" rel="noopener noreferrer" />
                    ),
                    // 代码块样式
                    code: ({ node, inline, className, children, ...props }) =>
                      inline ? (
                        <code className="bg-slate-100 text-violet-700 rounded px-1 py-0.5 text-xs font-mono" {...props}>
                          {children}
                        </code>
                      ) : (
                        <code className="block bg-slate-50 rounded-lg p-3 text-xs font-mono overflow-x-auto" {...props}>
                          {children}
                        </code>
                      ),
                  }}
                >
                  {msg.content}
                </ReactMarkdown>
                {/* 流式输出时，在最后一条 AI 消息末尾显示光标 */}
                {isStreaming && msg.id === messages[messages.length - 1]?.id && (
                  <span className="inline-block w-0.5 h-4 bg-violet-500 ml-0.5 align-middle animate-typing-cursor" />
                )}
              </>
            ) : (
              <>
                {msg.content}
              </>
            )}
          </div>
          <span className="text-[10px] text-slate-400">
            {formatTime(msg.timestamp)}
          </span>
        </div>
      </div>
    );
  };

  // ---- 渲染"AI 思考中"占位动画 ---- //
  const renderThinking = () => (
    <div className="flex gap-3 animate-fade-in-up">
      <div className="w-8 h-8 rounded-full bg-gradient-to-br from-violet-500 to-indigo-600 text-white flex items-center justify-center flex-shrink-0">
        <Bot size={16} />
      </div>
      <div className="px-4 py-3 bg-white rounded-2xl rounded-tl-sm shadow-sm border border-slate-100">
        <div className="flex gap-1 items-center">
          <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:0ms]" />
          <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:150ms]" />
          <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:300ms]" />
        </div>
      </div>
    </div>
  );

  // ================================================================ //
  //  主渲染                                                           //
  // ================================================================ //
  return (
    <div className="flex flex-col w-full max-w-2xl h-[90vh] bg-white rounded-3xl shadow-xl overflow-hidden border border-slate-100">

      {/* ---- 顶部栏 ---- */}
      <div className="flex flex-col gap-3 px-5 py-4 bg-gradient-to-r from-violet-50 to-indigo-50 border-b border-slate-100">
        {/* 标题行 */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center">
              <Sparkles size={16} className="text-white" />
            </div>
            <div>
              <h1 className="text-sm font-semibold text-slate-800">职业规划伙伴</h1>
              <p className="text-xs text-slate-500">你的专属 AI 陪伴助手</p>
            </div>
          </div>
          {/* 在线状态 + 清空按钮 */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5 text-xs text-emerald-600">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              在线
            </div>
            <button
              onClick={() => clearMessages(userId)}
              title="清空聊天记录"
              className="flex items-center gap-1 text-xs text-slate-400 hover:text-red-400 transition-colors"
            >
              <Trash2 size={12} />
              清空
            </button>
          </div>
        </div>

        {/* 情绪指示灯组件 */}
        <MoodIndicator
          userId={userId}
          currentMood={currentMood}
          onMoodChange={setMood}
        />
      </div>

      {/* ---- 消息列表区域 ---- */}
      <div className="flex-1 overflow-y-auto px-5 py-4 flex flex-col gap-4 chat-scroll">
        {messages.map(renderMessage)}
        {/* AI 思考中动画：等待第一个 token 时显示 */}
        {isThinking && renderThinking()}
        {/* 自动滚动锚点 */}
        <div ref={messagesEndRef} />
      </div>

      {/* ---- 输入区域 ---- */}
      <div className="px-4 py-3 border-t border-slate-100 bg-white">
        <div className="flex gap-2 items-end bg-slate-50 rounded-2xl px-4 py-2 border border-slate-200 focus-within:border-violet-300 focus-within:ring-2 focus-within:ring-violet-100 transition-all">
          {/* 多行输入框 */}
          <textarea
            ref={textareaRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="说点什么…（Enter 发送，Shift+Enter 换行）"
            rows={1}
            disabled={isStreaming || isThinking}
            className={[
              'flex-1 bg-transparent resize-none outline-none text-sm text-slate-800',
              'placeholder:text-slate-400 max-h-32 overflow-y-auto',
              'disabled:opacity-50 disabled:cursor-not-allowed py-1',
            ].join(' ')}
            style={{
              // 自适应高度：内容增多时自动扩展，最多 8 行
              height: 'auto',
              minHeight: '24px',
            }}
            onInput={(e) => {
              e.target.style.height = 'auto';
              e.target.style.height = `${Math.min(e.target.scrollHeight, 128)}px`;
            }}
          />

          {/* 发送/中断按钮 */}
          {isStreaming ? (
            // 流式输出中：显示中断按钮
            <button
              onClick={handleAbort}
              className="w-8 h-8 rounded-full bg-red-100 text-red-500 flex items-center justify-center flex-shrink-0 hover:bg-red-200 transition-colors"
              title="停止生成"
            >
              <span className="w-3 h-3 bg-red-500 rounded-sm" />
            </button>
          ) : (
            // 正常状态：发送按钮
            <button
              onClick={sendMessage}
              disabled={!inputValue.trim() || isThinking}
              className={[
                'w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 transition-all',
                inputValue.trim() && !isThinking
                  ? 'bg-gradient-to-br from-violet-500 to-indigo-600 text-white hover:scale-105 shadow-sm'
                  : 'bg-slate-200 text-slate-400 cursor-not-allowed',
              ].join(' ')}
              title="发送（Enter）"
            >
              <Send size={14} />
            </button>
          )}
        </div>

        {/* 底部提示文字 */}
        <p className="text-center text-[10px] text-slate-300 mt-2">
          AI 生成内容仅供参考，重要决策请结合自身实际情况
        </p>
      </div>
    </div>
  );
}
