'use client';

import { useEffect } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import Navbar from './Navbar';
import useAuthStore from '@/store/useAuthStore';

const PUBLIC_PATHS = ['/login', '/register', '/onboarding'];

export default function ClientLayout({ children }) {
  const pathname   = usePathname();
  const router     = useRouter();
  const { isLoggedIn, logout } = useAuthStore();

  // 客户端鉴权守卫：Zustand 水化后若 token 为空且不在公开页，清理并跳转登录
  useEffect(() => {
    const isPublic = PUBLIC_PATHS.some(p => pathname.startsWith(p));
    if (!isPublic && !isLoggedIn()) {
      // 清除可能残留的 Cookie
      document.cookie = 'auth_token=; path=/; max-age=0';
      logout();
      router.replace('/login');
    }
  }, [pathname]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      <Navbar />
      <main className="pt-14">{children}</main>
    </>
  );
}
