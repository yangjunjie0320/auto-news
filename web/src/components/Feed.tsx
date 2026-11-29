"use client";

import { useMemo, useState } from "react";
import { formatDateShort } from "@/lib/format";
import { dict, type Lang } from "@/lib/i18n";
import type { Brand, LabelMeta, NewsItem } from "@/lib/news";
import BrandBar from "./BrandBar";
import Timeline from "./Timeline";
import styles from "./Feed.module.css";

interface Props {
  items: NewsItem[];
  labels: LabelMeta[];
  brands: Brand[];
  /** 不筛选时从时间轴里跳过的条目（首页头条已在号牌里展示过）。 */
  skipWhenIdle?: string;
  lang: Lang;
}

/**
 * 「更多」每次至少补这么多条。只按天加载的话，6–7 月一天只有一两条，
 * 要点很多次才翻得动；不足就把后面几天并进同一批。
 */
const MIN_BATCH = 10;

/** 从第 from 天开始凑一批，返回这批结束（不含）的天下标。 */
function batchEnd(groups: [string, NewsItem[]][], from: number): number {
  let n = 0;
  let i = from;
  while (i < groups.length) {
    n += groups[i][1].length;
    i += 1;
    if (n >= MIN_BATCH) break;
  }
  return i;
}

/** 精选流：品牌栏 + 分类 tab + 搜索，三者联合筛选后交给 Timeline 渲染。 */
export default function Feed({
  items,
  labels,
  brands,
  skipWhenIdle,
  lang,
}: Props) {
  const t = dict[lang];
  const [label, setLabel] = useState<string>("all");
  // 新闻是官方事实，微博是增量观点，性质不同，值得能单独看
  const [kind, setKind] = useState<"all" | "web" | "weibo">("all");
  const [brand, setBrand] = useState<string | null>(null);
  const [query, setQuery] = useState<string>("");
  // 不筛选时只显示最新一天，点「更多」再按天往前补
  const [dayLimit, setDayLimit] = useState(1);

  const keyword = query.trim().toLowerCase();
  const filtering =
    keyword !== "" || brand !== null || label !== "all" || kind !== "all";

  // 分类计数跟随品牌筛选，否则选了 BYD 还显示全站的 66 条 Product Launch。
  // 反过来品牌计数不跟随分类，避免品牌栏的数字来回跳。
  const kindScope = useMemo(
    () => (kind === "all" ? items : items.filter((it) => it.kind === kind)),
    [items, kind],
  );

  const brandScope = useMemo(
    () =>
      brand ? kindScope.filter((it) => it.brands.includes(brand)) : kindScope,
    [kindScope, brand],
  );

  const visible = useMemo(() => {
    return kindScope.filter((it) => {
      if (label !== "all" && it.labelSlug !== label) return false;
      if (brand && !it.brands.includes(brand)) return false;
      if (!keyword) return true;
      return (
        it.title.toLowerCase().includes(keyword) ||
        it.points.some((p) => p.toLowerCase().includes(keyword))
      );
    });
  }, [kindScope, label, brand, keyword]);

  const groups = useMemo(() => {
    const map = new Map<string, NewsItem[]>();
    for (const it of visible) {
      if (!filtering && it.id === skipWhenIdle) continue;
      const bucket = map.get(it.date);
      if (bucket) bucket.push(it);
      else map.set(it.date, [it]);
    }
    return [...map.entries()];
  }, [visible, filtering, skipWhenIdle]);

  // 筛选时显示全部命中：搜索结果藏在「更多」后面读者会以为没搜到
  const shown = filtering ? groups : groups.slice(0, dayLimit);
  const nextEnd = filtering ? dayLimit : batchEnd(groups, dayLimit);
  const batch = groups.slice(dayLimit, nextEnd);
  const batchCount = batch.reduce((n, [, g]) => n + g.length, 0);
  const remaining = groups
    .slice(dayLimit)
    .reduce((n, [, g]) => n + g.length, 0);
  // groups 按日期倒序，批次里最后一天最早
  const batchRange =
    batch.length === 0
      ? ""
      : batch.length === 1
        ? formatDateShort(batch[0][0], lang)
        : `${formatDateShort(batch[batch.length - 1][0], lang)}–${formatDateShort(batch[0][0], lang)}`;

  const tabs = [{ name: t.all, slug: "all" }, ...labels];
  const hasWeibo = useMemo(
    () => items.some((it) => it.kind === "weibo"),
    [items],
  );
  const kinds = [
    { name: t.kinds.all, slug: "all" as const },
    { name: t.kinds.web, slug: "web" as const },
    { name: t.kinds.weibo, slug: "weibo" as const },
  ];
  const activeBrand = brand ? brands.find((b) => b.slug === brand) : null;

  return (
    <>
      <BrandBar
        brands={brands}
        active={brand}
        onSelect={(next) => {
          setBrand(next);
          // 新品牌下当前分类可能一条都没有，回到 All 免得显示空列表
          if (next && label !== "all") {
            const scope = items.filter((it) => it.brands.includes(next));
            if (!scope.some((it) => it.labelSlug === label)) setLabel("all");
          }
        }}
        total={items.length}
        t={t}
      />

      <div className={styles.bar}>
        {/* 来源用下划线标签，分类用填充药丸：形状不同，读者一眼能分出这是两种筛选。
            都做成同样的药丸会让人分不清哪排管什么。 */}
        {hasWeibo && (
          <div
            className={styles.scopes}
            role="tablist"
            aria-label={t.sourceType}
          >
            {kinds.map((k) => (
              <button
                key={k.slug}
                role="tab"
                aria-selected={kind === k.slug}
                className={styles.scope}
                data-active={kind === k.slug}
                onClick={() => {
                  setKind(k.slug);
                  // 换来源后当前分类可能一条都没有，回到 All 免得显示空列表
                  const scope =
                    k.slug === "all"
                      ? items
                      : items.filter((it) => it.kind === k.slug);
                  if (
                    label !== "all" &&
                    !scope.some((it) => it.labelSlug === label)
                  ) {
                    setLabel("all");
                  }
                }}
              >
                {k.name}
                <span className={styles.scopeCount}>
                  {k.slug === "all"
                    ? items.length
                    : items.filter((it) => it.kind === k.slug).length}
                </span>
              </button>
            ))}
          </div>
        )}

        <div className={styles.tabs} role="tablist">
          {tabs.map((t) => {
            const count =
              t.slug === "all"
                ? brandScope.length
                : brandScope.filter((i) => i.labelSlug === t.slug).length;
            return (
              <button
                key={t.slug}
                role="tab"
                aria-selected={label === t.slug}
                className={styles.tab}
                data-active={label === t.slug}
                onClick={() => setLabel(t.slug)}
              >
                {t.name}
                <span className={styles.count}>{count}</span>
              </button>
            );
          })}
        </div>

        <div className={styles.search}>
          <svg
            className={styles.searchIcon}
            viewBox="0 0 24 24"
            width="15"
            height="15"
            aria-hidden="true"
          >
            <circle
              cx="10.8"
              cy="10.8"
              r="6.4"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
            />
            <path
              d="M15.6 15.6l4 4"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            />
          </svg>
          <input
            className={styles.input}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.searchPlaceholder}
            aria-label={t.search}
          />
          {query && (
            <button
              className={styles.clear}
              onClick={() => setQuery("")}
              aria-label={t.clearSearch}
            >
              ×
            </button>
          )}
        </div>
      </div>

      {filtering && (
        <p className={styles.result}>
          {t.result(visible.length, activeBrand?.name ?? null, query.trim())}
          {(activeBrand || keyword) && (
            <button
              className={styles.reset}
              onClick={() => {
                setBrand(null);
                setQuery("");
                setLabel("all");
              }}
            >
              {t.reset}
            </button>
          )}
        </p>
      )}

      {groups.length === 0 ? (
        <p className={styles.empty}>{t.empty}</p>
      ) : (
        <Timeline groups={shown} lang={lang} />
      )}

      {batchCount > 0 && (
        <div className={styles.more}>
          <button
            className={styles.moreButton}
            onClick={() => setDayLimit(nextEnd)}
          >
            {t.showMore(batchRange, batchCount)}
          </button>
          <p className={styles.moreLeft}>{t.olderLeft(remaining)}</p>
        </div>
      )}
    </>
  );
}
