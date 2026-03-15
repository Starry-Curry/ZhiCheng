'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Bot, Eye, EyeOff, Upload, X, ChevronRight, ChevronLeft } from 'lucide-react';
import useAuthStore from '@/store/useAuthStore';
import { authAPI, resumeAPI } from '@/lib/api';

const GENDERS = ['男', '女', '保密'];

export default function RegisterPage() {
  const router      = useRouter();
  const { setAuth } = useAuthStore();

  const [step,       setStep]      = useState(1);   // 1=基本信息, 2=学校/简历
  const [showPwd,    setShowPwd]   = useState(false);
  const [loading,    setLoading]   = useState(false);
  const [error,      setError]     = useState('');
  const [resumeFile, setResumeFile] = useState(null);

  const [form, setForm] = useState({
    username: '', email: '', password: '', confirm: '',
    real_name: '', phone: '', gender: '', school: '', department: '',
  });

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));
  const handleChange = e => set(e.target.name, e.target.value);

  const validateStep1 = () => {
    if (!form.username || !form.email || !form.password) return '请填写用户名、邮箱和密码';
    if (form.password.length < 6) return '密码至少 6 位';
    if (form.password !== form.confirm) return '两次密码不一致';
    return '';
  };

  const handleNext = () => {
    const err = validateStep1();
    if (err) { setError(err); return; }
    setError('');
    setStep(2);
  };

  const handleSubmit = async e => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const payload = {
        username:   form.username,
        email:      form.email,
        password:   form.password,
        real_name:  form.real_name  || undefined,
        phone:      form.phone      || undefined,
        gender:     form.gender     || undefined,
        school:     form.school     || undefined,
        department: form.department || undefined,
      };
      const data = await authAPI.register(payload);
      setAuth(data);
      document.cookie = `auth_token=${data.access_token}; path=/; max-age=604800; SameSite=Lax`;

      // 若上传了简历
      if (resumeFile) {
        try { await resumeAPI.upload(resumeFile); } catch (_) { /* 偷偷忽略简历上传失败 */ }
      }

      router.push('/onboarding');
    } catch (err) {
      setError(err.message || '注册失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-violet-50 via-slate-50 to-indigo-50 py-10">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-lg p-8">
        {/* Logo */}
        <div className="flex flex-col items-center mb-6">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center mb-3">
            <Bot size={24} className="text-white" />
          </div>
          <h1 className="text-xl font-bold text-slate-800">创建账号</h1>
        </div>

        {/* 步骤指示器 */}
        <div className="flex items-center gap-2 mb-6">
          {[1, 2].map(n => (
            <div key={n} className="flex-1">
              <div className={`h-1.5 rounded-full transition-colors ${n <= step ? 'bg-violet-500' : 'bg-slate-200'}`} />
              <p className={`text-xs mt-1 text-center ${n === step ? 'text-violet-600 font-medium' : 'text-slate-400'}`}>
                {n === 1 ? '账号信息' : '学校 & 简历'}
              </p>
            </div>
          ))}
        </div>

        <form onSubmit={step === 1 ? e => { e.preventDefault(); handleNext(); } : handleSubmit} className="space-y-4">
          {step === 1 && (
            <>
              <Field label="用户名 *">
                <input name="username" value={form.username} onChange={handleChange} placeholder="字母/数字/下划线" required
                  className={inputCls} />
              </Field>
              <Field label="邮箱 *">
                <input name="email" type="email" value={form.email} onChange={handleChange} placeholder="your@email.com" required
                  className={inputCls} />
              </Field>
              <Field label="密码 *">
                <div className="relative">
                  <input name="password" type={showPwd ? 'text' : 'password'} value={form.password} onChange={handleChange}
                    placeholder="至少 6 位" required className={`${inputCls} pr-10`} />
                  <button type="button" onClick={() => setShowPwd(v => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400">
                    {showPwd ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </Field>
              <Field label="确认密码 *">
                <input name="confirm" type="password" value={form.confirm} onChange={handleChange}
                  placeholder="再次输入密码" required className={inputCls} />
              </Field>
            </>
          )}

          {step === 2 && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <Field label="姓名">
                  <input name="real_name" value={form.real_name} onChange={handleChange} placeholder="真实姓名"
                    className={inputCls} />
                </Field>
                <Field label="手机">
                  <input name="phone" value={form.phone} onChange={handleChange} placeholder="11 位手机号"
                    className={inputCls} />
                </Field>
              </div>
              <Field label="性别">
                <div className="flex gap-2">
                  {GENDERS.map(g => (
                    <button key={g} type="button"
                      onClick={() => set('gender', g)}
                      className={`flex-1 py-2 rounded-lg text-sm border transition ${form.gender === g
                        ? 'bg-violet-50 border-violet-400 text-violet-700 font-medium'
                        : 'border-slate-200 text-slate-600 hover:border-slate-300'}`}>
                      {g}
                    </button>
                  ))}
                </div>
              </Field>
              <Field label="学校">
                <input name="school" value={form.school} onChange={handleChange} placeholder="毕业/在读学校"
                  className={inputCls} />
              </Field>
              <Field label="院系/专业">
                <input name="department" value={form.department} onChange={handleChange} placeholder="如：计算机学院软件工程"
                  className={inputCls} />
              </Field>

              {/* 简历上传（可选） */}
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">上传简历（可选）</label>
                {resumeFile ? (
                  <div className="flex items-center gap-2 px-3 py-2 border border-violet-300 rounded-xl bg-violet-50 text-sm text-violet-700">
                    <Upload size={14} />
                    <span className="flex-1 truncate">{resumeFile.name}</span>
                    <button type="button" onClick={() => setResumeFile(null)}><X size={14} /></button>
                  </div>
                ) : (
                  <label className="flex items-center gap-2 px-3 py-2.5 border-2 border-dashed border-slate-200 rounded-xl text-sm text-slate-400 cursor-pointer hover:border-violet-300 hover:text-violet-500 transition">
                    <Upload size={14} />
                    点击上传 PDF 简历
                    <input type="file" accept=".pdf" className="hidden"
                      onChange={e => setResumeFile(e.target.files?.[0] || null)} />
                  </label>
                )}
              </div>
            </>
          )}

          {error && (
            <p className="text-xs text-red-500 bg-red-50 px-3 py-2 rounded-lg">{error}</p>
          )}

          <div className="flex gap-3 pt-1">
            {step === 2 && (
              <button type="button" onClick={() => setStep(1)}
                className="flex items-center gap-1 px-4 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-600 hover:bg-slate-50 transition">
                <ChevronLeft size={15} /> 上一步
              </button>
            )}
            <button type="submit" disabled={loading}
              className="flex-1 flex items-center justify-center gap-1 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 text-white text-sm font-semibold hover:from-violet-700 hover:to-indigo-700 disabled:opacity-50 transition">
              {step === 1
                ? <><span>下一步</span><ChevronRight size={15} /></>
                : loading ? '注册中…' : '完成注册'}
            </button>
          </div>
        </form>

        <p className="text-center text-sm text-slate-500 mt-5">
          已有账号？{' '}
          <Link href="/login" className="text-violet-600 font-medium hover:underline">立即登录</Link>
        </p>
      </div>
    </div>
  );
}

const inputCls = 'w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-violet-400 focus:border-transparent transition';

function Field({ label, children }) {
  return (
    <div>
      <label className="block text-sm font-medium text-slate-700 mb-1">{label}</label>
      {children}
    </div>
  );
}
