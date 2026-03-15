'use client';

import { useEffect, useState } from 'react';
import { Briefcase, MapPin, DollarSign, Building2 } from 'lucide-react';
import { jobsAPI } from '@/lib/api';

export default function JobsPage() {
  const [jobs,    setJobs]    = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    jobsAPI.getRecommendations().then(d => {
      setJobs(d.data ?? d);
    }).finally(() => setLoading(false));
  }, []);

  return (
    <div className="max-w-5xl mx-auto px-4 py-6">
      <div className="flex items-center gap-2 mb-6">
        <div className="w-9 h-9 rounded-xl bg-emerald-100 flex items-center justify-center">
          <Briefcase size={18} className="text-emerald-600" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-slate-800">职位匹配</h1>
          <p className="text-xs text-slate-400">基于你的画像智能推荐岗位</p>
        </div>
      </div>

      {loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-36 bg-slate-100 rounded-2xl animate-pulse" />
          ))}
        </div>
      )}

      {!loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {jobs.map((job, i) => (
            <div key={i} className="bg-white rounded-2xl border border-slate-100 p-5 hover:shadow-md transition">
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="font-semibold text-slate-800">{job.title}</h3>
                  <div className="flex items-center gap-1 text-xs text-slate-400 mt-1">
                    <Building2 size={11} /> {job.company}
                  </div>
                </div>
                <span className="text-sm font-bold text-emerald-600">{job.salary}</span>
              </div>
              <div className="flex flex-wrap gap-2 mb-3">
                {(job.tags ?? []).map((tag, j) => (
                  <span key={j} className="text-xs px-2 py-0.5 bg-slate-50 text-slate-500 rounded-full">{tag}</span>
                ))}
              </div>
              <div className="flex items-center justify-between text-xs text-slate-400">
                <div className="flex items-center gap-3">
                  <span className="flex items-center gap-1"><MapPin size={11} /> {job.location}</span>
                  {job.exp && <span>{job.exp}</span>}
                </div>
                <button className="px-3 py-1 rounded-lg bg-emerald-50 text-emerald-600 font-medium hover:bg-emerald-100 transition">
                  投递
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
