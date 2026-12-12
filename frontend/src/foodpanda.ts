export function restaurantUrl(value: string): string | null {
  try {
    const url = new URL(value.trim())
    if (!['http:', 'https:'].includes(url.protocol) || !['foodpanda.pk', 'www.foodpanda.pk'].includes(url.host)) {
      return null
    }
    if (url.username || url.password || !/^\/restaurant\/[a-z0-9]+\/[a-z0-9-]+\/?$/i.test(url.pathname)) return null
    return 'https://foodpanda.pk' + url.pathname.replace(/\/$/, '').toLowerCase()
  } catch {
    return null
  }
}

export function restaurantLabel(url: string): string {
  return (url.split('/').at(-1) ?? '').replace(/-/g, ' ').replace(/\b[a-z]/g, letter => letter.toUpperCase())
}
