import { pageMeta } from "@/lib/meta";
import About from "@/views/About";

export const metadata = pageMeta(
  "zh",
  "/about",
  "关于 — AUTOHOT",
  "AUTOHOT 的数据来源与生成方式。",
);

export default function Page() {
  return <About lang="zh" />;
}
