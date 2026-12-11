// @vitest-environment node
import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { build } from 'vite'
import { afterAll, describe, expect, it } from 'vitest'

const FRONTEND = resolve(__dirname, '..')
const FIXTURES = resolve(FRONTEND, '../fixtures/demo')
const PICKER_TEXT = ['Demo letters (fictional)', 'All companies in these letters are fictional.', 'Emberlake: genuine offer']
const outDirs: string[] = []

/** Plain ASCII runs of 20+ characters from every demo letter; a bundler may escape other characters. */
function letterSnippets(): Map<string, string[]> {
  const snippets = new Map<string, string[]>()
  for (const file of readdirSync(FIXTURES).filter(f => f.endsWith('.txt'))) {
    const text = readFileSync(join(FIXTURES, file), 'utf8')
    snippets.set(file, text.match(/[A-Za-z0-9 ,.:()@-]{20,}/g)?.map(s => s.trim()).filter(s => s.length >= 20) ?? [])
  }
  return snippets
}

function allFiles(dir: string): string[] {
  return readdirSync(dir).flatMap(name => {
    const path = join(dir, name)
    return statSync(path).isDirectory() ? allFiles(path) : [path]
  })
}

async function buildWith(demo: boolean): Promise<string> {
  const outDir = mkdtempSync(join(tmpdir(), demo ? 'dist-demo-' : 'dist-normal-'))
  outDirs.push(outDir)
  const previous = process.env.VITE_DEMO
  if (demo) process.env.VITE_DEMO = '1'
  else delete process.env.VITE_DEMO
  try {
    await build({ root: FRONTEND, configFile: join(FRONTEND, 'vite.config.ts'), logLevel: 'silent',
      build: { outDir, emptyOutDir: true } })
  } finally {
    if (previous === undefined) delete process.env.VITE_DEMO
    else process.env.VITE_DEMO = previous
  }
  return allFiles(outDir).map(path => readFileSync(path, 'latin1')).join('\n')
}

afterAll(() => { for (const dir of outDirs) rmSync(dir, { recursive: true, force: true }) })

describe('production build', () => {
  it('without VITE_DEMO contains no demo letter text and no picker', async () => {
    const dist = await buildWith(false)
    for (const [file, snippets] of letterSnippets()) {
      expect(snippets.length, file).toBeGreaterThan(0)
      for (const snippet of snippets) expect(dist.includes(snippet), `${file}: ${snippet}`).toBe(false)
    }
    for (const text of PICKER_TEXT) expect(dist.includes(text), text).toBe(false)
    expect(dist.includes('fixtures/demo')).toBe(false)
  }, 180_000)

  it('with VITE_DEMO=1 contains every demo letter and the picker', async () => {
    const dist = await buildWith(true)
    for (const [file, snippets] of letterSnippets()) {
      for (const snippet of snippets) expect(dist.includes(snippet), `${file}: ${snippet}`).toBe(true)
    }
    for (const text of PICKER_TEXT) expect(dist.includes(text), text).toBe(true)
  }, 180_000)
})
