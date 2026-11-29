import raw from "@/data/news.json";
import type { Lang } from "./i18n";

// 本模块读取 news.json，只能在服务端组件里引入。
// 客户端组件只能 import type；日期格式化等纯函数放在 lib/format.ts。

export type Accent = "cyan" | "emerald" | "rose" | "amber";

export interface NewsItem {
  id: string;
  /** 来源类型：新闻站文章还是微博观点。旧数据没有这个字段时按 "web" 处理 */
  kind: "web" | "weibo";
  /**
   * 翻译环节挑出的关键数字（含单位）。**目前没有界面消费它。**
   *
   * 原本想在卡片上单独列一行做扫读锚点，实测否决了：47/76 的标题本来就以
   * 数字开头（数字就是新闻本身），单独再列一次是同一个数字隔几个词出现两遍。
   * 真正让数字突出的是等宽数字排版，那个已经在正文里生效了。
   *
   * 字段保留是因为它搭在同一次 LLM 调用里、不额外花钱，以后做对比视图
   * 或数据页时能直接用。
   */
  figure: string;
  title: string;
  points: string[];
  label: string;
  labelSlug: string;
  accent: Accent;
  source: string;
  sourceSite: string;
  url: string;
  /** 封面图（来源图床的直链），没有时为空串。易车的地址可换尺寸，见 lib/cover.ts */
  image: string;
  publishedAt: string;
  date: string;
  time: string;
  heat: number;
  featured: boolean;
  /** false 表示没有英文翻译、回退了中文原文 */
  translated: boolean;
  /** 命中的品牌 slug，已按 exportRank 排序 */
  brands: string[];
}

export interface Brand {
  slug: string;
  name: string;
  origin: "CN" | "INTL";
  /** 出海销量粗排（估计值，见 src/data/brands.json 的说明） */
  exportRank: number;
  /** 当前快照里命中的条目数 */
  count: number;
}

export interface Rate {
  /** 1 CNY 折合多少 USD */
  cnyToUsd: number;
  fetchedAt: string;
  source: string;
  /** true 表示构建时拉取失败、用了兜底值 */
  stale: boolean;
}

export interface LabelMeta {
  name: string;
  slug: string;
  accent: Accent;
}

/** news.json 里的原始条目：英文字段在顶层，中文原文并列放在 zh 里。 */
interface RawItem extends NewsItem {
  zh: {
    title: string;
    points: string[];
    label: string;
    source: string;
    sourceSite: string;
  };
}

interface NewsData {
  generatedAt: string;
  rate: Rate;
  labels: (LabelMeta & { nameZh: string })[];
  brands: Brand[];
  sources: string[];
  sourcesZh: string[];
  items: RawItem[];
}

const data = raw as unknown as NewsData;

export const generatedAt: string = data.generatedAt;
export const rate: Rate = data.rate;
/** 品牌，已按 exportRank 升序（出海销量粗排）。品牌名两种语言都用原写法。 */
export const brands: Brand[] = data.brands;

/** 把原始条目挑成某一种语言。去掉 zh 字段，避免另一种语言被序列化进页面。 */
function localize(it: RawItem, lang: Lang): NewsItem {
  const { zh, ...rest } = it;
  if (lang === "en") return rest;
  return {
    ...rest,
    title: zh.title,
    points: zh.points,
    label: zh.label,
    source: zh.source,
    sourceSite: zh.sourceSite,
    // 中文版显示的就是原文，不存在「未翻译」
    translated: true,
  };
}

export interface NewsSet {
  /** 全部条目，已按发布时间倒序。 */
  items: NewsItem[];
  labels: LabelMeta[];
  sources: string[];
  /** 数据快照里最新的一天，用作“今日”。 */
  latestDate: string;
  /** 英文版里回退成中文的条目数（中文版恒为 0） */
  untranslated: number;
}

const cache = new Map<Lang, NewsSet>();

export function getNews(lang: Lang): NewsSet {
  const hit = cache.get(lang);
  if (hit) return hit;
  const items = data.items.map((it) => localize(it, lang));
  const set: NewsSet = {
    items,
    labels: data.labels.map(({ nameZh, ...l }) =>
      lang === "zh" ? { ...l, name: nameZh } : l,
    ),
    sources: lang === "zh" ? data.sourcesZh : data.sources,
    latestDate: items[0]?.date ?? "",
    untranslated:
      lang === "en" ? data.items.filter((it) => !it.translated).length : 0,
  };
  cache.set(lang, set);
  return set;
}

export function itemsByDate(items: NewsItem[], date: string): NewsItem[] {
  return items.filter((it) => it.date === date);
}

/** 按关注度取榜单；同分时较新的排前面（items 已按时间倒序）。 */
export function topByHeat(items: NewsItem[], limit: number): NewsItem[] {
  return [...items].sort((a, b) => b.heat - a.heat).slice(0, limit);
}

/** 把条目按日期分组，返回 [日期, 条目[]][]，日期倒序。 */
export function groupByDate(items: NewsItem[]): [string, NewsItem[]][] {
  const map = new Map<string, NewsItem[]>();
  for (const it of items) {
    const bucket = map.get(it.date);
    if (bucket) bucket.push(it);
    else map.set(it.date, [it]);
  }
  return [...map.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1));
}
