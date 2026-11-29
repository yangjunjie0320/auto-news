import HotBoard from "@/components/HotBoard";
import Feed from "@/components/Feed";
import { formatDateLabel } from "@/lib/format";
import { dict, type Lang } from "@/lib/i18n";
import { brands, getNews, itemsByDate, topByHeat } from "@/lib/news";
import styles from "./Home.module.css";

export default function Home({ lang }: { lang: Lang }) {
  const t = dict[lang];
  const { items, labels, latestDate } = getNews(lang);
  const today = itemsByDate(items, latestDate);
  // 今日条目不足时用全量补齐，保证榜单始终有 5 条
  const hot = topByHeat(today.length >= 5 ? today : items, 5);

  return (
    <div className={`container ${styles.page}`}>
      {/* 规范的页眉：红色小标题交代「哪天」，深蓝大标题交代「多少」 */}
      <header className={styles.hero}>
        <p className="eyebrow">
          {t.todayEyebrow(formatDateLabel(latestDate, lang))}
        </p>
        <h1 className="title">{t.storiesToday(today.length, items.length)}</h1>
      </header>

      <HotBoard items={hot} lang={lang} />

      {/* 头条已经在上面的号牌里完整展示，不筛选时时间轴里跳过它 */}
      <Feed
        items={items}
        labels={labels}
        brands={brands}
        lang={lang}
        skipWhenIdle={hot[0]?.id}
      />
    </div>
  );
}
