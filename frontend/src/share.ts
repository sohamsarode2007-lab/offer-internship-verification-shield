export const SHARED_CACHE = 'shared-offer'
export const SHARED_KEY = '/shared-offer'
export const MAX_SHARED_CHARS = 20000

export async function takeSharedText(): Promise<string> {
  try {
    if (typeof caches === 'undefined') return ''
    const cache = await caches.open(SHARED_CACHE)
    const hit = await cache.match(SHARED_KEY)
    if (!hit) return ''
    const text = await hit.text()
    await cache.delete(SHARED_KEY)
    return text.slice(0, MAX_SHARED_CHARS)
  } catch {
    return ''
  }
}

export function registerShareWorker(): void {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return
  navigator.serviceWorker.register('/sw.js').catch(() => undefined)
}
