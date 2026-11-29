self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()))
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'POST' || url.pathname !== '/share-target') return
  event.respondWith((async () => {
    const form = await event.request.formData()
    const parts = ['title', 'text', 'url'].map(key => form.get(key)).filter(value => typeof value === 'string' && value)
    const cache = await caches.open('shared-offer')
    await cache.put('/shared-offer', new Response(parts.join('\n')))
    return Response.redirect('/?shared=1', 303)
  })())
})
