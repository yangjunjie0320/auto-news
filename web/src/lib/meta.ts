import type { Metadata } from "next";
import { withBase } from "./basePath";
import { localePath, type Lang } from "./i18n";

/** 页面 metadata：标题、描述，以及指向另一种语言同一页面的 hreflang。 */
export function pageMeta(
  lang: Lang,
  path: string,
  title: string,
  description: string,
): Metadata {
  return {
    title,
    description,
    alternates: {
      languages: {
        en: withBase(localePath(path, "en")),
        "zh-Hans": withBase(localePath(path, "zh")),
      },
    },
  };
}
