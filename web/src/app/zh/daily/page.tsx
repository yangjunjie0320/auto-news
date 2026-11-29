import { pageMeta } from "@/lib/meta";
import Daily from "@/views/Daily";

export const metadata = pageMeta(
  "zh",
  "/daily",
  "每日汇总 — AUTOHOT",
  "按天回顾中国汽车行业：新车发布、销量数据与车圈热点。",
);

export default function Page() {
  return <Daily lang="zh" />;
}
