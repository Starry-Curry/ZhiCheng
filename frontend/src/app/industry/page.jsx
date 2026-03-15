'use client';

import { useEffect, useState } from 'react';
import { BarChart2, TrendingUp, BookOpen, ExternalLink } from 'lucide-react';
import { industryAPI } from '@/lib/api';

export default function IndustryPage() {
  const [list,     setList]     = useState([]);
  const [selected, setSelected] = useState(null);
  const [articles, setArticles] = useState([]);
  const [loading,  setLoading]  = useState(true);

  useEffect(() => {
    industryAPI.getList().then(d => {
      const arr = d.data ?? d;
      setList(arr);
      if (arr.length) selectIndustry(arr[0].id);
    }).catch(() => setLoading(false));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const selectIndustry = (id) => {
    setSelected(id);
    setLoading(true);
    industryAPI.getArticles(id).then(d => {
      setArticles(d.data ?? d);
    }).finally(() => setLoading(false));
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <div className="flex items-center gap-2 mb-6">
        <div className="w-9 h-9 rounded-xl bg-sky-100 flex items-center justify-center">
          <BarChart2 size={18} className="text-sky-600" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-slate-800">行业咨询</h1>
          <p className="text-xs text-slate-400">洞察行业趋势，掌握就业先机</p>
        </div>
      </div>

      <div className="flex gap-5">
        {/* 侧边行业列表 */}
        <div className="w-44 shrink-0 space-y-1">
          {list.map(item => (
            <button key={item.id} onClick={() => selectIndustry(item.id)}
              className={`w-full text-left px-4 py-2.5 rounded-xl text-sm font-medium transition ${
                selected === item.id
                  ? 'bg-sky-50 text-sky-700 border border-sky-200'
                  : 'text-slate-600 hover:bg-slate-50'
              }`}>
              {item.name}
            </button>
          ))}
        </div>

        {/* 文章列表 */}
        <div className="flex-1 space-y-4">
          {loading && Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-24 bg-slate-100 rounded-2xl animate-pulse" />
          ))}
          {!loading && articles.map((a, i) => (
            <article key={i} className="bg-white rounded-2xl border border-slate-100 p-5 hover:shadow-md transition">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs px-2 py-0.5 bg-sky-50 text-sky-600 rounded-full font-medium">{a.tag ?? '深度'}</span>
                    <span className="text-xs text-slate-400">{a.date}</span>
                  </div>
                  <h3 className="font-semibold text-slate-800 text-sm mb-1">{a.title}</h3>
                  <p className="text-xs text-slate-400 line-clamp-2">{a.summary}</p>
                </div>
                <div className="flex items-center gap-1 text-xs text-slate-400 shrink-0">
                  <TrendingUp size={12} />
                  热度 {a.heat ?? '--'}
                </div>
              </div>
              <div className="flex items-center gap-4 mt-3 pt-3 border-t border-slate-50">
                <span className="flex items-center gap-1 text-xs text-slate-400">
                  <BookOpen size={11} /> {a.read_time ?? '5 分钟'} 阅读
                </span>
                <button className="flex items-center gap-1 text-xs text-sky-500 hover:text-sky-700 ml-auto">
                  阅读全文 <ExternalLink size={11} />
                </button>
              </div>
            </article>
          ))}
        </div>
      </div>
    </div>
  );
}
