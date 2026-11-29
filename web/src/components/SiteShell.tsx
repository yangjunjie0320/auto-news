import { withBase } from "@/lib/basePath";
import { dict, type Lang } from "@/lib/i18n";
import { generatedAt, getNews } from "@/lib/news";
import Masthead from "./Masthead";

/** 报头 + 正文 + 页脚。两种语言各自的 layout 用它包住页面。 */
export default function SiteShell({
  lang,
  children,
}: {
  lang: Lang;
  children: React.ReactNode;
}) {
  const t = dict[lang];
  const { sources } = getNews(lang);
  const sep = lang === "zh" ? "、" : ", ";

  return (
    <div lang={t.htmlLang}>
      {/* 规范的标志：每页顶部红 1/3、深蓝 2/3 的横条 */}
      <div className="stripe" aria-hidden="true" />
      <Masthead lang={lang} />
      <main>{children}</main>
      <div className="container">
        <footer className="siteFooter">
          <p>{t.footerCompiled(sources.join(sep), formatStamp(generatedAt))}</p>
          <p>
            {t.footerFeeds}: <a href={withBase("/rss.xml")}>{t.feedEn}</a>
            {sep}
            <a href={withBase("/rss.zh.xml")} lang="zh-Hans">
              {t.feedZh}
            </a>
          </p>
        </footer>
      </div>
    </div>
  );
}

/** generatedAt 是 ISO 时间串，页脚只显示到分钟（UTC），避免水合时区差异。 */
function formatStamp(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}
