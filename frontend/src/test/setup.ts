import '@testing-library/jest-dom/vitest'

// build.test.ts runs in the node environment, which has no window.
if (typeof window !== 'undefined') Object.defineProperty(window, 'scrollTo', { value: () => undefined, writable: true })
