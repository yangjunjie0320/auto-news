// 界面文案的中英两份。英文是默认语言，挂在根路径；中文挂在 /zh 下。
// 纯数据，不读 news.json，客户端组件可以引入。

export type Lang = "en" | "zh";

const en = {
  htmlLang: "en",
  nav: {
    today: "Today",
    daily: "Daily digest",
    ranking: "Trending",
    about: "About",
    rss: "RSS",
    primary: "Sections",
  },
  /** 切换按钮上显示的是「另一种」语言的名字 */
  switchTo: "中文",
  switchToLabel: "切换到中文版",
  storiesToday: (n: number, total: number) =>
    `${n === 1 ? "1 story" : `${n} stories`} today, ${total} in the archive`,
  stories: (n: number) => (n === 1 ? "1 story" : `${n} stories`),
  topStories: "Top stories",
  todayEyebrow: (date: string) => `Today · ${date}`,
  showMore: (range: string, n: number) =>
    `Show ${range}: ${n === 1 ? "1 more story" : `${n} more stories`}`,
  olderLeft: (n: number) =>
    `${n === 1 ? "1 older story" : `${n} older stories`} not shown yet`,
  leadMeta: (label: string, site: string) => `${label}, from ${site}`,
  fullRanking: "See the full ranking",
  allBrands: "All brands",
  brandsLabel: "Brands",
  brandTitle: (name: string, n: number) =>
    `${name}: ${n} item${n === 1 ? "" : "s"}`,
  all: "All",
  kinds: { all: "Everything", web: "Reported", weibo: "Observed" },
  sourceType: "Source type",
  search: "Search",
  searchPlaceholder: "Search stories",
  clearSearch: "Clear search",
  result: (n: number, brand: string | null, q: string) =>
    `${n} ${n === 1 ? "item" : "items"}${brand ? ` from ${brand}` : ""}${q ? ` matching “${q}”` : ""}`,
  reset: "Reset",
  empty:
    "No stories match these filters. Clear the search or pick another brand.",
  dailyTitle: "Daily digest",
  dailySub: (n: number, days: number) => `${n} items across ${days} days`,
  dayMeta: (n: number, rel: string) =>
    `${n === 1 ? "1 item" : `${n} items`}, ${rel}`,
  topStory: "Top story",
  rankingTitle: "Trending",
  rankingSub: (n: number) => `The ${n} most notable stories in the archive`,
  footerCompiled: (sources: string, stamp: string) =>
    `Compiled from ${sources}. Updated ${stamp}.`,
  footerFeeds: "Feeds",
  feedEn: "RSS (English)",
  feedZh: "RSS（中文）",
};

export type Dict = typeof en;

const zh: Dict = {
  htmlLang: "zh-Hans",
  nav: {
    today: "今日",
    daily: "每日汇总",
    ranking: "热榜",
    about: "关于",
    rss: "RSS",
    primary: "栏目",
  },
  switchTo: "EN",
  switchToLabel: "Switch to English",
  storiesToday: (n, total) => `今日 ${n} 条，共收录 ${total} 条`,
  stories: (n) => `${n} 条`,
  topStories: "今日头条",
  todayEyebrow: (date) => `今日 · ${date}`,
  showMore: (range, n) => `显示 ${range}，再加 ${n} 条`,
  olderLeft: (n) => `还有 ${n} 条更早的新闻`,
  leadMeta: (label, site) => `${label}，来自${site}`,
  fullRanking: "查看完整热榜",
  allBrands: "全部品牌",
  brandsLabel: "品牌",
  brandTitle: (name, n) => `${name}：${n} 条`,
  all: "全部",
  kinds: { all: "全部来源", web: "新闻", weibo: "微博" },
  sourceType: "来源类型",
  search: "搜索",
  searchPlaceholder: "搜索新闻",
  clearSearch: "清空搜索",
  result: (n, brand, q) =>
    `${brand ? `${brand} ` : ""}${q ? `匹配「${q}」的` : ""}共 ${n} 条`,
  reset: "重置",
  empty: "没有符合条件的新闻。清空搜索或换一个品牌试试。",
  dailyTitle: "每日汇总",
  dailySub: (n, days) => `${days} 天，共 ${n} 条`,
  dayMeta: (n, rel) => `${n} 条，${rel}`,
  topStory: "当日头条",
  rankingTitle: "热榜",
  rankingSub: (n) => `收录新闻中最值得关注的 ${n} 条`,
  footerCompiled: (sources, stamp) => `资讯来自${sources}。更新于 ${stamp}。`,
  footerFeeds: "订阅",
  feedEn: "RSS (English)",
  feedZh: "RSS（中文）",
};

export const dict: Record<Lang, Dict> = { en, zh };

/** 站内路径加语言前缀：("/daily", "zh") -> "/zh/daily/" */
export function localePath(path: string, lang: Lang): string {
  // 与 next.config 的 trailingSlash 一致，直接给出最终地址，免一次跳转
  const full = lang === "en" ? path : path === "/" ? "/zh" : `/zh${path}`;
  return full.endsWith("/") ? full : `${full}/`;
}

/** 从当前路径（不含 basePath）拆出语言和语言无关的路径。 */
export function splitPath(pathname: string): { lang: Lang; path: string } {
  if (pathname === "/zh" || pathname.startsWith("/zh/")) {
    const rest = pathname.slice(3).replace(/\/$/, "");
    return { lang: "zh", path: rest || "/" };
  }
  return { lang: "en", path: pathname.replace(/(.)\/$/, "$1") || "/" };
}
