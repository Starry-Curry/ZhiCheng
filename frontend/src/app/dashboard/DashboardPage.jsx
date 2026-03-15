'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Bot, BarChart2, Briefcase, BookOpen, Swords,
  CalendarDays, CheckSquare, Newspaper, Trophy, TrendingUp,
} from 'lucide-react';
import {
  RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer,
} from 'recharts';
import useAuthStore from '@/store/useAuthStore';
import { dashboardAPI } from '@/lib/api';

/* ── 快捷入口 ── */
const QUICK_ENTRIES = [
  { href: '/chat',     label: 'AI 陪伴',  icon: Bot,       color: 'from-violet-500 to-indigo-500' },
  { href: '/industry', label: '行业咨询', icon: BarChart2,  color: 'from-sky-400 to-blue-500' },
  { href: '/jobs',     label: '职位匹配', icon: Briefcase,  color: 'from-emerald-400 to-teal-500' },
  { href: '/learning', label: '学习专区', icon: BookOpen,   color: 'from-amber-400 to-orange-500' },
  { href: '/practice', label: '求职实战', icon: Swords,     color: 'from-rose-400 to-pink-500' },
];

/* ── Skeleton ── */
const Skeleton = ({ className }) => (
  <div className={`animate-pulse bg-slate-100 rounded-xl ${className}`} />
);

export default function DashboardPage() {
  const { username } = useAuthStore();
  const [stats,    setStats]    = useState(null);
  const [tasks,    setTasks]    = useState([]);
  const [calendar, setCalendar] = useState([]);
  const [news,     setNews]     = useState([]);
  const [jobs,     setJobs]     = useState([]);
  const [ready,    setReady]    = useState(false);

  useEffect(() => {
    Promise.all([
      dashboardAPI.getStats(),
      dashboardAPI.getTasks(),
      dashboardAPI.getCalendar(),
      dashboardAPI.getNews(),
      dashboardAPI.getJobs(),
    ]).then(([s, t, c, n, j]) => {
      setStats(s.data ?? s);
      // tasks 后端返回 { summary, items }，取 items 数组
      const rawTasks = t.data ?? t;
      setTasks(Array.isArray(rawTasks) ? rawTasks : (rawTasks.items ?? []));
      // calendar 补冲 month/day 展示字段
      const rawCal = (c.data ?? c);
      setCalendar(Array.isArray(rawCal) ? rawCal.map(ev => {
        const d = new Date(ev.date);
        return { ...ev, month: `${d.getMonth() + 1}月`, day: d.getDate() };
      }) : []);
      setNews(Array.isArray(n.data ?? n) ? (n.data ?? n) : []);
      setJobs(Array.isArray(j.data ?? j) ? (j.data ?? j) : []);
      setReady(true);
    }).catch(() => setReady(true));
  }, []);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? '早上好' : hour < 18 ? '下午好' : '晚上好';

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6">
      {/* 欢迎横幅 */}
      <div className="bg-gradient-to-r from-violet-600 to-indigo-600 rounded-2xl px-6 py-5 text-white flex items-center justify-between">
        <div>
          <p className="text-violet-200 text-sm">{greeting}！</p>
          <h2 className="text-xl font-bold mt-0.5">{username}，今天也要加油哦 💪</h2>
          <p className="text-violet-200 text-xs mt-1">与 AI 伴侣聊聊你的职业困惑，迈出下一步</p>
        </div>
        <Link href="/chat"
          className="hidden sm:flex items-center gap-2 px-4 py-2.5 bg-white/10 hover:bg-white/20 border border-white/30 rounded-xl text-sm font-medium transition">
          <Bot size={16} /> 开始对话
        </Link>
      </div>

      {/* 5 个快捷入口 */}
      <div className="grid grid-cols-5 gap-3">
        {QUICK_ENTRIES.map(({ href, label, icon: Icon, color }) => (
          <Link key={href} href={href}
            className="flex flex-col items-center gap-2 p-4 bg-white rounded-2xl shadow-xs border border-slate-100 hover:shadow-md hover:-translate-y-0.5 transition group">
            <div className={`w-10 h-10 rounded-xl bg-gradient-to-br ${color} flex items-center justify-center`}>
              <Icon size={18} className="text-white" />
            </div>
            <span className="text-xs font-medium text-slate-600 group-hover:text-violet-600 transition">{label}</span>
          </Link>
        ))}
      </div>

      {/* 主内容区 3列 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* 左：日历 */}
        <div className="bg-white rounded-2xl border border-slate-100 p-5 space-y-3">
          <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm">
            <CalendarDays size={16} className="text-violet-500" /> 近期日程
          </div>
          {!ready && <Skeleton className="h-24" />}
          {ready && calendar.length === 0 && <p className="text-xs text-slate-400">暂无日程</p>}
          {ready && calendar.slice(0, 5).map((ev, i) => (
            <div key={i} className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-violet-50 flex flex-col items-center justify-center shrink-0">
                <span className="text-xs text-violet-400 leading-none">{ev.month ?? ''}</span>
                <span className="text-base font-bold text-violet-700 leading-none">{ev.day ?? ''}</span>
              </div>
              <div className="pt-0.5">
                <p className="text-sm font-medium text-slate-700">{ev.title}</p>
                <p className="text-xs text-slate-400">{ev.time ?? ev.date}</p>
              </div>
            </div>
          ))}
        </div>

        {/* 中：任务 + 雷达 */}
        <div className="space-y-4">
          {/* 任务 */}
          <div className="bg-white rounded-2xl border border-slate-100 p-5">
            <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm mb-3">
              <CheckSquare size={16} className="text-emerald-500" /> 待办任务
            </div>
            {!ready && <Skeleton className="h-20" />}
            {ready && tasks.slice(0, 4).map((t, i) => {
              const isDone = t.done || t.status === 'done';
              return (
              <div key={i} className="flex items-center gap-3 mb-2.5 last:mb-0">
                <div className={`w-2 h-2 rounded-full shrink-0 ${isDone ? 'bg-emerald-400' : 'bg-slate-200'}`} />
                <div className="flex-1 min-w-0">
                  <p className={`text-sm truncate ${isDone ? 'line-through text-slate-400' : 'text-slate-700'}`}>{t.title}</p>
                  {t.progress != null && !isDone && (
                    <div className="mt-1 h-1 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-violet-400 to-indigo-400 rounded-full"
                        style={{ width: `${t.progress}%` }} />
                    </div>
                  )}
                </div>
                {t.tag && (
                  <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-400 shrink-0">{t.tag}</span>
                )}
              </div>
              );
            })}
          </div>

          {/* 雷达图 */}
          <div className="bg-white rounded-2xl border border-slate-100 p-5">
            <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm mb-2">
              <TrendingUp size={16} className="text-indigo-500" /> 能力雷达
            </div>
            {!ready && <Skeleton className="h-40" />}
            {ready && stats?.radar && stats.radar.length > 0 && (
              <>
                <ResponsiveContainer width="100%" height={160}>
                  <RadarChart data={stats.radar} margin={{ top: 5, right: 20, bottom: 5, left: 20 }}>
                    <PolarGrid stroke="#e2e8f0" />
                    <PolarAngleAxis dataKey="subject" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Radar dataKey="value" stroke="#7c3aed" fill="#7c3aed" fillOpacity={0.25} />
                  </RadarChart>
                </ResponsiveContainer>
                <p className="text-[10px] text-slate-400 text-center mt-1">
                  数据来源：AI 对话提取（仅供参考）
                </p>
              </>
            )}
            {ready && (!stats?.radar || stats.radar.length === 0) && (
              <div className="flex flex-col items-center justify-center h-36 gap-2">
                <TrendingUp size={28} className="text-slate-200" />
                <p className="text-xs text-slate-400 text-center">暂无技能标签</p>
                <p className="text-xs text-slate-400 text-center">与 AI 多聊几次，能力雷达将自动生成 ✨</p>
              </div>
            )}
          </div>
        </div>

        {/* 右：资讯 + Offer */}
        <div className="space-y-4">
          {/* 资讯 */}
          <div className="bg-white rounded-2xl border border-slate-100 p-5">
            <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm mb-3">
              <Newspaper size={16} className="text-sky-500" /> 行业动态
            </div>
            {!ready && <Skeleton className="h-28" />}
            {ready && news.slice(0, 3).map((n, i) => (
              <div key={i} className="flex gap-3 mb-3 last:mb-0">
                <div className="w-10 h-10 rounded-xl bg-sky-50 flex items-center justify-center shrink-0 text-sky-600 font-bold text-sm">
                  {i + 1}
                </div>
                <div>
                  <p className="text-sm font-medium text-slate-700 line-clamp-2">{n.title}</p>
                  <p className="text-xs text-slate-400 mt-0.5">{n.source ?? ''} · {n.date ?? ''}</p>
                </div>
              </div>
            ))}
          </div>

          {/* Offer */}
          <div className="bg-white rounded-2xl border border-slate-100 p-5">
            <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm mb-3">
              <Trophy size={16} className="text-amber-500" /> 推荐职位
            </div>
            {!ready && <Skeleton className="h-24" />}
            {ready && jobs.slice(0, 3).map((j, i) => (
              <Link key={i} href="/jobs"
                className="flex items-center justify-between mb-3 last:mb-0 group">
                <div>
                  <p className="text-sm font-medium text-slate-700 group-hover:text-violet-600 transition">{j.title}</p>
                  <p className="text-xs text-slate-400">{j.company} · {j.location}</p>
                </div>
                <span className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full shrink-0">
                  {j.salary}
                </span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
