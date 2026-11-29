import { afterEach, describe, expect, it, vi } from 'vitest'
import { MAX_SHARED_CHARS, SHARED_KEY, takeSharedText } from './share'

function fakeCaches(initial?: string) {
  const store = new Map<string, string>()
  if (initial !== undefined) store.set(SHARED_KEY, initial)
  return {
    store,
    open: async () => ({
      match: async (key: string) => (store.has(key) ? new Response(store.get(key)) : undefined),
      delete: async (key: string) => store.delete(key),
    }),
  }
}

describe('takeSharedText', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('returns the shared text once and removes it', async () => {
    const fake = fakeCaches('Offer text\nhttps://example.test/x')
    vi.stubGlobal('caches', fake)
    expect(await takeSharedText()).toBe('Offer text\nhttps://example.test/x')
    expect(fake.store.size).toBe(0)
    expect(await takeSharedText()).toBe('')
  })

  it('returns nothing when nothing was shared or the Cache API is missing', async () => {
    vi.stubGlobal('caches', fakeCaches())
    expect(await takeSharedText()).toBe('')
    vi.stubGlobal('caches', undefined)
    expect(await takeSharedText()).toBe('')
  })

  it('limits the length', async () => {
    vi.stubGlobal('caches', fakeCaches('a'.repeat(MAX_SHARED_CHARS + 50)))
    expect((await takeSharedText()).length).toBe(MAX_SHARED_CHARS)
  })
})
