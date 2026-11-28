/**
 * 站点部署子路径（GitHub Pages 是 /auto-news），本地为空。
 *
 * next/link 和 _next 静态资源会自动加 basePath，但 metadata 里的 URL、
 * 普通 <a href> 指向 public/ 下的文件（如两个 RSS）不会，必须走 withBase。
 */
export const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export function withBase(path: string): string {
  return `${basePath}${path}`;
}
