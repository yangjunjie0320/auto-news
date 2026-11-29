import type { Metadata } from "next";
import Money from "@/components/Money";
import { allItems, formatDateLabel, topByHeat } from "@/lib/news";
import styles from "./ranking.module.css";

export const metadata: Metadata = {
  title: "Trending — AUTOHOT",
  description: "The most notable China auto industry stories in the archive.",
};

export default function RankingPage() {
  const ranked = topByHeat(allItems, 30);

  return (
    <div className={`container ${styles.page}`}>
      <div className={styles.hero}>
        <h1 className={styles.h1}>Trending</h1>
        <p className={styles.sub}>
          The {ranked.length} most notable stories in the archive
        </p>
      </div>

      <ol className={styles.list}>
        {ranked.map((item, i) => (
          <li key={item.id} className={styles.row} data-accent={item.accent}>
            <span className={styles.rank} data-rank={i + 1}>
              {i + 1}
            </span>
            <div className={styles.body}>
              <a
                className={styles.title}
                href={item.url}
                target="_blank"
                rel="noopener noreferrer"
              >
                <Money>{item.title}</Money>
              </a>
              <div className={styles.meta}>
                <span className={styles.label}>{item.label}</span>
                <span className={styles.source}>{item.sourceSite}</span>
                <span className={styles.date}>
                  {formatDateLabel(item.date)}
                </span>
              </div>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
