export const chinaDate = () => new Date(Date.now() + 8 * 3600000).toISOString().slice(0,10)

export function discoveryParams({ q, read, sort, period, start, end }, tag) {
  const params = { discovery:1, tag:tag === '全部' ? '' : tag }
  if (q) params.q = q
  if (read) params.read = read
  if (sort) params.sort = sort
  if (period === 'custom') return { ...params, start, end }
  if (period?.length === 4) return { ...params, start:period + '-01-01', end:period + '-12-31' }
  if (period) {
    params.end = chinaDate()
    params.start = new Date(Date.parse(params.end) - (Number(period) - 1) * 86400000).toISOString().slice(0,10)
  }
  return params
}
