import type { Metadata } from "next";
import localFont from "next/font/local";
import CurrencyProvider from "@/components/CurrencyProvider";
import Sidebar from "@/components/Sidebar";
import { withBase } from "@/lib/basePath";
import { generatedAt, rate, sources } from "@/lib/news";
import "./globals.css";

/**
 * IBM Plex 是为技术文档设计的，这个站的内容就是技术文档：交付量、价格、续航、尺寸。
 * 选它有三条具体理由，不是审美偏好：
 * 1. Mono 的等宽数字让卡片之间的数字竖向对齐，扫读时成列 —— 这正是读者要做的事
 * 2. Sans 的字形在小字号下区分度高（1/l/I、0/O），数据密集的界面里这很关键
 * 3. 同家族有 Plex Sans SC，中文品牌名漏出来时不会跳字体
 *
 * 字体随构建产物自托管，静态导出后不依赖任何外部 CDN。
 */
// 字体文件来自 @fontsource（版本锁在 package-lock），构建时不再访问 Google Fonts：
// next/font/google 曾在 CI 里因 Google 返回异常内容而让整次构建失败。
// next/font 只接受字面量参数，路径不能用变量拼接。
const plexSans = localFont({
  src: [
    {
      path: "../../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-400-normal.woff2",
      weight: "400",
    },
    {
      path: "../../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-500-normal.woff2",
      weight: "500",
    },
    {
      path: "../../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-600-normal.woff2",
      weight: "600",
    },
    {
      path: "../../node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-700-normal.woff2",
      weight: "700",
    },
  ],
  variable: "--font-plex-sans",
  display: "swap",
});

const plexMono = localFont({
  src: [
    {
      path: "../../node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff2",
      weight: "400",
    },
    {
      path: "../../node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-500-normal.woff2",
      weight: "500",
    },
    {
      path: "../../node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-600-normal.woff2",
      weight: "600",
    },
  ],
  variable: "--font-plex-mono",
  display: "swap",
});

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
 * 与 ThemeSwitch 的 apply() 保持同一套规则：system 读 prefers-color-scheme。
 */
const THEME_SCRIPT = `(function(){try{var p=localStorage.getItem("theme")||"system";var t=p==="system"?(window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark"):p;document.documentElement.setAttribute("data-theme",t);}catch(e){}})();`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      data-theme="dark"
      suppressHydrationWarning
      className={`${plexSans.variable} ${plexMono.variable}`}
    >
      <body>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
        <CurrencyProvider rate={rate}>
          <div className="shell">
            <Sidebar />
            <div className="content">
              <main>{children}</main>
              <footer className="container siteFooter">
                <p>
                  Compiled from {sources.join(", ")}. Updated{" "}
                  {formatStamp(generatedAt)}.
                </p>
                <p>
                  <a href={withBase("/rss.xml")}>RSS (English)</a>
                  <span aria-hidden="true"> · </span>
                  <a href={withBase("/rss.zh.xml")} lang="zh">
                    RSS（中文）
                  </a>
                </p>
              </footer>
            </div>
          </div>
        </CurrencyProvider>
      </body>
    </html>
  );
}

/** generatedAt 是 ISO 时间串，页脚只显示到分钟（UTC），避免水合时区差异。 */
function formatStamp(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}
