"use client";

import { useEffect, useRef, useState } from "react";
import { coverAt } from "@/lib/cover";
import styles from "./Cover.module.css";

interface Props {
  src: string;
  /** 请求的图片宽度（像素），一般取显示宽度的 2 倍 */
  width: number;
  /** 首屏的大图不懒加载 */
  eager?: boolean;
  className?: string;
}

/**
 * 新闻封面图，直接引用来源图床（build-data.py 的 cover_image 说明了为什么不转存）。
 * no-referrer：现在图床不校验 Referer，以后加了防盗链也不至于整站裂图。
 * alt 留空：图只是配图，标题就在旁边，读屏软件不必再念一遍。
 *
 * 加载失败时打上 data-failed，外层用 :has() 收起整块（见 NewsCard / HotBoard / Ranking 的样式），
 * 不显示裂图。必须是客户端组件才能接 onError；水合前就已失败的图 onError 不会再触发，
 * 所以挂载时再查一次 complete + naturalWidth。
 */
export default function Cover({ src, width, eager = false, className }: Props) {
  const ref = useRef<HTMLImageElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const img = ref.current;
    if (img && img.complete && img.naturalWidth === 0) setFailed(true);
  }, []);

  if (!src) return null;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- 静态导出没有图片优化服务，next/image 无用武之地
    <img
      ref={ref}
      className={`${styles.cover} ${className ?? ""}`}
      src={coverAt(src, width)}
      alt=""
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      referrerPolicy="no-referrer"
      data-failed={failed ? "" : undefined}
      onError={() => setFailed(true)}
    />
  );
}
