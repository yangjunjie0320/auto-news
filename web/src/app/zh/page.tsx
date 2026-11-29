import { pageMeta } from "@/lib/meta";
import Home from "@/views/Home";

export const metadata = pageMeta(
  "zh",
  "/",
  "AUTOHOT — 中国汽车行业资讯",
  "每天汇集中国汽车行业的交付、新车、价格与政策资讯。",
);

export default function Page() {
  return <Home lang="zh" />;
}
