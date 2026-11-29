import type { NewsItem } from "@/lib/news";
import Cover from "./Cover";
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
    <article
      className={styles.card}
      data-accent={item.accent}
      data-cover={item.image ? "" : undefined}
    >
      <div className={styles.text}>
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
          <span className="tag">{item.label}</span>
          <span className={styles.source}>{item.sourceSite}</span>
          {showTime && (
            <time className={styles.time} dateTime={item.publishedAt}>
              {item.time}
            </time>
          )}
        </div>
      </div>

      {/* 封面在右侧，宽 200px；请求 400 宽给高分屏。整块可点，但不进 Tab 序列（标题链接已经是同一个目标） */}
      {item.image && (
        <a
          className={styles.coverLink}
          href={item.url}
          target="_blank"
          rel="noopener noreferrer"
          tabIndex={-1}
          aria-hidden="true"
        >
          <Cover src={item.image} width={400} />
        </a>
      )}
    </article>
  );
}
