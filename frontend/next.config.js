/** @type {import('next').NextConfig} */
const nextConfig = {
  // 将 /api/* 请求代理到后端 FastAPI 服务，避免前端直接写死端口
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:8000/api/:path*',
      },
    ];
  },
};

module.exports = nextConfig;
