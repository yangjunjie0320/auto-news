"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { withBase } from "@/lib/basePath";
import { dict, localePath, splitPath, type Lang } from "@/lib/i18n";
import CurrencySwitch from "./CurrencySwitch";
import ThemeSwitch from "./ThemeSwitch";
import styles from "./Masthead.module.css";

/**
 * 页首报头：在顶部红蓝条下面，品牌、栏目、订阅、语言和显示开关排成一行。
 * 取代原来的左侧栏 —— 带图标和分组标题的侧栏是后台模板的样子，
 * 这个站只有四个栏目，一行放得下。
 */
export default function Masthead({ lang }: { lang: Lang }) {
  const t = dict[lang];
  const { path } = splitPath(usePathname() || "/");
  const other: Lang = lang === "en" ? "zh" : "en";

  const nav = [
    { path: "/", label: t.nav.today },
    { path: "/daily", label: t.nav.daily },
    { path: "/ranking", label: t.nav.ranking },
    { path: "/about", label: t.nav.about },
  ];

  return (
    <div className="container">
      <header className={styles.masthead}>
        <Link href={localePath("/", lang)} className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            <svg viewBox="0 0 24 24" width="18" height="18">
              <path
                d="M3.4 14.2l1.3-4.1A2.6 2.6 0 0 1 7.2 8.3h9.6a2.6 2.6 0 0 1 2.5 1.8l1.3 4.1"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
              />
              <rect
                x="2.6"
                y="13.8"
                width="18.8"
                height="5"
                rx="1.8"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
              />
              <circle cx="7" cy="18.8" r="1.5" fill="currentColor" />
              <circle cx="17" cy="18.8" r="1.5" fill="currentColor" />
            </svg>
          </span>
          <span className={styles.wordmark}>AUTOHOT</span>
        </Link>

        <nav className={styles.nav} aria-label={t.nav.primary}>
          {nav.map((n) => (
            <Link
              key={n.path}
              href={localePath(n.path, lang)}
              className={styles.link}
              aria-current={path === n.path ? "page" : undefined}
            >
              {n.label}
            </Link>
          ))}
        </nav>

        <div className={styles.tools}>
          <a
            className={styles.text}
            href={withBase(lang === "zh" ? "/rss.zh.xml" : "/rss.xml")}
          >
            {t.nav.rss}
          </a>
          {/* 换语言是整页跳转而不是客户端路由：两种语言的 <html lang> 不同，
            需要重新加载才能生效 */}
          <a
            className={styles.text}
            href={withBase(localePath(path, other))}
            hrefLang={dict[other].htmlLang}
            lang={dict[other].htmlLang}
            aria-label={t.switchToLabel}
          >
            {t.switchTo}
          </a>
          {/* 中文版显示原文里的人民币价格，不做换算，货币开关只在英文版出现 */}
          {lang === "en" && <CurrencySwitch />}
          <ThemeSwitch />
        </div>
      </header>
    </div>
  );
}
