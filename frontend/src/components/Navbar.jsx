'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import {
  Bot, BookOpen, Briefcase, BarChart2, Swords,
  User, LogOut, ChevronDown
} from 'lucide-react';
import useAuthStore from '@/store/useAuthStore';

const NAV_ITEMS = [
  { href: '/chat',     label: 'AI 陪伴',  icon: Bot },
  { href: '/industry', label: '行业咨询', icon: BarChart2 },
  { href: '/jobs',     label: '职位匹配', icon: Briefcase },
  { href: '/learning', label: '学习专区', icon: BookOpen },
  { href: '/practice', label: '求职实战', icon: Swords },
];

export default function Navbar() {
  const pathname  = usePathname();
  const router    = useRouter();
  const { username, logout, isLoggedIn } = useAuthStore();
  const [menuOpen, setMenuOpen] = useState(false);
  const [mounted,  setMounted]  = useState(false);

  useEffect(() => setMounted(true), []);

  const handleLogout = () => {
    logout();
    router.push('/login');
    setMenuOpen(false);
  };

  // SSR 阶段 / 未水化：返回与服务端一致的最小导航栏，避免 hydration 不匹配
  if (!mounted) {
    return (
      <nav className="fixed top-0 left-0 right-0 z-50 bg-white border-b border-slate-100 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 font-bold text-violet-600 text-base">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center">
              <Bot size={15} className="text-white" />
            </div>
            职橙
          </Link>
        </div>
      </nav>
    );
  }

  // 客户端水化完成后，根据登录状态渲染对应导航栏
  if (!isLoggedIn()) {
    return (
      <nav className="fixed top-0 left-0 right-0 z-50 bg-white border-b border-slate-100 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 font-bold text-violet-600 text-base">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center">
              <Bot size={15} className="text-white" />
            </div>
            职橙
          </Link>
          <Link href="/login" className="text-sm text-slate-600 hover:text-violet-600 transition">登录</Link>
        </div>
      </nav>
    );
  }

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-white border-b border-slate-100 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
        {/* Logo */}
        <Link href="/" className="flex items-center gap-2 font-bold text-violet-600 text-base">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center">
            <Bot size={15} className="text-white" />
          </div>
          职橙
        </Link>

        {/* 导航项 */}
        <div className="hidden md:flex items-center gap-1">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={[
                  'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
                  active
                    ? 'bg-violet-50 text-violet-700'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-800',
                ].join(' ')}
              >
                <Icon size={15} />
                {label}
              </Link>
            );
          })}
        </div>

        {/* 用户头像/菜单 */}
        <div className="relative">
          <button
            onClick={() => setMenuOpen(v => !v)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <div className="w-7 h-7 rounded-full bg-gradient-to-br from-violet-400 to-indigo-500 flex items-center justify-center text-white text-xs font-bold">
              {username?.[0]?.toUpperCase() || 'U'}
            </div>
            <span className="hidden sm:block">{username}</span>
            <ChevronDown size={14} className={`transition-transform ${menuOpen ? 'rotate-180' : ''}`} />
          </button>

          {menuOpen && (
            <div className="absolute right-0 top-full mt-1 w-40 bg-white border border-slate-100 rounded-xl shadow-lg py-1 z-50">
              <Link
                href="/profile"
                onClick={() => setMenuOpen(false)}
                className="flex items-center gap-2 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
              >
                <User size={14} /> 个人中心
              </Link>
              <hr className="my-1 border-slate-100" />
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-4 py-2 text-sm text-red-500 hover:bg-red-50"
              >
                <LogOut size={14} /> 退出登录
              </button>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}
