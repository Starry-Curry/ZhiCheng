'use client';

import { useEffect, useState } from 'react';
import { BookOpen, Play, Clock, Star } from 'lucide-react';
import { learningAPI } from '@/lib/api';

const TYPE_COLOR = {
  视频: 'bg-violet-50 text-violet-600',
  文档: 'bg-sky-50 text-sky-600',
  实战: 'bg-amber-50 text-amber-600',
};

export default function LearningPage() {
  const [resources, setResources] = useState([]);
  const [progress,  setProgress]  = useState([]);
  const [loading,   setLoading]   = useState(true);

  useEffect(() => {
    Promise.all([learningAPI.getResources(), learningAPI.getProgress()])
      .then(([r, p]) => {
        // 后端返回 { categories, featured, articles }，合并为一个列表展示
        const raw = r.data ?? r;
        const featured = Array.isArray(raw.featured) ? raw.featured.map(x => ({
          ...x, type: x.type === 'course' ? '课程' : x.type === 'workshop' ? '实战' : x.type
        })) : [];
        const articles = Array.isArray(raw.articles) ? raw.articles.map(x => ({ ...x, type: '文档' })) : [];
        setResources([...featured, ...articles]);
        // progress 后端返回标准对象，取 featured 中 progress>0 的项展示继续学习
        setProgress(featured.filter(x => x.progress > 0).map(x => ({ title: x.title, percent: x.progress })));
      }).finally(() => setLoading(false));
  }, []);

  return (
    <div className="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <div className="flex items-center gap-2 mb-2">
        <div className="w-9 h-9 rounded-xl bg-amber-100 flex items-center justify-center">
          <BookOpen size={18} className="text-amber-600" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-slate-800">学习专区</h1>
          <p className="text-xs text-slate-400">精选课程，提升核心竞争力</p>
        </div>
      </div>

      {/* 学习进度 */}
      {!loading && progress.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-100 p-5">
          <h2 className="text-sm font-semibold text-slate-700 mb-3">继续学习</h2>
          <div className="space-y-3">
            {progress.map((item, i) => (
              <div key={i} className="flex items-center gap-4">
                <div className="flex-1">
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-medium text-slate-700">{item.title}</span>
                    <span className="text-slate-400">{item.percent}%</span>
                  </div>
                  <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-amber-400 to-orange-400 rounded-full"
                      style={{ width: `${item.percent}%` }} />
                  </div>
                </div>
                <button className="px-3 py-1.5 rounded-lg bg-amber-50 text-amber-600 text-xs font-medium hover:bg-amber-100 transition flex items-center gap-1">
                  <Play size={10} /> 继续
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 资源卡片 */}
      {loading && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-40 bg-slate-100 rounded-2xl animate-pulse" />
          ))}
        </div>
      )}
      {!loading && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {resources.map((res, i) => (
            <div key={i} className="bg-white rounded-2xl border border-slate-100 p-5 hover:shadow-md transition">
              <div className="flex items-center justify-between mb-3">
                <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${TYPE_COLOR[res.type] ?? 'bg-slate-50 text-slate-500'}`}>
                  {res.type}
                </span>
                <div className="flex items-center gap-0.5 text-amber-400">
                  <Star size={11} fill="currentColor" />
                  <span className="text-xs text-slate-500">{res.rating ?? '4.8'}</span>
                </div>
              </div>
              <h3 className="font-semibold text-slate-800 text-sm mb-1 line-clamp-2">{res.title}</h3>
              <p className="text-xs text-slate-400 mb-3 line-clamp-2">{res.description}</p>
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span className="flex items-center gap-1"><Clock size={11} /> {res.duration}</span>
                <button className="text-amber-600 font-medium hover:text-amber-700">立即学习 →</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
