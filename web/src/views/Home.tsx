import HotBoard from "@/components/HotBoard";
import Feed from "@/components/Feed";
import {
  allItems,
  brands,
  formatDateLabel,
  itemsByDate,
  labels,
  latestDate,
  topByHeat,
} from "@/lib/news";
import styles from "./page.module.css";

export default function HomePage() {
  const today = itemsByDate(latestDate);
  // 今日条目不足时用全量补齐，保证榜单始终有 5 条
  const hot = topByHeat(today.length >= 5 ? today : allItems, 5);

  return (
    <div className={`container ${styles.page}`}>
      <header className={styles.hero}>
        <p className={styles.kicker}>{formatDateLabel(latestDate)}</p>
        <h1 className={styles.h1}>Today in China auto</h1>
        <p className={styles.sub}>
          {today.length === 1 ? "1 story" : `${today.length} stories`} today ·{" "}
          {allItems.length} in the archive
        </p>
      </header>

      <Feed items={allItems} labels={labels} brands={brands}>
        <div className={styles.board}>
          <HotBoard items={hot} />
        </div>
      </Feed>
    </div>
  );
}
