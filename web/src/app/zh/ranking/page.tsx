import { pageMeta } from "@/lib/meta";
import Ranking from "@/views/Ranking";

export const metadata = pageMeta(
  "zh",
  "/ranking",
  "热榜 — AUTOHOT",
  "收录新闻中最值得关注的中国汽车行业资讯。",
);

export default function Page() {
  return <Ranking lang="zh" />;
}
