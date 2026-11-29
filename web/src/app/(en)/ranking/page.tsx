import { pageMeta } from "@/lib/meta";
import Ranking from "@/views/Ranking";

export const metadata = pageMeta(
  "en",
  "/ranking",
  "Trending — AUTOHOT",
  "The most notable China auto industry stories in the archive.",
);

export default function Page() {
  return <Ranking lang="en" />;
}
