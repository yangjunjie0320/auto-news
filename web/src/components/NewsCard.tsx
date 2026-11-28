import type { NewsItem } from "@/lib/news";
import Money from "./Money";
import styles from "./NewsCard.module.css";

interface Props {
  item: NewsItem;
  /** 时间轴里时间已在左侧列显示，卡片内不再重复。 */
  showTime?: boolean;
}

/**
 * 单条新闻。heat 是占位分数，只用于排序，这里不展示；
 * 每日头条已经在 HotBoard / Daily 的 Top story 里体现，卡片上不再打 Featured 标。
 */
export default function NewsCard({ item, showTime = true }: Props) {
  return (
    <article className={styles.card} data-accent={item.accent}>
      <h3 className={styles.title}>
        <a href={item.url} target="_blank" rel="noopener noreferrer">
          <Money>{item.title}</Money>
        </a>
      </h3>

      <ul className={styles.points}>
        {item.points.map((p, i) => (
          <li key={i} className={styles.point}>
            <Money>{p}</Money>
          </li>
        ))}
      </ul>

      {/* 元信息下沉：来源和分类是读过标题之后才需要的，不该抢在前面 */}
      <div className={styles.meta}>
        <span className={styles.label}>{item.label}</span>
        <span className={styles.source}>{item.sourceSite}</span>
        {showTime && (
          <time className={styles.time} dateTime={item.publishedAt}>
            {item.time}
          </time>
        )}
      </div>
    </article>
  );
}
