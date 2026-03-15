/**
 * api.js — 统一 HTTP 请求封装
 * 自动从 zustand store 读取 Bearer Token 写入 Authorization header
 */

const BASE_URL = '/api';   // Next.js 代理转发到后端

function getToken() {
  try {
    const raw = localStorage.getItem('career-companion-auth');
    if (!raw) return null;
    return JSON.parse(raw)?.state?.token || null;
  } catch {
    return null;
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    // 401：清理本地状态并跳转登录（避免停留在空白页）
    if (res.status === 401) {
      const isLoginPage = typeof window !== 'undefined' &&
        window.location.pathname.startsWith('/login');
      if (!isLoginPage) {
        try {
          localStorage.removeItem('career-companion-auth');
        } catch { /* ignore */ }
        document.cookie = 'auth_token=; path=/; max-age=0';
        window.location.href = '/login';
      }
    }
    let errMsg = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      errMsg = body.detail || errMsg;
    } catch { /* ignore */ }
    throw new Error(errMsg);
  }

  // 204 No Content
  if (res.status === 204) return null;
  return res.json();
}

// ---- Auth ---- //
export const authAPI = {
  register: (data)       => request('/auth/register', { method: 'POST', body: JSON.stringify(data) }),
  login:    (username, password) => request('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  }),
  getMe:    ()           => request('/auth/me'),
  updateMe: (data)       => request('/auth/me', { method: 'PATCH', body: JSON.stringify(data) }),
};

// ---- Resume ---- //
export const resumeAPI = {
  upload: (fileOrFormData) => {
    const token = getToken();
    let body = fileOrFormData;
    if (fileOrFormData instanceof File) {
      const fd = new FormData();
      fd.append('file', fileOrFormData);
      body = fd;
    }
    return fetch(`${BASE_URL}/resume/upload`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body,
    }).then(r => r.json());
  },
  getList: ()   => request('/resume/list'),
  delete:  (id) => request(`/resume/${id}`, { method: 'DELETE' }),
};

// ---- Onboarding ---- //
export const onboardingAPI = {
  status: () => request('/onboarding/status'),
};

// ---- Dashboard ---- //
export const dashboardAPI = {
  getNews:     () => request('/dashboard/news'),
  getJobs:     () => request('/dashboard/jobs'),
  getCalendar: () => request('/dashboard/calendar'),
  getTasks:    () => request('/dashboard/tasks'),
  getStats:    () => request('/dashboard/stats'),
};

// ---- Modules ---- //
export const industryAPI = {
  getList:     ()   => request('/industry/list'),
  getArticles: (id) => request(`/industry/${id}/articles`),
};

export const jobsAPI = {
  getRecommendations: () => request('/jobs/recommendations'),
};

export const learningAPI = {
  getResources: () => request('/learning/resources'),
  getProgress:  () => request('/learning/progress'),
};

export const practiceAPI = {
  getOverview:      () => request('/practice/overview'),
  getMockInterview: () => request('/practice/mock-interview'),
  getResumeTips:    () => request('/practice/resume-tips'),
  getPptTemplates:  () => request('/practice/ppt-templates'),
};
