import { pageMeta } from "@/lib/meta";
import Home from "@/views/Home";

export const metadata = pageMeta(
  "en",
  "/",
  "AUTOHOT — China auto industry news, in English",
  "Deliveries, launches, prices and policy from China's auto industry, translated into English every day.",
);

export default function Page() {
  return <Home lang="en" />;
}
