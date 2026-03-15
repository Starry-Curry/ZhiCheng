import { NextResponse } from 'next/server';

const PUBLIC_ROUTES = ['/login', '/register'];

export function middleware(request) {
  const { pathname } = request.nextUrl;

  // API 请求不做页面级鉴权，直接透传（路由代理到后端）
  if (pathname.startsWith('/api/')) {
    return NextResponse.next();
  }

  // 公开页面路由放行
  if (PUBLIC_ROUTES.some(r => pathname.startsWith(r))) {
    return NextResponse.next();
  }

  const token = request.cookies.get('auth_token')?.value;

  if (!token) {
    const loginUrl = new URL('/login', request.url);
    loginUrl.searchParams.set('from', pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico|login|register).*)',
  ],
};
