import SiteShell from "@/components/SiteShell";

// 静态导出下根布局拿不到路径，<html lang> 只能在这里于首帧前改写。
// 语言切换按钮是整页跳转，所以这段脚本每次进入中文版都会执行。
const LANG_SCRIPT = `document.documentElement.lang="zh-Hans";`;

export default function ZhLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: LANG_SCRIPT }} />
      <SiteShell lang="zh">{children}</SiteShell>
    </>
  );
}
