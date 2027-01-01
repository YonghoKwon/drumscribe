import { readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'

const LIMIT = 200 * 1024
const manifest = JSON.parse(readFileSync('dist/.vite/manifest.json', 'utf8'))
const files = new Set()
const visit = (key) => {
  const entry = manifest[key]
  if (!entry || files.has(entry.file)) return
  files.add(entry.file)
  for (const next of entry.imports ?? []) visit(next)
}
visit('index.html')
if (!files.size) throw new Error('첫 화면 파일을 찾지 못했다')
const size = [...files].reduce((sum, file) => sum + gzipSync(readFileSync(`dist/${file}`)).length, 0)
console.log(`첫 화면 JS ${(size / 1024).toFixed(1)}KB / ${LIMIT / 1024}KB`)
if (size > LIMIT) process.exit(1)
