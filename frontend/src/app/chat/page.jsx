'use client';

import ChatWindow from '@/components/ChatWindow';
import useAuthStore from '@/store/useAuthStore';

export default function ChatPage() {
  const { userId } = useAuthStore();
  return (
    <div className="flex min-h-[calc(100vh-56px)] items-center justify-center p-4">
      <ChatWindow userId={userId || 'demo-user-001'} />
    </div>
  );
}
