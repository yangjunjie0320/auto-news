// 封面图地址处理。纯函数，不读数据，客户端组件也可以引入。

const BITAUTO_SIZE = /\/appimage-\d+-w\d+\//;

/**
 * 按显示宽度取合适尺寸的封面图。易车图床的尺寸段可以随意改（800 宽的 PNG 有 500KB，
 * 列表缩略图只需要 400 宽）；其他图床的地址原样返回。
 */
export function coverAt(url: string, width: number): string {
  return BITAUTO_SIZE.test(url)
    ? url.replace(BITAUTO_SIZE, `/appimage-${width}-w0/`)
    : url;
}
