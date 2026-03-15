/**
 * useChatStore.js — 聊天记录持久化 Store
 * 用 Zustand persist 将消息保存到 localStorage，切换页面/刷新后保留记录。
 * 消息按 userId 分组存储（messagesByUser），实现用户间的数据隔离。
 * timestamp 序列化为 ISO 字符串，读取时还原为 Date 对象。
 */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

const makeWelcomeMsg = () => ({
  id: 'welcome',
  role: 'assistant',
  content: '你好！我是你的职业规划伙伴 👋 今天感觉怎么样？先告诉我你的状态吧～',
  timestamp: new Date().toISOString(),
});

const useChatStore = create(
  persist(
    (set, get) => ({
      messagesByUser: {},   // { [userId]: ChatMessage[] }
      currentMood: '干劲满满',

      // 获取指定用户的消息列表（无记录时返回欢迎语）
      getMessages: (userId) => {
        const { messagesByUser } = get();
        return messagesByUser[userId] ?? [makeWelcomeMsg()];
      },

      // 追加消息（id 重复时忽略）
      addMessage: (userId, msg) => {
        const serialized = {
          ...msg,
          timestamp: msg.timestamp instanceof Date
            ? msg.timestamp.toISOString()
            : msg.timestamp,
        };
        set((state) => {
          const prev = state.messagesByUser[userId] ?? [makeWelcomeMsg()];
          if (prev.some((m) => m.id === serialized.id)) return state;
          return {
            messagesByUser: { ...state.messagesByUser, [userId]: [...prev, serialized] },
          };
        });
      },

      // 追加内容到最后一条消息（流式输出用）
      appendToLast: (userId, id, chunk) =>
        set((state) => {
          const prev = state.messagesByUser[userId] ?? [];
          return {
            messagesByUser: {
              ...state.messagesByUser,
              [userId]: prev.map((m) =>
                m.id === id ? { ...m, content: m.content + chunk } : m
              ),
            },
          };
        }),

      // 更新某条消息的内容（出错时覆写）
      updateMessage: (userId, id, content) =>
        set((state) => {
          const prev = state.messagesByUser[userId] ?? [];
          return {
            messagesByUser: {
              ...state.messagesByUser,
              [userId]: prev.map((m) =>
                m.id === id ? { ...m, content } : m
              ),
            },
          };
        }),

      setMood: (mood) => set({ currentMood: mood }),

      // 清空指定用户的记录（重置为欢迎语）
      clearMessages: (userId) =>
        set((state) => ({
          messagesByUser: {
            ...state.messagesByUser,
            [userId]: [makeWelcomeMsg()],
          },
        })),
    }),
    {
      name: 'career-companion-chat',
    }
  )
);

// 将 ISO 字符串 timestamp 还原为 Date，供组件使用
export function hydrateMessages(messages) {
  return messages.map((m) => ({
    ...m,
    timestamp: typeof m.timestamp === 'string' ? new Date(m.timestamp) : m.timestamp,
  }));
}

export default useChatStore;
