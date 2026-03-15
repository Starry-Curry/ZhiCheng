/**
 * useAuthStore.js — 全局用户认证状态（Zustand）
 * 存储: token, user_id, username, is_first_login
 * Token 持久化到 localStorage
 */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

const useAuthStore = create(
  persist(
    (set, get) => ({
      token:          null,
      userId:         null,
      username:       null,
      isFirstLogin:   false,
      userInfo:       null,   // 完整 UserPublic 对象

      // 登录成功后写入 store
      setAuth: ({ access_token, user_id, username, is_first_login }) => {
        set({
          token:        access_token,
          userId:       user_id,
          username:     username,
          isFirstLogin: is_first_login,
        });
      },

      // 更新详细用户信息（GET /auth/me 返回）
      setUserInfo: (info) => set({ userInfo: info }),

      // 标记已完成首次登录引导
      clearFirstLogin: () => set({ isFirstLogin: false }),

      // 登出
      logout: () => set({
        token: null, userId: null, username: null,
        isFirstLogin: false, userInfo: null,
      }),

      isLoggedIn: () => !!get().token,
    }),
    {
      name: 'career-companion-auth',  // localStorage key
      partialize: (state) => ({       // 只持久化认证字段
        token:        state.token,
        userId:       state.userId,
        username:     state.username,
        isFirstLogin: state.isFirstLogin,
      }),
    }
  )
);

export default useAuthStore;
