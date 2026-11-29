import { pageMeta } from "@/lib/meta";
import Daily from "@/views/Daily";

export const metadata = pageMeta(
  "en",
  "/daily",
  "Daily digest — AUTOHOT",
  "A day-by-day recap of China's auto industry: launches, sales data and industry buzz.",
);

export default function Page() {
  return <Daily lang="en" />;
}
