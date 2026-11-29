import type { Lang } from "@/lib/i18n";
import { generatedAt, getNews, rate } from "@/lib/news";
import styles from "./About.module.css";

/** 关于页。说明文字较长，中英各写一份，不走 i18n 字典。 */
export default function About({ lang }: { lang: Lang }) {
  const { items, labels, sources, untranslated } = getNews(lang);
  const days = new Set(items.map((it) => it.date)).size;
  const zh = lang === "zh";

  const facts: [string, number][] = zh
    ? [
        ["新闻条数", items.length],
        ["覆盖天数", days],
        ["来源", sources.length],
        ["分类", labels.length],
      ]
    : [
        ["Items", items.length],
        ["Days covered", days],
        ["Sources", sources.length],
        ["Categories", labels.length],
      ];

  return (
    <div className={`container ${styles.page}`}>
      <header className={styles.hero}>
        <p className="eyebrow">AUTOHOT</p>
        <h1 className="title">{zh ? "关于本站" : "About this site"}</h1>
      </header>

      <p className={styles.lead}>
        {zh
          ? "AUTOHOT 汇集易车、新浪汽车、汽车之家的汽车行业资讯，整理成每日信息流、每日汇总和热榜。中文版显示的是原文，英文版是同一批新闻的英文翻译。网站每天用最新快照重新生成。"
          : "AUTOHOT aggregates auto industry news from Yiche, Sina Auto and Autohome, translated into English and organized into a daily stream, a digest and a trending list. The site is rebuilt from a fresh snapshot every day."}
      </p>

      {/* 规范 StatCard：深蓝卡放核心数据，数字 red-soft */}
      <dl className={`card ${styles.facts}`} data-variant="dark">
        {facts.map(([k, v]) => (
          <div key={k} className={styles.fact}>
            <dt>{k}</dt>
            <dd className="num">{v}</dd>
          </div>
        ))}
      </dl>

      <h2 className={styles.h2}>{zh ? "来源" : "Sources"}</h2>
      <ul className={styles.list}>
        {sources.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ul>

      {zh ? (
        <>
          <h2 className={styles.h2}>价格</h2>
          <p className={`card ${styles.note}`}>
            中文版保留原文里的人民币价格，不做换算。英文版把人民币按{" "}
            <strong>1 元 = {rate.cnyToUsd} 美元</strong>
            {rate.stale
              ? " 换算（构建时没拉到实时汇率，用的是兜底值）"
              : " 换算（构建时拉取）"}
            ，保留三位有效数字，仅供参考。
          </p>

          <h2 className={styles.h2}>排序</h2>
          <p className={`card ${styles.note}`}>
            今日头条和热榜的顺序来自一个<strong>占位分数</strong>
            ，按分类、来源和标题关键词估算，不是真实的阅读或转发数据，所以页面上不显示分数本身。接入真实互动数据后会整体替换。
          </p>
        </>
      ) : (
        <>
          <h2 className={styles.h2}>Currency conversion</h2>
          <p className={`card ${styles.note}`}>
            Prices are published in Chinese yuan. USD figures are converted at{" "}
            <strong>1 CNY = {rate.cnyToUsd} USD</strong>
            {rate.stale ? (
              <>
                {" "}
                — a <strong>fallback rate</strong>, because the live rate could
                not be fetched at build time.
              </>
            ) : (
              <>
                , fetched from {rate.source} at build time
                {rate.fetchedAt ? ` (${rate.fetchedAt})` : ""}.
              </>
            )}{" "}
            Converted values are rounded to three significant figures and are
            indicative only. Use the ¥ / ¥$ / $ switch at the top of the page to
            change how prices are shown.
          </p>

          <h2 className={styles.h2}>Story ranking</h2>
          <p className={`card ${styles.note}`}>
            Top stories and the trending list are ordered by a{" "}
            <strong>placeholder</strong> score derived from category, source and
            title keywords. It is not real readership or share data, which is
            why the score itself is not shown. It will be replaced wholesale
            once real engagement metrics are available.
          </p>

          <h2 className={styles.h2}>Translation</h2>
          <p className={`card ${styles.note}`}>
            Source articles are published in Chinese. Titles and summaries are
            translated and stored in a per-item cache keyed by article id.
            {untranslated > 0 ? (
              <>
                {" "}
                <strong>{untranslated}</strong> item
                {untranslated === 1 ? "" : "s"} currently{" "}
                {untranslated === 1 ? "has" : "have"} no translation and{" "}
                {untranslated === 1 ? "falls" : "fall"} back to the Chinese
                original. The Chinese edition always shows the original text.
              </>
            ) : (
              " All items in this snapshot are translated. The Chinese edition shows the original text."
            )}
          </p>
        </>
      )}

      <p className={styles.stamp}>
        {zh ? "快照生成于 " : "Snapshot generated "}
        {generatedAt}
      </p>
    </div>
  );
}
