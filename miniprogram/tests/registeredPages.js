// 保留主包顺序，并将分包相对路由还原为完整页面路径。
export function registeredPages(config) {
  const extra = (config.subPackages || []).flatMap(({ root, pages }) =>
    pages.map(page => ({ ...page, path: root + '/' + page.path })))
  return [...config.pages, ...extra]
}
