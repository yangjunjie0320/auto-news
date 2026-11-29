import type { NewsItem } from "@/lib/news";
import { formatDateShort } from "@/lib/format";
import { dict, type Lang } from "@/lib/i18n";
import NewsCard from "./NewsCard";
import styles from "./Timeline.module.css";

/** 按日期分好组的条目，[日期, 条目[]][]，调用方保证日期倒序。 */
export default function Timeline({
  groups,
  lang,
}: {
  groups: [string, NewsItem[]][];
  lang: Lang;
}) {
  const t = dict[lang];
  return (
    <div className={styles.timeline}>
      {groups.map(([date, items]) => (
        <section key={date} className={`card ${styles.day}`}>
          <header className={styles.dayHead}>
            <h3 className={styles.date}>{formatDateShort(date, lang)}</h3>
            <p className={styles.dayMeta}>{t.stories(items.length)}</p>
          </header>

          <div className={styles.items}>
            {items.map((item) => (
              <div key={item.id} className={styles.item}>
                <time className={styles.time} dateTime={item.publishedAt}>
                  {item.time}
                </time>
                <NewsCard item={item} showTime={false} />
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
