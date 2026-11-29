import Cover from "@/components/Cover";
import Money from "@/components/Money";
import { formatDateLabel } from "@/lib/format";
import { dict, type Lang } from "@/lib/i18n";
import { getNews, topByHeat } from "@/lib/news";
import styles from "./Ranking.module.css";

export default function Ranking({ lang }: { lang: Lang }) {
  const t = dict[lang];
  const ranked = topByHeat(getNews(lang).items, 30);

  return (
    <div className={`container ${styles.page}`}>
      <header className={styles.hero}>
        <p className="eyebrow">{t.rankingTitle}</p>
        <h1 className="title">{t.rankingSub(ranked.length)}</h1>
      </header>

      <ol className={`card ${styles.list}`} data-variant="top">
        {ranked.map((item, i) => (
          <li key={item.id} className={styles.row} data-accent={item.accent}>
            <span className={`num ${styles.rank}`} data-rank={i + 1}>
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
                <span className="tag">{item.label}</span>
                <span>{item.sourceSite}</span>
                <span>{formatDateLabel(item.date, lang)}</span>
              </div>
            </div>
            {item.image && (
              <a
                className={styles.thumb}
                href={item.url}
                target="_blank"
                rel="noopener noreferrer"
                tabIndex={-1}
                aria-hidden="true"
              >
                <Cover src={item.image} width={400} />
              </a>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
