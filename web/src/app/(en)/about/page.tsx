import { pageMeta } from "@/lib/meta";
import About from "@/views/About";

export const metadata = pageMeta(
  "en",
  "/about",
  "About — AUTOHOT",
  "Where AUTOHOT's data comes from and how it is produced.",
);

export default function Page() {
  return <About lang="en" />;
}
