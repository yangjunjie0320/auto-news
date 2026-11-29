import Money from "@/components/Money";
import NewsCard from "@/components/NewsCard";
import { formatDateLabel, relativeDay } from "@/lib/format";
import { dict, type Lang } from "@/lib/i18n";
import { getNews, groupByDate, topByHeat } from "@/lib/news";
import styles from "./Daily.module.css";

export default function Daily({ lang }: { lang: Lang }) {
  const t = dict[lang];
  const { items, latestDate } = getNews(lang);
  const days = groupByDate(items);

  return (
    <div className={`container ${styles.page}`}>
      <header className={styles.hero}>
        <p className="eyebrow">{t.dailyTitle}</p>
        <h1 className="title">{t.dailySub(items.length, days.length)}</h1>
      </header>

      {days.map(([date, dayItems]) => {
        const lead = topByHeat(dayItems, 1)[0];
        return (
          <section key={date} className={`card ${styles.day}`}>
            <header className={styles.dayHead}>
              <h2 className={styles.dayTitle}>{formatDateLabel(date, lang)}</h2>
              <span className={styles.dayMeta}>
                {t.dayMeta(
                  dayItems.length,
                  relativeDay(date, latestDate, lang),
                )}
              </span>
            </header>

            {lead && (
              // 当天头条用规范的结论条：pink 底、左边红线
              <p className={styles.lead}>
                <span className={styles.leadTag}>{t.topStory}</span>
                <Money>{lead.title}</Money>
              </p>
            )}

            <div className={styles.cards}>
              {dayItems.map((it) => (
                <NewsCard key={it.id} item={it} />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
