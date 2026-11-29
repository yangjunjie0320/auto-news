import type { Lang } from "./i18n";

// 纯函数，不读 news.json，客户端组件可以放心引入。

const WEEKDAYS_EN = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const WEEKDAYS_ZH = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
const MONTHS_EN = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

function parts(date: string): [number, number, number] {
  const [y, m, d] = date.split("-").map(Number);
  return [y, m, d];
}

/** "2026-08-01" -> "Aug 1" / "8月1日" */
export function formatDateShort(date: string, lang: Lang): string {
  const [, m, d] = parts(date);
  return lang === "zh" ? `${m}月${d}日` : `${MONTHS_EN[m - 1]} ${d}`;
}

/** "2026-08-01" -> "Sat, Aug 1" / "8月1日 周六" */
export function formatDateLabel(date: string, lang: Lang): string {
  const [y, m, d] = parts(date);
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  return lang === "zh"
    ? `${formatDateShort(date, lang)} ${WEEKDAYS_ZH[wd]}`
    : `${WEEKDAYS_EN[wd]}, ${formatDateShort(date, lang)}`;
}

/** 相对最新快照日期的自然语言天数。 */
export function relativeDay(date: string, latest: string, lang: Lang): string {
  const diff = Math.round(
    (Date.parse(`${latest}T00:00:00Z`) - Date.parse(`${date}T00:00:00Z`)) /
      86_400_000,
  );
  if (lang === "zh") {
    if (diff <= 0) return "今天";
    if (diff === 1) return "昨天";
    return `${diff} 天前`;
  }
  if (diff <= 0) return "today";
  if (diff === 1) return "yesterday";
  return `${diff} days ago`;
}
