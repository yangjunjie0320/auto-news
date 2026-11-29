import type { Metadata } from "next";
import CurrencyProvider from "@/components/CurrencyProvider";
import { withBase } from "@/lib/basePath";
import { rate } from "@/lib/news";
// 字体按「易车汇报」规范：文字 Noto Sans SC，数字 DM Sans 800。
// 来自 @fontsource-variable（版本锁在 package-lock），随构建产物自托管：
// next/font/google 曾在 CI 里因 Google 返回异常内容而让整次构建失败。
// Noto Sans SC 按 unicode-range 切成约百片，浏览器只下载页面实际用到的字。
import "@fontsource-variable/noto-sans-sc/wght.css";
import "@fontsource-variable/dm-sans/wght.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "AUTOHOT — China auto industry news, in English",
  description:
    "Deliveries, launches, prices and policy from China's auto industry, translated into English every day.",
  // 两个 feed 由 scripts/build-data.py 写进 public/，这里只是发现入口。
  // 网站本身只有英文；中文 feed 是给中文读者的另一条出口，且不经过翻译链路。
  alternates: {
    types: {
      "application/rss+xml": [
        { url: withBase("/rss.xml"), title: "AUTOHOT — English" },
        { url: withBase("/rss.zh.xml"), title: "AUTOHOT — 中文" },
      ],
    },
  },
};

/**
 * 在首帧前把主题偏好解析成具体的 dark/light 写入 <html>，避免闪烁。
 * 与 ThemeSwitch 的 apply() 保持同一套规则：system 只有系统明确偏好暗色才用暗色，
 * 其余（包括没有偏好）都是亮色 —— 设计规范本身是亮色的。
 */
const THEME_SCRIPT = `(function(){try{var p=localStorage.getItem("theme")||"system";var t=p==="system"?(window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):p;document.documentElement.setAttribute("data-theme",t);}catch(e){}})();`;

/**
 * 根布局只放两种语言共用的东西（字体、主题、货币上下文）。
 * 报头和页脚在 (en)/layout.tsx 与 zh/layout.tsx 里由 SiteShell 渲染。
 * <html lang> 固定为 en；中文页的 SiteShell 在内容外层标 lang="zh-Hans"，
 * 并由 zh/layout.tsx 的脚本在首帧前改写 <html lang>。
 */
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <body>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
        <CurrencyProvider rate={rate}>{children}</CurrencyProvider>
      </body>
    </html>
  );
}
