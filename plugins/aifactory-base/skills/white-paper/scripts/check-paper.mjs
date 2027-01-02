#!/usr/bin/env node
// Mechanical checks for a white paper on a VitePress docs site. No dependencies.
//
//   node scripts/check-paper.mjs <paper.md> [--publish] [--root <repo>] [--base </Base/>] [--no-readout]
//
// Review mode (the default) lists open placeholders without failing and warns
// about a missing papers: list or publications.ts entry (when those files exist).
// --publish treats both as errors. Exits 1 when there are errors, 2 on bad usage.

import fs from 'node:fs'
import path from 'node:path'

const WORDS_PER_MINUTE = 230
const REQUIRED_SECTIONS = ['Introduction', 'Conclusion', 'References', 'How to Cite']
const MONTH =
  /\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b/

// [pattern, label, suggestion]
const STYLE_FLAGS = [
  [/\brevolution(ary|i[sz]e[sd]?|i[sz]ing)\b/i, 'revolutionary', 'say what changed, and by how much'],
  [/\bgame[- ]chang(er|ers|ing)\b/i, 'game-changing', 'say what changed, and by how much'],
  [/\bcutting[- ]edge\b/i, 'cutting-edge', 'name the technique'],
  [/\b(best|world)[- ]in[- ]class\b|\bworld[- ]class\b/i, 'best-in-class', 'compare to a named baseline'],
  [/\bseamless(ly)?\b/i, 'seamless', 'name the friction that was removed'],
  [/\bsynerg(y|ies|istic)\b/i, 'synergy', 'say what each part contributes'],
  [/\bparadigm shift\b/i, 'paradigm shift', 'say what changed'],
  [/\bunlock(s|ed|ing)?\b/i, 'unlock', 'say what becomes possible'],
  [/\bsupercharg(e|es|ed|ing)\b/i, 'supercharge', 'give the number'],
  [/\bdelv(e|es|ed|ing)\b/i, 'delve', 'cut it, or use "examine"'],
  [/\bleverag(e|es|ed|ing)\b/i, 'leverage', 'use, apply, or build on'],
  [/\butili[sz](e|es|ed|ing|ation)\b/i, 'utilize', 'use'],
  [/\bharness(es|ed|ing)? the power\b/i, 'harness the power', 'say what it does'],
  [/\bnavigat(e|es|ing) the complexit/i, 'navigate the complexities', 'name the hard part'],
  [/\bever[- ]evolving\b/i, 'ever-evolving', 'cut it'],
  [/\bin today'?s\b/i, "in today's…", 'start with the problem'],
  [/\bit is (important|worth|crucial) to note\b/i, 'it is important to note', 'state the point'],
  [/\bplays? an? (crucial|pivotal|vital|key) role\b/i, 'plays a crucial role', 'say what it does'],
  [/\bin conclusion\b/i, 'in conclusion', 'the heading already says so'],
]

// ---------------------------------------------------------------- arguments

function usage() {
  console.log('Usage: node check-paper.mjs <paper.md> [--publish] [--root <repo>] [--base </Base/>] [--no-readout]')
}

const args = process.argv.slice(2)
let publish = false
let noReadout = false
let rootArg = null
let baseArg = null
let file = null
for (let i = 0; i < args.length; i++) {
  const a = args[i]
  if (a === '--publish') publish = true
  else if (a === '--no-readout') noReadout = true
  else if (a === '--root') {
    rootArg = args[++i]
    if (!rootArg) {
      console.error('Missing value for --root')
      usage()
      process.exit(2)
    }
  } else if (a === '--base') {
    baseArg = args[++i]
    if (!baseArg) {
      console.error('Missing value for --base')
      usage()
      process.exit(2)
    }
  } else if (a === '-h' || a === '--help') {
    usage()
    process.exit(0)
  } else if (!file) file = a
  else {
    console.error(`Unexpected argument: ${a}`)
    usage()
    process.exit(2)
  }
}
if (!file) {
  usage()
  process.exit(2)
}

const abs = path.resolve(file)
if (!fs.existsSync(abs)) {
  console.error(`File not found: ${file}`)
  process.exit(2)
}

function findRoot(start) {
  for (let dir = start; ; dir = path.dirname(dir)) {
    if (fs.existsSync(path.join(dir, 'docs', '.vitepress'))) return dir
    if (path.dirname(dir) === dir) return null
  }
}

function normalizeBase(raw) {
  if (!raw) return null
  let b = raw.trim()
  if (!b.startsWith('/')) b = `/${b}`
  if (!b.endsWith('/')) b = `${b}/`
  return b === '//' ? '/' : b
}

function detectBase(rootDir) {
  if (!rootDir) return null
  for (const name of ['config.mts', 'config.ts', 'config.mjs', 'config.js']) {
    const cfgPath = path.join(rootDir, 'docs', '.vitepress', name)
    if (!fs.existsSync(cfgPath)) continue
    const text = fs.readFileSync(cfgPath, 'utf8')
    const constMatch = text.match(/const\s+base\s*=\s*[^;\n]*?\|\|\s*['"]([^'"]+)['"]/)
    if (constMatch) return normalizeBase(constMatch[1])
    const propMatch = text.match(/^\s*base\s*:\s*['"]([^'"]+)['"]/m)
    if (propMatch) return normalizeBase(propMatch[1])
  }
  return null
}

const root = rootArg ? path.resolve(rootArg) : (findRoot(path.dirname(abs)) ?? findRoot(process.cwd()))
const siteBase = baseArg ? normalizeBase(baseArg) : detectBase(root)
const slug = path.basename(abs, '.md')
const relFile = root ? path.relative(root, abs) : file
const isUnpublished = /(^|[\\/])drafts[\\/]/.test(relFile) || slug.startsWith('_')

// The site path this page has once published: its location under docs/, with
// any drafts/ segment and a leading "_" dropped.
function publishedLink(absPath, rootDir) {
  const bare = path.basename(absPath, '.md').replace(/^_/, '')
  if (!rootDir) return `/white-papers/${bare}`
  const parts = path.relative(path.join(rootDir, 'docs'), absPath).split(path.sep)
  parts.pop()
  return `/${[...parts.filter((d) => d !== 'drafts'), bare].join('/')}`
}
const pageLink = publishedLink(abs, root)
const publishedPath = root ? path.join('docs', `${pageLink.slice(1)}.md`) : `${pageLink.slice(1)}.md`
const figureHint = `${pageLink}/figure-1.svg`
const indexHint = path.join('docs', path.dirname(pageLink.slice(1)), 'index.md')

// ---------------------------------------------------------------- reporting

const errors = []
const warnings = []
const placeholders = []
const error = (line, msg) => errors.push({ line, msg })
const warn = (line, msg) => warnings.push({ line, msg })
const plural = (k, word) => `${k} ${word}${k === 1 ? '' : 's'}`
const lineList = (ns) => {
  const u = [...new Set(ns)].sort((a, b) => a - b)
  return u.length > 8 ? `${u.slice(0, 8).join(', ')}, …` : u.join(', ')
}

// ---------------------------------------------------------------- parsing

const lines = fs.readFileSync(abs, 'utf8').split(/\r?\n/)

function unquote(s) {
  s = s.trim()
  if (s.length >= 2 && s[0] === "'" && s.at(-1) === "'") return s.slice(1, -1).replace(/''/g, "'")
  if (s.length >= 2 && s[0] === '"' && s.at(-1) === '"') return s.slice(1, -1).replace(/\\"/g, '"')
  return s
}

let fmEnd = -1
const fm = {}
if (lines[0]?.trim() === '---') {
  for (let j = 1; j < lines.length; j++) {
    if (lines[j].trim() === '---') {
      fmEnd = j
      break
    }
  }
}
if (fmEnd < 0) {
  error(1, 'No frontmatter block (--- … ---) at the top of the file')
} else {
  let templateNote = false
  for (let j = 1; j < fmEnd; j++) {
    const m = lines[j].match(/^(title|description|readout):\s*(.*)$/)
    if (m) fm[m[1]] = { value: unquote(m[2]), line: j + 1 }
    if (!templateNote && /^\s*#.*(never published|Copy this file)/i.test(lines[j])) {
      warn(j + 1, 'Template instructions are still in the frontmatter; delete them')
      templateNote = true
    }
  }
}

// Body lines with code fences, inline code, and HTML comments masked out.
const body = []
let fence = null
let inComment = false
for (let j = fmEnd + 1; j < lines.length; j++) {
  const raw = lines[j]
  const n = j + 1
  if (!inComment) {
    const f = raw.match(/^\s{0,3}(`{3,}|~{3,})/)
    if (fence) {
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length && /^[\s`~]*$/.test(raw)) fence = null
      body.push({ n, text: '', code: true })
      continue
    }
    if (f) {
      fence = f[1]
      body.push({ n, text: '', code: true })
      continue
    }
  }
  let out = ''
  let rest = raw
  while (rest.length) {
    if (inComment) {
      const k = rest.indexOf('-->')
      if (k < 0) rest = ''
      else {
        rest = rest.slice(k + 3)
        inComment = false
      }
    } else {
      const k = rest.indexOf('<!--')
      if (k < 0) {
        out += rest
        rest = ''
      } else {
        out += rest.slice(0, k)
        rest = rest.slice(k + 4)
        inComment = true
      }
    }
  }
  body.push({ n, text: out.replace(/(`+)[^`]*?\1/g, ' '), code: false })
}
if (fence) error(null, 'A code fence is never closed')
if (inComment) warn(null, 'An HTML comment is never closed (<!-- without -->)')

const prose = body.filter((l) => !l.code)

// Headings and sections
const headings = []
let h2 = null
for (const l of body) {
  if (!l.code) {
    const m = l.text.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/)
    if (m) {
      const level = m[1].length
      headings.push({ n: l.n, level, text: m[2].trim() })
      if (level <= 2) h2 = level === 2 ? m[2].trim() : null
    }
  }
  l.section = h2?.toLowerCase() ?? ''
}
const inBackMatter = (l) => l.section === 'references' || l.section === 'how to cite'

// Abstract container
let absStart = -1
let absEnd = -1
for (let k = 0; k < body.length; k++) {
  const t = body[k].text
  if (absStart < 0 && /^\s*:::+\s*\w+\s+Abstract\b/i.test(t)) absStart = k
  else if (absStart >= 0 && /^\s*:::+\s*$/.test(t)) {
    absEnd = k
    break
  }
}
const inAbstract = (l) => absStart >= 0 && l.n > body[absStart].n && (absEnd < 0 || l.n < body[absEnd].n)

function countWords(s) {
  if (/^\s*:::/.test(s)) return 0
  s = s
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&[a-z]+;/gi, ' ')
  return s.split(/\s+/).filter((t) => /[\p{L}\p{N}]/u.test(t)).length
}

// ---------------------------------------------------------------- frontmatter checks

for (const key of ['title', 'description']) {
  const v = fm[key]
  if (fmEnd >= 0 && (!v || !v.value)) error(null, `Frontmatter has no ${key}`)
  else if (v && /\[[^\]]+\]/.test(v.value)) placeholders.push({ line: v.line, text: `${key}: ${v.value}` })
}
if (fm.description?.value.length > 160)
  warn(fm.description.line, `Description is ${fm.description.value.length} characters; keep it to about 160 for search results and link previews`)

// ---------------------------------------------------------------- placeholders

const CITE_INNER = /^\s*\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*\s*$/
for (const l of prose) {
  const re = /\[([^[\]\n]+)\]/g
  let m
  while ((m = re.exec(l.text))) {
    const inner = m[1]
    const start = m.index
    const after = l.text[start + m[0].length]
    const before = l.text[start - 1]
    if (after === '(') continue
    if (after === '[' || before === ']') continue
    if (after === ':' && l.text.slice(0, start).trim() === '') continue
    if (inner.startsWith('^') || /^[ xX]$/.test(inner)) continue
    if (CITE_INNER.test(inner)) continue
    placeholders.push({ line: l.n, text: m[0] })
  }
}

// ---------------------------------------------------------------- headings

const h1s = headings.filter((h) => h.level === 1)
if (h1s.length === 0) error(null, 'No H1 heading (# Title)')
if (h1s.length > 1) error(h1s[1].n, `More than one H1 (lines ${lineList(h1s.map((h) => h.n))}); the page title is the only H1`)
if (h1s[0] && fm.title?.value && h1s[0].text !== fm.title.value)
  warn(h1s[0].n, `H1 "${h1s[0].text}" doesn't match the frontmatter title "${fm.title.value}"`)
for (let k = 1; k < headings.length; k++) {
  const prev = headings[k - 1].level
  const cur = headings[k].level
  if (cur > prev + 1) warn(headings[k].n, `Heading jumps from H${prev} to H${cur}`)
}
const h2Names = new Set(headings.filter((h) => h.level === 2).map((h) => h.text.toLowerCase()))
for (const name of REQUIRED_SECTIONS) {
  if (!h2Names.has(name.toLowerCase())) warn(null, `No "## ${name}" section; papers share that frame`)
}

// ---------------------------------------------------------------- abstract

let abstractWords = null
if (absStart < 0) {
  ;(publish ? error : warn)(null, 'No "::: info Abstract" container')
} else if (absEnd < 0) {
  error(body[absStart].n, 'The Abstract container is never closed with :::')
} else {
  const absLines = prose.filter(inAbstract)
  abstractWords = absLines.reduce((s, l) => s + countWords(l.text), 0)
  const hasPlaceholder = placeholders.some((p) => p.line > body[absStart].n && p.line < body[absEnd].n)
  if (!hasPlaceholder && (abstractWords < 150 || abstractWords > 250))
    warn(body[absStart].n, `Abstract is ${abstractWords} words; aim for 150–250`)
}

if (h2Names.has('executive summary')) {
  const at = headings.find((h) => h.text.toLowerCase() === 'executive summary')
  warn(at?.n ?? null, 'Drop the Executive Summary: it repeats the Abstract')
}

// ---------------------------------------------------------------- citations

const refs = prose.filter((l) => l.section === 'references' && /^\s{0,3}\d+[.)]\s+\S/.test(l.text))
const bulletRefs = prose.filter((l) => l.section === 'references' && /^\s{0,3}[-*+]\s+\S/.test(l.text))
if (bulletRefs.length) warn(bulletRefs[0].n, 'References should be a numbered list so [n] citations line up')

const cited = new Map()
const firstOrder = []
for (const l of prose) {
  if (inBackMatter(l)) continue
  const re = /\[(\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*)\](?!\()/g
  let m
  while ((m = re.exec(l.text))) {
    if (inAbstract(l)) warn(l.n, 'Citation in the Abstract; keep the abstract free of citations')
    for (const part of m[1].split(',')) {
      const [a, b] = part.split(/[-–]/).map((x) => parseInt(x, 10))
      for (let k = a; k <= (b ?? a) && k - a < 200; k++) {
        if (!cited.has(k)) {
          cited.set(k, l.n)
          firstOrder.push({ k, n: l.n })
        }
      }
    }
  }
}
if (cited.size && !h2Names.has('references')) error(null, 'The text cites sources but there is no References section')
for (const [k, n] of cited) {
  if (k < 1 || k > refs.length) error(n, `Citation [${k}] has no entry in References (${refs.length} listed)`)
}
refs.forEach((r, i) => {
  if (!cited.has(i + 1)) warn(r.n, `Reference ${i + 1} is never cited in the text`)
})
for (let i = 1; i < firstOrder.length; i++) {
  if (firstOrder[i].k < firstOrder[i - 1].k) {
    warn(firstOrder[i].n, `[${firstOrder[i].k}] is first cited after [${firstOrder[i - 1].k}]; number references in order of first citation`)
    break
  }
}
if (!refs.length && !cited.size) warn(null, 'No references; a white paper usually cites prior work and the sources of its numbers')

// ---------------------------------------------------------------- links & images

const docsDir = root ? path.join(root, 'docs') : null
const exists = (p) => fs.existsSync(p)

function checkUrl(url, isImage, n) {
  if (/^https?:\/\/(www\.)?example\.(com|org)\b/i.test(url)) {
    placeholders.push({ line: n, text: url })
    return
  }
  if (/^http:\/\//i.test(url) && !/^http:\/\/localhost/i.test(url)) return warn(n, `Use https: ${url}`)
  if (/^[a-z][a-z\d+.-]*:/i.test(url) || url.startsWith('//') || url.startsWith('#')) return
  if (siteBase && siteBase !== '/' && url.startsWith(siteBase)) {
    return error(n, `Drop the ${siteBase} prefix from ${url}; the base is added automatically`)
  }
  if (!url.startsWith('/')) {
    return warn(n, `Use a root-absolute path instead of ${url} (for example ${figureHint}) so it works from every page`)
  }
  if (!docsDir) return
  let p
  try {
    p = decodeURI(url.split(/[?#]/)[0])
  } catch {
    p = url.split(/[?#]/)[0]
  }
  if (isImage) {
    if (!exists(path.join(docsDir, 'public', p))) error(n, `Image not found: docs/public${p}`)
    return
  }
  const bare = p.replace(/\.(md|html)$/, '')
  const candidates = p.endsWith('/')
    ? [path.join(docsDir, p, 'index.md')]
    : [path.join(docsDir, `${bare}.md`), path.join(docsDir, bare, 'index.md'), path.join(docsDir, 'public', p)]
  const hit = candidates.find(exists)
  if (!hit) return error(n, `Internal link target not found: ${url}`)
  const relHit = path.relative(docsDir, hit)
  if (/(^|[\\/])drafts[\\/]/.test(relHit) || path.basename(hit).startsWith('_'))
    error(n, `${url} points to an unpublished page`)
}

for (const l of prose) {
  const md = /(!?)\[([^\]]*)\]\(\s*<?([^)\s>]*)>?(?:\s+["'][^"']*["'])?\s*\)/g
  let m
  while ((m = md.exec(l.text))) {
    const isImage = m[1] === '!'
    if (isImage && !m[2].trim()) warn(l.n, 'Image has no alt text')
    if (m[3]) checkUrl(m[3], isImage, l.n)
  }
  const html = /<(img|a)\b[^>]*?\b(src|href)\s*=\s*["']([^"']+)["'][^>]*>/gi
  while ((m = html.exec(l.text))) {
    const tag = m[0]
    if (m[1].toLowerCase() === 'img' && !/\balt\s*=\s*(?:"[^"]+"|'[^']+')/i.test(tag)) warn(l.n, 'Image has no alt text')
    checkUrl(m[3], m[1].toLowerCase() === 'img', l.n)
  }
}

// ---------------------------------------------------------------- figures and readout

const figureCount = prose.filter((l) => /<ResearchFigure\b|!\[[^\]]*\]\(/.test(l.text)).length
if (figureCount < 3) warn(null, `${plural(figureCount, 'figure')}; aim for 3–6`)

if (!noReadout && fm.readout?.value !== 'false') {
  const flag = publish ? error : warn
  const players = prose.flatMap((l) => {
    const m = l.text.match(/<ReadoutPlayer\b[^>]*?\bsrc\s*=\s*["']([^"']+)["']/)
    return m ? [{ n: l.n, src: m[1] }] : []
  })
  const want = `${pageLink}/readout.mp3`
  if (!players.length) {
    flag(null, `No <ReadoutPlayer src="${want}" />; record the readout, or set readout: false`)
  } else {
    const { n, src } = players[0]
    if (src !== want) flag(n, `ReadoutPlayer src should be ${want}`)
    const title = prose.find((l) => /^#\s/.test(l.text))
    if (title && prose.some((l) => l.n > title.n && l.n < n && l.text.trim())) flag(n, 'ReadoutPlayer belongs directly under the title')
  }
}

// ---------------------------------------------------------------- meta block, length

const words = prose.filter((l) => !inBackMatter(l)).reduce((s, l) => s + countWords(l.text), 0)
const minutes = Math.max(1, Math.round(words / WORDS_PER_MINUTE))
const meta = prose.find((l) => /\bmin read\b/i.test(l.text))
if (!meta) {
  warn(null, 'No "N min read" in the meta block under the title')
} else {
  const m = meta.text.match(/(\d+)\s*min read/i)
  if (m && Math.abs(parseInt(m[1], 10) - minutes) > 1) warn(meta.n, `Meta block says ${m[1]} min read; the estimate is ${minutes}`)
  const hasPlaceholder = placeholders.some((p) => p.line === meta.n)
  if (!hasPlaceholder && !MONTH.test(meta.text)) warn(meta.n, 'Meta block has no "Month YYYY" date')
}

// Count tag chips only inside the .paper-meta block (or header region before Abstract/first H2).
let metaTagLines = []
const metaOpen = prose.findIndex((l) => /<div\b[^>]*class=["'][^"']*\bpaper-meta\b[^"']*["']/i.test(l.text))
if (metaOpen >= 0) {
  for (let k = metaOpen; k < prose.length; k++) {
    metaTagLines.push(prose[k])
    if (k > metaOpen && /<\/div>/i.test(prose[k].text)) break
  }
} else {
  const titleIdx = prose.findIndex((l) => /^#\s/.test(l.text))
  const stopIdx = prose.findIndex((l, i) => i > titleIdx && (/^:::|^##\s/.test(l.text)))
  if (titleIdx >= 0) metaTagLines = prose.slice(titleIdx + 1, stopIdx > titleIdx ? stopIdx : prose.length)
}
const tagCount = metaTagLines.reduce((s, l) => s + (l.text.match(/class=["']tag["']/g) ?? []).length, 0)
if (tagCount === 0) warn(null, 'No tag chips (<span class="tag">Topic</span>) in the meta block')
else if (tagCount > 5) warn(null, `${tagCount} tag chips; two to four keep the card readable`)

if (placeholders.length === 0 && words < 1500) warn(null, `${words} words is short for a white paper; check the argument is complete`)
if (words > 8000) warn(null, `${words} words is long; consider splitting it into two papers`)

const cite = prose.filter((l) => l.section === 'how to cite').map((l) => l.text).join(' ')
if (cite && !cite.includes(pageLink) && !slug.startsWith('_'))
  warn(null, `How to Cite doesn't link to ${pageLink}`)

// ---------------------------------------------------------------- style

const emDash = []
const doubleHyphen = []
const styleHits = new Map()
const styleLines = [...prose.map((l) => ({ n: l.n, text: l.text }))]
for (const key of ['title', 'description']) if (fm[key]) styleLines.push({ n: fm[key].line, text: fm[key].value })
for (const l of styleLines) {
  if (l.text.includes('—')) emDash.push(l.n)
  if (/\w --? \w|\w--\w/.test(l.text.replace(/<!--|-->/g, ''))) doubleHyphen.push(l.n)
  for (const [re, label, fix] of STYLE_FLAGS) {
    if (re.test(l.text)) {
      if (!styleHits.has(label)) styleHits.set(label, { fix, lines: [] })
      styleHits.get(label).lines.push(l.n)
    }
  }
}
if (emDash.length)
  warn(emDash[0], `Em dash on line(s) ${lineList(emDash)}; house style uses a colon, a comma, parentheses, or two sentences`)
if (doubleHyphen.length) warn(doubleHyphen[0], `Hyphen used as a dash on line(s) ${lineList(doubleHyphen)}`)
for (const [label, { fix, lines: ns }] of styleHits)
  warn(ns[0], `"${label}" on line(s) ${lineList(ns)}: ${fix}`)

// ---------------------------------------------------------------- registration

let listed = null
let inPublications = null
let listedIn = null
if (root) {
  const esc = pageLink.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const indexPaths = [
    path.join(root, 'docs', path.dirname(pageLink.slice(1)), 'index.md'),
    path.join(root, 'docs', 'white-papers', 'index.md'),
  ].filter((p, i, a) => a.indexOf(p) === i)
  const publicationsPath = path.join(root, 'docs', '.vitepress', 'publications.ts')
  const linkRe = new RegExp(`^\\s*(-\\s*)?link:\\s*['"]?${esc}['"]?\\s*$`)
  for (const indexPath of indexPaths) {
    if (!exists(indexPath)) continue
    const idx = fs.readFileSync(indexPath, 'utf8').split(/\r?\n/)
    const end = idx.indexOf('---', 1)
    if (end <= 0) continue
    const front = idx.slice(1, end)
    if (!front.some((l) => /^papers:\s*/.test(l))) continue
    if (front.some((l) => linkRe.test(l))) {
      listed = true
      listedIn = path.relative(root, indexPath)
      break
    }
    listed = false
  }
  if (exists(publicationsPath)) {
    const linesPub = fs.readFileSync(publicationsPath, 'utf8').split(/\r?\n/)
    const linkLiteralRe = new RegExp(`['"\`]${esc}['"\`]`)
    inPublications = linesPub.some((l) => !/^\s*\/\//.test(l) && linkLiteralRe.test(l))
  }
}

if (publish) {
  if (isUnpublished) error(null, `${relFile} is excluded from the site; move it to ${publishedPath} first`)
  if (listed === false) error(null, `No entry with link: ${pageLink} in the papers: list in ${indexHint}`)
  if (inPublications === false) error(null, `No entry for '${pageLink}' in docs/.vitepress/publications.ts`)
  for (const p of placeholders) error(p.line, `Placeholder left: ${p.text}`)
} else if (!isUnpublished) {
  if (listed === false) warn(null, `No entry with link: ${pageLink} in the papers: list in ${indexHint}; add it in the same pull request`)
  if (inPublications === false) warn(null, `No entry for '${pageLink}' in docs/.vitepress/publications.ts; add it in the same pull request`)
}
if (!root) warn(null, 'Could not find the repository root (docs/.vitepress); link, image, and registration checks were skipped. Pass --root <repo>.')

// ---------------------------------------------------------------- output

const byLine = (a, b) => (a.line ?? 0) - (b.line ?? 0)
const show = (items) => {
  for (const it of items.sort(byLine)) console.log(`  ${(it.line ? `L${it.line}` : '-').padEnd(6)}${it.msg ?? it.text}`)
}

console.log(`White paper check: ${relFile} (${publish ? 'publish' : 'review'} mode)`)
console.log(`  page ${pageLink}${siteBase ? ` · base ${siteBase}` : ''}${listed ? ` · listed in ${listedIn}` : ''}${inPublications ? ' · in publications.ts' : ''}`)
console.log(
  `  ${words.toLocaleString('en-US')} words · about ${minutes} min read · abstract ${abstractWords ?? '-'} words · ` +
    `${plural(refs.length, 'reference')}, ${cited.size} cited`,
)
if (errors.length) {
  console.log(`\nErrors (${errors.length})`)
  show(errors)
}
if (warnings.length) {
  console.log(`\nWarnings (${warnings.length})`)
  show(warnings)
}
if (!publish && placeholders.length) {
  console.log(`\nOpen placeholders (${placeholders.length})`)
  show(placeholders.slice(0, 60))
  if (placeholders.length > 60) console.log(`  …and ${placeholders.length - 60} more`)
}
console.log(
  `\n${errors.length ? 'FAIL' : 'PASS'}: ${errors.length} error(s), ${warnings.length} warning(s)` +
    (publish ? '' : `, ${placeholders.length} open placeholder(s)`),
)
process.exit(errors.length ? 1 : 0)
