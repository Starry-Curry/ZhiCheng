import type { Metadata } from 'next';
import './globals.css';
import ClientLayout from '@/components/ClientLayout';

export const metadata: Metadata = {
  title: '职橙 — AI 职业规划助手',
  description: '你的个性化 AI 职业规划伙伴',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-CN">
      <body className="bg-slate-50 antialiased">
        <ClientLayout>{children}</ClientLayout>
      </body>
    </html>
  );
}
