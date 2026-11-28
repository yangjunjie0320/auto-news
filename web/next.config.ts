import type { NextConfig } from "next";

// 部署在子路径（如 GitHub Pages 的 /auto-news）时由构建环境注入；本地开发为空。
// 用 NEXT_PUBLIC_ 前缀是因为 src/lib/basePath.ts 也要在运行时读到同一个值。
const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // 全站构建时预渲染，只需静态文件服务，不跑 Node。
  // 没有 API routes / server actions / 动态路由，可以安全静态导出。
  output: "export",
  basePath,
  assetPrefix: basePath || undefined,
};

export default nextConfig;
