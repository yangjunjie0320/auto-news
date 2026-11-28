import Link from "next/link";
import type { NewsItem } from "@/lib/news";
import Money from "./Money";
import styles from "./HotBoard.module.css";

/**
 * 今日头条 + 榜单。第 1 条展开成头条（带要点），2–5 条单行。
 *
 * 排序依据是 build-data.py 的占位 heat，所以界面上不显示分数本身——
 * 假数据只用来排序，不当成事实展示给读者。
 */
export default function HotBoard({ items }: { items: NewsItem[] }) {
  const [lead, ...rest] = items;
  if (!lead) return null;

  return (
    <section className={styles.board} data-accent={lead.accent}>
      <header className={styles.head}>
        <h2 className={styles.heading}>Top stories</h2>
        <Link href="/ranking" className={styles.more}>
          View all
        </Link>
      </header>

      <article className={styles.lead}>
        <p className={styles.leadMeta}>
          <span className={styles.leadLabel}>{lead.label}</span>
          <span>{lead.sourceSite}</span>
        </p>
        <h3 className={styles.leadTitle}>
          <a href={lead.url} target="_blank" rel="noopener noreferrer">
            <Money>{lead.title}</Money>
          </a>
        </h3>
        <ul className={styles.leadPoints}>
          {lead.points.map((p, i) => (
            <li key={i}>
              <Money>{p}</Money>
            </li>
          ))}
        </ul>
      </article>

      {rest.length > 0 && (
        <ol className={styles.list} start={2}>
          {rest.map((item, i) => (
            <li key={item.id} className={styles.row}>
              <span className={styles.rank}>{i + 2}</span>
              <a
                className={styles.link}
                href={item.url}
                target="_blank"
                rel="noopener noreferrer"
              >
                <Money>{item.title}</Money>
              </a>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
