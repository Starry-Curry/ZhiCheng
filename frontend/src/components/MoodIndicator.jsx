/**
 * MoodIndicator.jsx — 情绪指示灯组件
 * 顶部三色切换按钮，用户点击后：
 *   1. 本地状态切换（立即响应，零延迟）
 *   2. 调用 /api/mood 接口记录打卡
 *   3. 触发 onMoodChange 回调，通知父组件更新情绪状态
 *
 * 情绪状态映射：
 *   🔴 压力山大 → stressed  → Router → Companion（深度安抚）
 *   🟡 有点疲惫 → tired     → Router → Companion（温柔关怀）
 *   🟢 干劲满满 → energetic → Router → Profiler 或 Companion
 */

'use client';

import { useState } from 'react';

// 情绪配置：label（标签）、value（传给后端）、emoji、颜色方案
const MOOD_OPTIONS = [
  {
    label: '压力山大',
    value: '压力山大',
    emoji: '🔴',
    activeBg: 'bg-red-100',
    activeBorder: 'border-red-400',
    activeText: 'text-red-700',
    dotColor: 'bg-red-500',
    description: '今天有点难…',
  },
  {
    label: '有点疲惫',
    value: '有点疲惫',
    emoji: '🟡',
    activeBg: 'bg-amber-100',
    activeBorder: 'border-amber-400',
    activeText: 'text-amber-700',
    dotColor: 'bg-amber-400',
    description: '累了，想摸鱼',
  },
  {
    label: '干劲满满',
    value: '干劲满满',
    emoji: '🟢',
    activeBg: 'bg-emerald-100',
    activeBorder: 'border-emerald-400',
    activeText: 'text-emerald-700',
    dotColor: 'bg-emerald-500',
    description: '今天超有劲！',
  },
];

/**
 * @param {Object}   props
 * @param {string}   props.userId        - 当前用户 ID
 * @param {string}   props.currentMood   - 当前情绪 value
 * @param {Function} props.onMoodChange  - 情绪切换回调 (newMood: string) => void
 */
export default function MoodIndicator({ userId, currentMood, onMoodChange }) {
  const [isChecking, setIsChecking] = useState(false);   // 防抖：防止连续点击
  const [lastCheckin, setLastCheckin] = useState(null);  // 记录最后打卡时间提示

  /**
   * 点击情绪按钮的处理函数
   * 先更新本地状态（立即响应给用户），再异步同步后端
   */
  const handleMoodClick = async (mood) => {
    if (isChecking || mood.value === currentMood) return;

    // 立即更新 UI
    onMoodChange(mood.value);
    setIsChecking(true);

    try {
      const res = await fetch('/api/mood', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          mood_state: mood.value,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        // 记录打卡时间（可选：做成 toast 提示）
        setLastCheckin(new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }));
        console.log('[MoodIndicator] 打卡成功，AI 鼓励语:', data.ai_message);
      }
    } catch (err) {
      // 后端打卡失败不影响前端状态（静默容错）
      console.warn('[MoodIndicator] 情绪打卡请求失败:', err);
    } finally {
      setIsChecking(false);
    }
  };

  const activeMood = MOOD_OPTIONS.find((m) => m.value === currentMood) || MOOD_OPTIONS[2];

  return (
    <div className="flex flex-col gap-2">
      {/* 标题行 */}
      <div className="flex items-center gap-2 px-1">
        <span className="text-xs font-medium text-slate-500">今天的状态</span>
        {lastCheckin && (
          <span className="text-xs text-slate-400">· 已打卡 {lastCheckin}</span>
        )}
      </div>

      {/* 三色指示灯按钮组 */}
      <div className="flex gap-2">
        {MOOD_OPTIONS.map((mood) => {
          const isActive = mood.value === currentMood;
          return (
            <button
              key={mood.value}
              onClick={() => handleMoodClick(mood)}
              disabled={isChecking}
              title={mood.description}
              className={[
                'flex items-center gap-1.5 px-3 py-1.5 rounded-full border text-xs font-medium',
                'transition-all duration-200 select-none',
                isActive
                  ? `${mood.activeBg} ${mood.activeBorder} ${mood.activeText} shadow-sm scale-105`
                  : 'bg-white border-slate-200 text-slate-500 hover:border-slate-300 hover:bg-slate-50',
                isChecking ? 'opacity-60 cursor-wait' : 'cursor-pointer',
              ].join(' ')}
            >
              {/* 圆点指示器 */}
              <span
                className={[
                  'w-2 h-2 rounded-full flex-shrink-0',
                  isActive ? `${mood.dotColor} animate-pulse-dot` : 'bg-slate-300',
                ].join(' ')}
              />
              <span>{mood.label}</span>
            </button>
          );
        })}
      </div>

      {/* 当前情绪描述文字 */}
      <p className="text-xs text-slate-400 px-1">
        {activeMood.emoji} {activeMood.description}
        {activeMood.value !== '干劲满满' && (
          <span className="ml-1 text-slate-300">· AI 已切换到关怀模式</span>
        )}
      </p>
    </div>
  );
}
