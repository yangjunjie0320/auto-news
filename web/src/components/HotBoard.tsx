import Link from "next/link";
import { dict, localePath, type Lang } from "@/lib/i18n";
import type { NewsItem } from "@/lib/news";
import Cover from "./Cover";
import Money from "./Money";
import styles from "./HotBoard.module.css";

/**
 * 今日头条 + 榜单。第 1 条放进深蓝卡（规范里深蓝卡放最重要的内容），
 * 整页唯一的大色块；2–5 条在旁边的白卡里列成编号榜单（顶边红线）。
 *
 * 排序依据是 build-data.py 的占位 heat，所以界面上不显示分数本身——
 * 假数据只用来排序，不当成事实展示给读者。
 */
export default function HotBoard({
  items,
  lang,
}: {
  items: NewsItem[];
  lang: Lang;
}) {
  const t = dict[lang];
  const [lead, ...rest] = items;
  if (!lead) return null;

  return (
    <section className={styles.board} aria-label={t.topStories}>
      <article className={`card ${styles.lead}`} data-variant="dark">
        {lead.image && (
          <a
            className={styles.leadCoverLink}
            href={lead.url}
            target="_blank"
            rel="noopener noreferrer"
            tabIndex={-1}
            aria-hidden="true"
          >
            {/* 首屏大图，不懒加载；易车图请求 800 宽 */}
            <Cover
              src={lead.image}
              width={800}
              eager
              className={styles.leadCover}
            />
          </a>
        )}
        <p className={styles.leadMeta}>
          {t.leadMeta(lead.label, lead.sourceSite)}
        </p>
        <h2 className={styles.leadTitle}>
          <a href={lead.url} target="_blank" rel="noopener noreferrer">
            <Money>{lead.title}</Money>
          </a>
        </h2>
        <ul className={styles.leadPoints}>
          {lead.points.map((p, i) => (
            <li key={i}>
              <Money>{p}</Money>
            </li>
          ))}
        </ul>
      </article>

      {rest.length > 0 && (
        <div className={`card ${styles.side}`} data-variant="top">
          <p className={styles.sideLabel}>{t.topStories}</p>
          <ol className={styles.list} start={2}>
            {rest.map((item, i) => (
              <li key={item.id} className={styles.row}>
                <span className={`num ${styles.rank}`}>{i + 2}</span>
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
          <Link href={localePath("/ranking", lang)} className={styles.more}>
            {t.fullRanking}
          </Link>
        </div>
      )}
    </section>
  );
}
