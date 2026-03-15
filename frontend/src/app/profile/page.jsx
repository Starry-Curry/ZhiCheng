'use client';

import { useState, useEffect } from 'react';
import { User, School, Phone, Mail, Upload, Check, ChevronRight } from 'lucide-react';
import useAuthStore from '@/store/useAuthStore';
import { authAPI, resumeAPI } from '@/lib/api';

export default function ProfilePage() {
  const { username, userId, setUserInfo, userInfo } = useAuthStore();
  const [form,    setForm]    = useState({ real_name: '', phone: '', school: '', department: '', gender: '' });
  const [resumes, setResumes] = useState([]);
  const [saving,  setSaving]  = useState(false);
  const [saved,   setSaved]   = useState(false);

  useEffect(() => {
    authAPI.getMe().then(d => {
      setForm({
        real_name:  d.real_name  ?? '',
        phone:      d.phone      ?? '',
        school:     d.school     ?? '',
        department: d.department ?? '',
        gender:     d.gender     ?? '',
      });
    }).catch(() => {});
    resumeAPI.getList().then(d => setResumes(d.data ?? d)).catch(() => {});
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await authAPI.updateMe(form);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (_) {}
    finally { setSaving(false); }
  };

  const handleResumeUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await resumeAPI.upload(file);
      setResumes(prev => [...prev, res.data ?? res]);
    } catch (_) {}
  };

  const handleDeleteResume = async (id) => {
    try {
      await resumeAPI.delete(id);
      setResumes(prev => prev.filter(r => r.id !== id));
    } catch (_) {}
  };

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));

  return (
    <div className="max-w-2xl mx-auto px-4 py-6 space-y-5">
      {/* 头部 */}
      <div className="bg-gradient-to-r from-violet-600 to-indigo-600 rounded-2xl p-5 flex items-center gap-4 text-white">
        <div className="w-16 h-16 rounded-2xl bg-white/20 flex items-center justify-center text-3xl font-bold">
          {username?.[0]?.toUpperCase() || 'U'}
        </div>
        <div>
          <p className="text-lg font-bold">{form.real_name || username}</p>
          <p className="text-violet-200 text-sm">{form.school || '尚未填写学校'}</p>
        </div>
      </div>

      {/* 基本信息 */}
      <div className="bg-white rounded-2xl border border-slate-100 p-5 space-y-4">
        <h2 className="font-semibold text-slate-700 text-sm flex items-center gap-2"><User size={15} /> 基本信息</h2>
        <div className="grid grid-cols-2 gap-4">
          {[
            { label: '姓名', key: 'real_name', placeholder: '真实姓名' },
            { label: '手机', key: 'phone',     placeholder: '11 位手机号' },
            { label: '学校', key: 'school',    placeholder: '毕业/在读学校' },
            { label: '院系', key: 'department',placeholder: '院系/专业' },
          ].map(({ label, key, placeholder }) => (
            <div key={key}>
              <label className="block text-xs text-slate-500 mb-1">{label}</label>
              <input value={form[key]} onChange={e => set(key, e.target.value)} placeholder={placeholder}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-violet-400 transition" />
            </div>
          ))}
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">性别</label>
          <div className="flex gap-2">
            {['男', '女', '保密'].map(g => (
              <button key={g} type="button" onClick={() => set('gender', g)}
                className={`px-4 py-1.5 rounded-lg text-sm border transition ${form.gender === g
                  ? 'bg-violet-50 border-violet-400 text-violet-700 font-medium'
                  : 'border-slate-200 text-slate-500 hover:border-slate-300'}`}>
                {g}
              </button>
            ))}
          </div>
        </div>
        <button onClick={handleSave} disabled={saving}
          className="flex items-center gap-1.5 px-5 py-2 rounded-xl bg-violet-600 text-white text-sm font-medium hover:bg-violet-700 disabled:opacity-50 transition">
          {saved ? <><Check size={14} /> 已保存</> : saving ? '保存中…' : '保存修改'}
        </button>
      </div>

      {/* 我的简历 */}
      <div className="bg-white rounded-2xl border border-slate-100 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-slate-700 text-sm flex items-center gap-2"><Upload size={15} /> 我的简历</h2>
          <label className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-violet-50 text-violet-600 text-xs font-medium cursor-pointer hover:bg-violet-100 transition">
            <Upload size={12} /> 上传 PDF
            <input type="file" accept=".pdf" className="hidden" onChange={handleResumeUpload} />
          </label>
        </div>
        {resumes.length === 0 && <p className="text-xs text-slate-400">暂无简历，点击右上角上传</p>}
        {resumes.map((r, i) => (
          <div key={i} className="flex items-center justify-between px-4 py-3 bg-slate-50 rounded-xl">
            <div>
              <p className="text-sm font-medium text-slate-700">{r.original_filename ?? r.filename}</p>
              <p className="text-xs text-slate-400 mt-0.5 line-clamp-1">{r.summary ?? ''}</p>
            </div>
            <button onClick={() => handleDeleteResume(r.id)}
              className="text-xs text-red-400 hover:text-red-600 ml-3 shrink-0">删除</button>
          </div>
        ))}
      </div>
    </div>
  );
}
