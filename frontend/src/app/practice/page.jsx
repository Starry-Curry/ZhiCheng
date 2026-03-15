'use client';

import { useEffect, useState } from 'react';
import { Swords, FileText, Presentation, Mic, ChevronRight } from 'lucide-react';
import { practiceAPI } from '@/lib/api';

const ICON_MAP = {
  interview: Mic,
  resume:    FileText,
  ppt:       Presentation,
};

export default function PracticePage() {
  const [overview, setOverview] = useState(null);
  const [loading,  setLoading]  = useState(true);

  useEffect(() => {
    practiceAPI.getOverview().then(d => {
      const raw = d.data ?? d;
      setOverview(raw);
    }).finally(() => setLoading(false));
  }, []);

  // 后端返回 { modules: [...] }，前端字段名 items 需适配
  const items = overview?.items ?? overview?.modules ?? [];

  return (
    <div className="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <div className="flex items-center gap-2 mb-2">
        <div className="w-9 h-9 rounded-xl bg-rose-100 flex items-center justify-center">
          <Swords size={18} className="text-rose-600" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-slate-800">求职实战</h1>
          <p className="text-xs text-slate-400">模拟面试 · 简历优化 · 作品集锦</p>
        </div>
      </div>

      {loading && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-40 bg-slate-100 rounded-2xl animate-pulse" />
          ))}
        </div>
      )}

      {!loading && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {items.map((item, i) => {
            // 后端字段：id, title, desc, icon(emoji), status, sessions_done
            const Icon = ICON_MAP[item.key ?? item.id] || Swords;
            const isComing = item.status === 'coming_soon';
            return (
              <div key={i} className={`bg-white rounded-2xl border border-slate-100 p-5 transition group cursor-pointer ${isComing ? 'opacity-60' : 'hover:shadow-md'}`}>
                <div className="w-12 h-12 rounded-2xl flex items-center justify-center mb-4 bg-rose-50 text-2xl">
                  {item.icon ?? <Swords size={22} className="text-rose-500" />}
                </div>
                <h3 className="font-semibold text-slate-800 mb-1">{item.title}</h3>
                <p className="text-xs text-slate-400 mb-4 line-clamp-3">{item.description ?? item.desc}</p>
                {item.sessions_done > 0 && (
                  <p className="text-xs text-slate-400 mb-2">已完成 {item.sessions_done} 次</p>
                )}
                <button
                  disabled={isComing}
                  className="flex items-center gap-1 text-sm font-medium text-rose-500 group-hover:text-rose-700 transition disabled:text-slate-400"
                >
                  {isComing ? '即将上线' : (item.action ?? '开始')} <ChevronRight size={14} />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {!loading && (overview?.tips ?? []).length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h2 className="text-sm font-semibold text-slate-700 mb-3">求职贴士</h2>
          <div className="space-y-2">
            {overview.tips.map((tip, i) => (
              <div key={i} className="flex items-start gap-2 text-sm text-slate-600">
                <span className="w-5 h-5 rounded-full bg-rose-100 text-rose-500 flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">
                  {i + 1}
                </span>
                {tip}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
