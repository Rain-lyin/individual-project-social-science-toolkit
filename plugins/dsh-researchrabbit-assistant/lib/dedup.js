// 文献导入、规范化、层内/层间去重核心。
// 去重思路复用 My-Paper-Search 已使用的规则（规范化 DOI / arXiv ID / 规范化题名+年份 / 第一作者兼容性），
// 并针对插件场景改为：文件内部去重 → 已有候选 + RAG 注册表 + 本插件此前导入的新候选。

export const MAX_IMPORT_RECORDS = 2000
export const MAX_IMPORT_BYTES = 6 * 1024 * 1024
export const TITLE_SIMILARITY_THRESHOLD = 0.92

export const CANONICAL_FIELDS = [
  { key: 'title', label: '标题', required: true },
  { key: 'authors', label: '作者' },
  { key: 'year', label: '年份' },
  { key: 'doi', label: 'DOI' },
  { key: 'abstract', label: '摘要' },
  { key: 'journal', label: '期刊' },
  { key: 'url', label: '原文链接' },
  { key: 'citation_count', label: '被引次数' },
  { key: 'source', label: '来源' },
  { key: 'language', label: '语言' },
  { key: 'keywords', label: '关键词' },
  { key: 'type', label: '文献类型' },
]

const HEADER_ALIASES = {
  title: ['title', 'paper title', 'article title', 'item title', 'document title', 'ti', 't1', '标题', '题名', '篇名', '论文标题'],
  authors: ['authors', 'author', 'creator', 'creators', 'author names', 'author name', 'au', 'a1', '作者'],
  year: ['year', 'publication year', 'pub year', 'published year', 'date', 'publication date', 'py', 'y1', '年份', '年'],
  doi: ['doi', 'digital object identifier', 'doi url', 'doi link', 'dc.identifier.doi', 'doi号'],
  abstract: ['abstract', 'summary', 'ab', 'n2', '摘要'],
  journal: ['journal', 'venue', 'publication', 'publication title', 'source title', 'container title', 'container-title', 'journal title', 'jo', 'jf', 't2', 'j2', '期刊', '刊名', '来源期刊'],
  url: ['url', 'link', 'article url', 'full text url', 'doi url', 'ur', 'l1', 'lk', '链接', '原文链接'],
  citation_count: ['citation_count', 'citation count', 'cited by', 'cited_by', 'cited by count', 'citations', 'is-referenced-by-count', 'citedby', '被引', '被引次数'],
  source: ['source', 'database', 'provider', 'origin', 'source database', '来源'],
  language: ['language', 'lang', 'la', '语言'],
  keywords: ['keywords', 'keyword', 'kw', 'author keywords', '关键词'],
  type: ['type', 'document type', 'item type', 'publication type', 'ty', '文献类型'],
}

export class ImportError extends Error {
  constructor(message) {
    super(message)
    this.name = 'ImportError'
  }
}

const str = (value) => (value === null || value === undefined ? '' : String(value))

export function cleanText(value) {
  return str(value).replace(/\u0000/g, '').replace(/\r\n?/g, '\n').trim()
}

export function cleanTitle(value) {
  return cleanText(value).replace(/\s+/g, ' ').trim()
}

export function cleanAuthors(value) {
  if (Array.isArray(value)) return value.map((x) => cleanText(x).replace(/\s+/g, ' ')).filter(Boolean).join('; ')
  return cleanText(value).replace(/\s+/g, ' ').replace(/\s*;\s*/g, '; ').trim()
}

export function normalizeDoi(value) {
  let doi = cleanText(value)
  doi = doi.replace(/^(?:https?:\/\/(?:dx\.)?doi\.org\/|doi:\s*)/i, '')
  doi = doi.replace(/[.,;]+$/g, '').trim().toLowerCase()
  if (!/^10\.\d{4,9}\/\S+$/.test(doi)) return ''
  return doi
}

export function extractArxiv(row) {
  let arxiv = cleanText(row?.arxiv_id ?? row?.arxivId ?? '')
  const doi = normalizeDoi(row?.doi)
  const url = cleanText(row?.url)
  if (!arxiv && doi.startsWith('10.48550/arxiv.')) arxiv = doi.slice('10.48550/arxiv.'.length)
  if (!arxiv) {
    const match = url.match(/arxiv\.org\/(?:abs|pdf)\/([^?#\s]+)/i)
    if (match) arxiv = match[1]
  }
  return arxiv.replace(/\.pdf$/i, '').replace(/v\d+$/i, '').toLowerCase().trim()
}

export function normTitle(value) {
  let text = str(value).normalize('NFKC')
  text = text.normalize('NFKD').replace(/\p{M}+/gu, '')
  return text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '')
}

export function parseYear(value) {
  const match = str(value).match(/(?:19|20)\d{2}/)
  return match ? Number(match[0]) : null
}

export function authorCompatible(a, b) {
  const ta = authorTokens(a)
  const tb = authorTokens(b)
  if (!ta.length || !tb.length) return true
  const ca = ta.join('')
  const cb = tb.join('')
  if (ca === cb || ca.includes(cb) || cb.includes(ca)) return true
  if (ta.length >= 2 && tb.length >= 2) {
    const shared = ta.filter((t) => t.length >= 2 && tb.includes(t))
    if (shared.length) {
      const restA = ta.filter((t) => !shared.includes(t))
      const restB = tb.filter((t) => !shared.includes(t))
      if (restA.length && restB.length) return restA[0][0] === restB[0][0]
      return true
    }
    return false
  }
  return ca.slice(0, 2) === cb.slice(0, 2)
}

function authorTokens(value) {
  let text = cleanText(value).normalize('NFKC').toLowerCase()
  text = text.split(/\s[-–—]\s/)[0].trim()
  const first = text.split(/[;；]/)[0].trim()
  if (!first) return []
  const parts = first.split(/[,，]/).map((s) => s.trim()).filter(Boolean)
  let pieces
  if (parts.length === 2 && !/\s/.test(parts[0]) && !/\s/.test(parts[1])) {
    // “Guo, Dong” 与 “D Guo” 均解析为可比较的姓氏+名字片段
    pieces = [parts[0], parts[1]]
  } else {
    pieces = (parts[0] || first).split(/\s+/).filter(Boolean)
  }
  return pieces.map((p) => p.replace(/[^\p{L}\p{N}]+/gu, '')).filter(Boolean)
}

export function titleBigrams(normalized) {
  const counts = new Map()
  if (!normalized) return counts
  if (normalized.length === 1) {
    counts.set(normalized, 1)
    return counts
  }
  for (let i = 0; i < normalized.length - 1; i++) {
    const g = normalized.slice(i, i + 2)
    counts.set(g, (counts.get(g) || 0) + 1)
  }
  return counts
}

// Dice 二元组相似度：对中英文题名均稳定，0–1，越大越相似。
export function titleSimilarity(aNorm, bNorm) {
  if (!aNorm || !bNorm) return 0
  if (aNorm === bNorm) return 1
  const a = titleBigrams(aNorm)
  const b = titleBigrams(bNorm)
  let total = 0
  let common = 0
  for (const v of a.values()) total += v
  for (const v of b.values()) total += v
  if (!total) return 0
  for (const [g, c] of a) {
    const d = b.get(g) || 0
    common += Math.min(c, d)
  }
  return (2 * common) / total
}

export function detectLanguage(text, provided = '') {
  const p = cleanText(provided).toLowerCase()
  if (p) {
    if (/^(zh|zh-cn|zh-tw|chi|chinese|中文|汉语)/.test(p)) return 'zh'
    if (/^(en|en-us|en-gb|eng|english|英文|英语)/.test(p)) return 'en'
    return p.slice(0, 12)
  }
  const s = cleanText(text)
  const cjk = (s.match(/[\u3400-\u9fff]/g) || []).length
  const latin = (s.match(/[A-Za-z]/g) || []).length
  if (cjk + latin === 0) return ''
  return cjk / (cjk + latin) >= 0.25 ? 'zh' : 'en'
}

export function safeHttpUrl(value) {
  const raw = cleanText(value)
  if (!raw) return ''
  try {
    const url = new URL(raw)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return ''
    return url.href
  } catch {
    return ''
  }
}

export function normalizeRecord(input, index = 0) {
  const title = cleanTitle(input.title)
  const authors = cleanAuthors(input.authors)
  const yearNum = parseYear(input.year)
  const year = yearNum ? String(yearNum) : cleanText(input.year).slice(0, 20)
  const doi = normalizeDoi(input.doi)
  const url = safeHttpUrl(input.url)
  const journal = cleanText(input.journal).replace(/\s+/g, ' ')
  const abstract = cleanText(input.abstract)
  const language = detectLanguage(`${title}\n${abstract}`, input.language)
  const citation = cleanText(input.citation_count ?? input.citationCount ?? input.cited_by ?? input.citedBy)
  const citationCount = /^\d+$/.test(citation) ? Number(citation) : ''
  const source = cleanText(input.source).slice(0, 200)
  const keywords = Array.isArray(input.keywords) ? input.keywords.join('; ') : cleanText(input.keywords)
  const type = cleanText(input.type).slice(0, 80)
  return {
    rowKey: `r${index + 1}`,
    sourceRow: index + 1,
    title,
    authors,
    year,
    yearNum,
    doi,
    url,
    journal,
    abstract,
    language,
    citationCount,
    source,
    keywords,
    type: type || undefined,
    arxivId: extractArxiv({ ...input, doi, url }),
  }
}

export function formatAuthorForExport(author) {
  const a = cleanText(author)
  if (!a) return ''
  if (a.includes(',')) return a
  const parts = a.split(/\s+/).filter(Boolean)
  if (parts.length < 2) return a
  if (/[\u3400-\u9fff]/.test(a)) return a
  const family = parts[parts.length - 1]
  const given = parts.slice(0, -1).join(' ')
  return `${family}, ${given}`
}

function escapeLatex(value) {
  return cleanText(value)
    .replace(/\\/g, '\\textbackslash{}')
    .replace(/([&%$#_{}])/g, '\\$1')
    .replace(/~/g, '\\textasciitilde{}')
    .replace(/\^/g, '\\textasciicircum{}')
}

function unescapeLatex(value) {
  return cleanText(value)
    .replace(/\\textbackslash\{\}/g, '\\')
    .replace(/\\textasciitilde\{\}/g, '~')
    .replace(/\\textasciicircum\{\}/g, '^')
    .replace(/\\([&%$#_{}])/g, '$1')
    .replace(/[{}]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

function rawAuthorsForExport(authors) {
  return cleanAuthors(authors)
    .split(/;\s*/)
    .map((a) => formatAuthorForExport(a))
    .filter(Boolean)
    .join(' and ')
}

// ---------------------------------------------------------------------------
// CSV
// ---------------------------------------------------------------------------

function detectDelimiter(text) {
  const sample = text.slice(0, 20000)
  const candidates = [',', ';', '\t']
  let best = ','
  let bestScore = -1
  for (const delim of candidates) {
    let count = 0
    let inQuotes = false
    let lines = 0
    for (let i = 0; i < sample.length; i++) {
      const ch = sample[i]
      if (ch === '"') {
        if (inQuotes && sample[i + 1] === '"') i++
        else inQuotes = !inQuotes
      } else if (!inQuotes) {
        if (ch === delim) count++
        if (ch === '\n') {
          lines++
          if (lines >= 6) break
        }
      }
    }
    if (count > bestScore) {
      bestScore = count
      best = delim
    }
  }
  return best
}

export function parseCsvText(text, delimiter) {
  let input = str(text).replace(/^\uFEFF/, '')
  if (!input.trim()) throw new ImportError('CSV 文件为空，未找到表头和数据行。')
  const delim = delimiter || detectDelimiter(input)
  const rows = []
  let row = []
  let field = ''
  let inQuotes = false
  let quotedField = false
  let i = 0
  while (i < input.length) {
    const ch = input[i]
    if (inQuotes) {
      if (ch === '"') {
        if (input[i + 1] === '"') {
          field += '"'
          i += 2
        } else {
          inQuotes = false
          i++
        }
      } else {
        field += ch
        i++
      }
    } else if (ch === '"' && field === '') {
      inQuotes = true
      quotedField = true
      i++
    } else if (ch === delim) {
      row.push(field)
      field = ''
      quotedField = false
      i++
    } else if (ch === '\r' || ch === '\n') {
      if (ch === '\r' && input[i + 1] === '\n') i += 2
      else i++
      row.push(field)
      field = ''
      quotedField = false
      // 忽略完全空白的行
      if (row.some((cell) => cell.trim() !== '')) rows.push(row)
      row = []
    } else {
      field += ch
      i++
    }
  }
  if (inQuotes) throw new ImportError('CSV 解析失败：存在未闭合的双引号。')
  if (field !== '' || row.length > 0) {
    row.push(field)
    if (row.some((cell) => cell.trim() !== '')) rows.push(row)
  }
  if (rows.length === 0) throw new ImportError('CSV 文件没有有效数据。')
  const rawHeaders = rows[0].map((h, idx) => cleanText(h) || `column_${idx + 1}`)
  const seen = new Map()
  const headers = rawHeaders.map((h) => {
    const n = (seen.get(h) || 0) + 1
    seen.set(h, n)
    return n === 1 ? h : `${h}_${n}`
  })
  const dataRows = rows.slice(1)
  if (!dataRows.length) throw new ImportError('CSV 只有表头，没有数据行。')
  if (dataRows.length > MAX_IMPORT_RECORDS) throw new ImportError(`单次导入最多 ${MAX_IMPORT_RECORDS} 条记录，当前 ${dataRows.length} 条。`)
  return { headers, rows: dataRows }
}

const headerKey = (h) => cleanText(h).normalize('NFKC').toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, '')

export function suggestFieldMapping(headers) {
  const mapping = {}
  const normalizedHeaders = headers.map((h) => ({ raw: h, key: headerKey(h) }))
  const used = new Set()
  for (const field of CANONICAL_FIELDS) {
    const aliases = HEADER_ALIASES[field.key].map(headerKey)
    let hit = normalizedHeaders.find((h) => aliases.includes(h.key) && !used.has(h.raw))
    if (!hit) hit = normalizedHeaders.find((h) => !used.has(h.raw) && aliases.some((a) => a.length >= 4 && (h.key.includes(a) || a.includes(h.key))))
    if (hit) {
      mapping[field.key] = hit.raw
      used.add(hit.raw)
    } else {
      mapping[field.key] = ''
    }
  }
  return mapping
}

export function applyFieldMapping(headers, rows, mapping) {
  const index = new Map(headers.map((h, i) => [h, i]))
  const out = []
  rows.forEach((cells, rowIndex) => {
    const obj = { sourceRow: rowIndex + 1, sourceFormat: 'csv' }
    for (const field of CANONICAL_FIELDS) {
      const header = mapping?.[field.key]
      if (header && index.has(header)) obj[field.key] = str(cells[index.get(header)])
    }
    out.push(obj)
  })
  return out
}

// ---------------------------------------------------------------------------
// BibTeX
// ---------------------------------------------------------------------------

function splitTopLevel(text, separatorChar) {
  const parts = []
  let depth = 0
  let inQuotes = false
  let start = 0
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (ch === '\\') {
      i++
      continue
    }
    if (ch === '"' && depth === 0) inQuotes = !inQuotes
    else if (ch === '{' && !inQuotes) depth++
    else if (ch === '}' && !inQuotes) depth = Math.max(0, depth - 1)
    else if (ch === separatorChar && depth === 0 && !inQuotes) {
      parts.push(text.slice(start, i))
      start = i + 1
    }
  }
  parts.push(text.slice(start))
  return parts
}

function splitBibAuthors(raw) {
  const parts = []
  let depth = 0
  let start = 0
  const s = raw || ''
  for (let i = 0; i < s.length; i++) {
    const ch = s[i]
    if (ch === '{') depth++
    else if (ch === '}') depth = Math.max(0, depth - 1)
    if (depth === 0) {
      const rest = s.slice(i)
      const m = rest.match(/^\s+and\s+/i)
      if (m) {
        parts.push(s.slice(start, i))
        i += m[0].length - 1
        start = i + 1
      }
    }
  }
  parts.push(s.slice(start))
  return parts.map((p) => unescapeLatex(p).trim()).filter(Boolean)
}

function bibAuthorsForDisplay(raw) {
  const names = splitBibAuthors(raw)
  return names.map((name) => {
    if (name.includes(',')) return name
    if (/[\u3400-\u9fff]/.test(name)) return name
    const parts = name.split(/\s+/).filter(Boolean)
    if (parts.length < 2) return name
    const family = parts[parts.length - 1]
    return `${family}, ${parts.slice(0, -1).join(' ')}`
  }).join('; ')
}

function findBalanced(s, openIndex, openCh, closeCh) {
  let depth = 0
  let inQuotes = false
  for (let i = openIndex; i < s.length; i++) {
    const ch = s[i]
    if (ch === '\\') {
      i++
      continue
    }
    if (ch === '"' && openCh === '{') inQuotes = !inQuotes
    if (inQuotes) continue
    if (ch === openCh) depth++
    else if (ch === closeCh) {
      depth--
      if (depth === 0) return i
    }
  }
  return -1
}

function parseBibFields(fieldsText) {
  const fields = {}
  let i = 0
  const s = fieldsText
  const n = s.length
  while (i < n) {
    while (i < n && /[\s,]/.test(s[i])) i++
    if (i >= n) break
    const nameMatch = s.slice(i).match(/^([A-Za-z][A-Za-z0-9_:-]*)/)
    if (!nameMatch) break
    const name = nameMatch[1].toLowerCase()
    i += nameMatch[0].length
    while (i < n && /\s/.test(s[i])) i++
    if (s[i] !== '=') {
      while (i < n && s[i] !== ',' && s[i] !== '\n') i++
      continue
    }
    i++
    while (i < n && /\s/.test(s[i])) i++
    let value = ''
    let done = false
    while (i < n && !done) {
      while (i < n && /\s/.test(s[i])) i++
      if (s[i] === '{') {
        const end = findBalanced(s, i, '{', '}')
        if (end < 0) throw new ImportError(`BibTeX 解析失败：字段 ${name} 的花括号未闭合。`)
        value += s.slice(i + 1, end)
        i = end + 1
      } else if (s[i] === '"') {
        let j = i + 1
        let buf = ''
        let braceDepth = 0
        while (j < n) {
          const ch = s[j]
          if (ch === '\\' && j + 1 < n) {
            buf += ch + s[j + 1]
            j += 2
            continue
          }
          if (ch === '{') braceDepth++
          else if (ch === '}') braceDepth = Math.max(0, braceDepth - 1)
          if (ch === '"' && braceDepth === 0) break
          buf += ch
          j++
        }
        if (j >= n) throw new ImportError(`BibTeX 解析失败：字段 ${name} 的引号未闭合。`)
        value += buf
        i = j + 1
      } else {
        const start = i
        while (i < n && s[i] !== ',' && s[i] !== '\n' && s[i] !== '#') i++
        value += s.slice(start, i).trim()
      }
      while (i < n && /\s/.test(s[i])) i++
      if (s[i] === '#') {
        i++
        continue
      }
      done = true
    }
    fields[name] = value.trim()
    while (i < n && s[i] !== ',') i++
    if (s[i] === ',') i++
  }
  return fields
}

export function parseBibTeX(text) {
  const input = str(text).replace(/^\uFEFF/, '')
  if (!input.trim()) throw new ImportError('BibTeX 文件为空。')
  const records = []
  let cursor = 0
  while (cursor < input.length) {
    const at = input.indexOf('@', cursor)
    if (at < 0) break
    cursor = at + 1
    const typeMatch = input.slice(cursor).match(/^\s*([A-Za-z]+)/)
    if (!typeMatch) continue
    const type = typeMatch[1].toLowerCase()
    cursor += typeMatch[0].length
    while (cursor < input.length && /\s/.test(input[cursor])) cursor++
    const openCh = input[cursor]
    if (openCh !== '{' && openCh !== '(') {
      continue
    }
    const closeCh = openCh === '{' ? '}' : ')'
    let depth = 0
    let inQuotes = false
    let end = -1
    for (let i = cursor; i < input.length; i++) {
      const ch = input[i]
      if (ch === '\\') {
        i++
        continue
      }
      if (ch === '"' && openCh === '{') inQuotes = !inQuotes
      if (inQuotes) continue
      if (ch === openCh) depth++
      else if (ch === closeCh) {
        depth--
        if (depth === 0) {
          end = i
          break
        }
      }
    }
    if (end < 0) throw new ImportError(`BibTeX 解析失败：@${type} 条目的括号未闭合。`)
    const body = input.slice(cursor + 1, end)
    cursor = end + 1
    if (['comment', 'preamble', 'string'].includes(type)) continue
    const commaIndex = (() => {
      let d = 0
      let q = false
      for (let i = 0; i < body.length; i++) {
        const ch = body[i]
        if (ch === '\\') {
          i++
          continue
        }
        if (ch === '"') q = !q
        else if (!q && ch === '{') d++
        else if (!q && ch === '}') d = Math.max(0, d - 1)
        else if (!q && d === 0 && ch === ',') return i
      }
      return -1
    })()
    if (commaIndex < 0) continue
    const citeKey = cleanText(body.slice(0, commaIndex)).replace(/[^A-Za-z0-9_:.-]/g, '')
    const fields = parseBibFields(body.slice(commaIndex + 1))
    const title = unescapeLatex(fields.title || fields.booktitle || '')
    const authors = bibAuthorsForDisplay(fields.author || fields.editor || '')
    const year = parseYear(fields.year || fields.date || '')
    const journal = unescapeLatex(fields.journal || fields.journaltitle || fields.booktitle || fields.publisher || '')
    const doi = normalizeDoi(fields.doi || '')
    const abstract = unescapeLatex(fields.abstract || '')
    const url = safeHttpUrl(unescapeLatex(fields.url || '')) || (doi ? `https://doi.org/${doi}` : '')
    const keywords = unescapeLatex(fields.keywords || '')
    records.push({
      sourceFormat: 'bibtex',
      citeKey,
      entryType: type,
      title,
      authors,
      year: year ? String(year) : '',
      doi,
      url,
      journal,
      abstract,
      source: 'BibTeX',
      keywords,
      type,
    })
  }
  if (!records.length) throw new ImportError('未在文件中识别到有效的 BibTeX 文献条目（@article/@inproceedings/@book/@misc 等）。')
  if (records.length > MAX_IMPORT_RECORDS) throw new ImportError(`单次导入最多 ${MAX_IMPORT_RECORDS} 条记录，当前 ${records.length} 条。`)
  return records
}

// ---------------------------------------------------------------------------
// RIS
// ---------------------------------------------------------------------------

export function parseRis(text) {
  const input = str(text).replace(/^\uFEFF/, '')
  if (!input.trim()) throw new ImportError('RIS 文件为空。')
  const lines = input.split(/\r?\n/)
  const records = []
  let current = null
  let lastTag = ''
  const pushCurrent = () => {
    if (!current) return
    const get = (tag) => (current[tag] || []).map(cleanText).filter(Boolean)
    const allTags = Object.keys(current)
    if (!allTags.length) {
      current = null
      return
    }
    const title = get('TI')[0] || get('T1')[0] || ''
    const authors = [...get('AU'), ...get('A1')].join('; ')
    const year = parseYear((get('PY')[0] || get('Y1')[0] || get('DA')[0] || ''))
    const doi = normalizeDoi(get('DO')[0] || '')
    const abstract = [...get('AB'), ...get('N2')].join(' ')
    const journal = get('JO')[0] || get('JF')[0] || get('T2')[0] || get('J2')[0] || get('JA')[0] || ''
    const url = safeHttpUrl(get('UR')[0] || get('L1')[0] || get('LK')[0] || '') || (doi ? `https://doi.org/${doi}` : '')
    const keywords = get('KW').join('; ')
    const type = get('TY')[0] || ''
    if (title || doi || authors) {
      records.push({
        sourceFormat: 'ris',
        entryType: type,
        title,
        authors,
        year: year ? String(year) : '',
        doi,
        url,
        journal,
        abstract,
        source: 'RIS',
        keywords,
        type,
        language: get('LA')[0] || '',
      })
    }
    current = null
    lastTag = ''
  }
  for (const rawLine of lines) {
    const line = rawLine.replace(/\r$/, '')
    const match = line.match(/^([A-Z][A-Z0-9])  -\s?(.*)$/)
    if (match) {
      const tag = match[1]
      const value = match[2]
      lastTag = tag
      if (tag === 'TY' && current && Object.keys(current).length) pushCurrent()
      if (!current) current = {}
      if (tag === 'ER') {
        pushCurrent()
        continue
      }
      if (!current[tag]) current[tag] = []
      if (value !== '') current[tag].push(value)
    } else if (current && lastTag && line.trim() !== '') {
      const arr = current[lastTag]
      if (arr && arr.length) arr[arr.length - 1] += ` ${line.trim()}`
    }
  }
  pushCurrent()
  if (!records.length) throw new ImportError('未在文件中识别到有效的 RIS 文献条目（应以 TY  - 开头、ER  - 结束）。')
  if (records.length > MAX_IMPORT_RECORDS) throw new ImportError(`单次导入最多 ${MAX_IMPORT_RECORDS} 条记录，当前 ${records.length} 条。`)
  return records
}

export function detectImportFormat(text, filename = '') {
  const name = cleanText(filename).toLowerCase()
  const head = str(text).replace(/^\uFEFF/, '').trimStart().slice(0, 4000)
  if (name.endsWith('.bib') || name.endsWith('.bibtex') || /^@\s*[A-Za-z]+\s*[{(]/.test(head)) return 'bibtex'
  if (name.endsWith('.ris') || /(^|\n)TY  -\s?/m.test(head)) return 'ris'
  if (name.endsWith('.csv') || name.endsWith('.tsv')) return 'csv'
  if (head.includes(',') || head.includes('\t') || head.includes(';')) return 'csv'
  return 'csv'
}

// ---------------------------------------------------------------------------
// 匹配与去重
// ---------------------------------------------------------------------------

export const BASIS_LABELS = {
  doi: 'DOI 完全一致',
  arxiv_id: 'arXiv ID 一致',
  exact_title: '规范化题名一致（年份/作者兼容）',
  exact_title_year: '规范化题名一致（年份/作者兼容）',
  exact_title_doi_conflict: '题名一致但 DOI 不同（冲突，不合并）',
  doi_conflict: '题名一致但 DOI 不同（冲突，不合并）',
  exact_title_author_conflict: '题名一致但第一作者冲突（不合并）',
  near_title_high_similarity: '题名高度相似（≥0.92，待人工确认）',
  near_title_doi_conflict: '题名高度相似但 DOI 不同（冲突，不合并）',
  exact_title_year_diff: '题名一致但年份相差超过 1 年（可能为版本关系）',
  version_relation: '题名一致但年份相差超过 1 年（可能为版本关系）',
  doi_conflict_same_title: '文件内题名一致但 DOI 不同（冲突，不合并）',
  title_match_author_conflict: '文件内题名一致但第一作者冲突（不合并）',
  near_title_suspected_duplicate: '文件内题名高度相似（≥0.92，待人工确认）',
}

export function basisLabel(code) {
  return BASIS_LABELS[code] || code || '—'
}

function matchOne(rec, entry) {
  const pTitle = normTitle(rec.title)
  const eTitle = normTitle(entry.title)
  const pDoi = normalizeDoi(rec.doi)
  const eDoi = normalizeDoi(entry.doi)
  const pArxiv = rec.arxivId || extractArxiv(rec)
  const eArxiv = entry.arxivId || extractArxiv(entry)
  const pYear = rec.yearNum ?? parseYear(rec.year)
  const eYear = entry.yearNum ?? parseYear(entry.year)
  const arxivDoi = (d) => d.startsWith('10.48550/arxiv.')
  let basis = ''
  let matchType = 'existing'
  let note = ''
  let similarity = 0
  let yearDiff = null
  const strongDoiConflict = Boolean(pDoi && eDoi && pDoi !== eDoi && !arxivDoi(pDoi) && !arxivDoi(eDoi))

  if (pDoi && eDoi && pDoi === eDoi && !arxivDoi(pDoi)) {
    basis = 'doi'
  } else if (pArxiv && eArxiv && pArxiv === eArxiv) {
    basis = 'arxiv_id'
  } else if (pTitle && eTitle && pTitle === eTitle && (pTitle.length >= 8 || !/^[\x00-\x7f]+$/.test(pTitle))) {
    yearDiff = pYear && eYear ? Math.abs(pYear - eYear) : null
    if (yearDiff !== null && yearDiff > 1) {
      basis = 'exact_title_year_diff'
      matchType = 'suspected'
      note = `题名完全一致，年份相差 ${yearDiff} 年，可能是预印本/正式版本或转载，未直接合并。`
    } else if (strongDoiConflict) {
      basis = 'exact_title_doi_conflict'
      matchType = 'suspected'
      note = `题名完全一致但 DOI 不同（${pDoi} vs ${eDoi}），不得直接合并，需人工确认。`
    } else if (!authorCompatible(rec.authors, entry.authors)) {
      basis = 'exact_title_author_conflict'
      matchType = 'suspected'
      note = '题名完全一致但第一作者不兼容，需人工确认是否同名或同名不同文。'
    } else {
      basis = 'exact_title'
    }
  } else if (pTitle && eTitle && Math.min(pTitle.length, eTitle.length) >= 8) {
    similarity = titleSimilarity(pTitle, eTitle)
    if (similarity >= TITLE_SIMILARITY_THRESHOLD) {
      yearDiff = pYear && eYear ? Math.abs(pYear - eYear) : null
      const yearOk = yearDiff === null || yearDiff <= 1
      const authorOk = authorCompatible(rec.authors, entry.authors)
      if (yearOk && authorOk) {
        if (strongDoiConflict) {
          basis = 'near_title_doi_conflict'
          matchType = 'suspected'
          note = `题名相似度 ${similarity.toFixed(3)} 但 DOI 不同（${pDoi} vs ${eDoi}），不得直接合并，需人工确认。`
        } else {
          basis = 'near_title_high_similarity'
          matchType = 'suspected'
          note = `题名相似度 ${similarity.toFixed(3)}` + (yearDiff !== null ? `，年份差 ${yearDiff}` : '') + '，未自动合并，需人工确认。'
        }
      }
    }
  }
  if (!basis) return null
  return {
    basis,
    matchType,
    note,
    similarity: similarity ? Number(similarity.toFixed(3)) : null,
    yearDiff,
  }
}

function makePoolEntry(entry, poolId, poolLabel) {
  return {
    poolId,
    poolLabel,
    poolEntryId: entry.id,
    title: entry.title || '',
    authors: entry.authors || '',
    year: entry.year || '',
    yearNum: typeof entry.yearNum === 'number' ? entry.yearNum : parseYear(entry.year),
    doi: normalizeDoi(entry.doi),
    arxivId: entry.arxivId || extractArxiv(entry),
    inRag: Boolean(entry.inRag),
    ragId: entry.ragId || '',
  }
}

export function buildPools(library, priorNew = []) {
  const existing = (library.existing || []).map((e) => makePoolEntry(e, 'existing', '已有候选文献'))
  const rag = (library.rag || []).map((e) => makePoolEntry(e, 'rag', 'RAG 知识库'))
  const plugin = (priorNew || []).map((e) => makePoolEntry(e, 'plugin', '本插件此前导入'))
  return { existing, rag, plugin }
}

export function matchAgainstPools(rec, pools) {
  const matches = []
  for (const pool of [pools.existing || [], pools.rag || [], pools.plugin || []]) {
    for (const entry of pool) {
      const m = matchOne(rec, entry)
      if (m) matches.push({ ...m, ...entry })
    }
  }
  const existingMatches = matches.filter((m) => m.matchType === 'existing')
  const suspectedMatches = matches.filter((m) => m.matchType !== 'existing')
  const poolRank = { existing: 0, rag: 1, plugin: 2 }
  const basisRank = (m) => (m.basis === 'doi' ? 0 : m.basis === 'arxiv_id' ? 1 : m.basis === 'exact_title' ? 2 : m.basis === 'near_title_high_similarity' ? 4 : 3)
  const sortMatches = (arr) => arr.slice().sort((a, b) => (poolRank[a.poolId] - poolRank[b.poolId]) || (basisRank(a) - basisRank(b)) || ((b.similarity || 0) - (a.similarity || 0)))
  const existing = sortMatches(existingMatches)
  const suspected = sortMatches(suspectedMatches)
  const ragMatches = matches.filter((m) => m.poolId === 'rag')
  const ragExisting = ragMatches.find((m) => m.matchType === 'existing')
  const existingHit = existing[0] || null
  const suspectedHit = suspected[0] || null
  const primary = existingHit || suspectedHit || null
  let status = existingHit ? 'existing' : suspectedHit ? 'suspected' : 'new'
  const inRag = Boolean(ragExisting || existingHit?.inRag)
  const ragId = ragExisting?.poolEntryId || existingHit?.ragId || ''
  return {
    status,
    primary,
    existing: existingHit,
    suspected: suspectedHit,
    matches,
    inRag,
    ragId,
  }
}

function unionFind(n) {
  const parent = Array.from({ length: n }, (_, i) => i)
  const find = (x) => {
    while (parent[x] !== x) {
      parent[x] = parent[parent[x]]
      x = parent[x]
    }
    return x
  }
  return { parent, find }
}

function clusterWithinFile(records) {
  const n = records.length
  const { parent, find } = unionFind(n)
  const meta = records.map((r) => ({
    title: normTitle(r.title),
    doi: normalizeDoi(r.doi) && !normalizeDoi(r.doi).startsWith('10.48550/arxiv.') ? new Set([normalizeDoi(r.doi)]) : new Set(),
    arxiv: r.arxivId ? new Set([r.arxivId]) : new Set(),
  }))
  const candidates = []
  const suspects = []
  const versionRelations = []
  const blocked = []
  for (let left = 0; left < n; left++) {
    for (let right = left + 1; right < n; right++) {
      const a = records[left]
      const b = records[right]
      const aTitle = meta[left].title
      const bTitle = meta[right].title
      const doiA = normalizeDoi(a.doi)
      const doiB = normalizeDoi(b.doi)
      const arxivA = a.arxivId || ''
      const arxivB = b.arxivId || ''
      const yearA = a.yearNum ?? parseYear(a.year)
      const yearB = b.yearNum ?? parseYear(b.year)
      const titleEqual = Boolean(aTitle && aTitle === bTitle && (aTitle.length >= 8 || !/^[\x00-\x7f]+$/.test(aTitle)))
      const strongDoiConflict = Boolean(doiA && doiB && doiA !== doiB && !doiA.startsWith('10.48550/arxiv.') && !doiB.startsWith('10.48550/arxiv.'))
      if (doiA && doiA === doiB && !doiA.startsWith('10.48550/arxiv.')) {
        candidates.push({ priority: 0, left, right, method: 'doi' })
      } else if (arxivA && arxivA === arxivB) {
        candidates.push({ priority: 1, left, right, method: 'arxiv_id' })
      } else if (titleEqual) {
        if (strongDoiConflict) {
          suspects.push({ left, right, type: 'doi_conflict_same_title', note: `题名一致但 DOI 不同（${doiA} vs ${doiB}），不自动合并，需人工判断。` })
        } else if (yearA !== null && yearB !== null && Math.abs(yearA - yearB) > 1) {
          versionRelations.push({ left, right, type: 'version_relation', note: `题名一致，年份 ${yearA} vs ${yearB} 相差超过 1 年，保留为可能的不同版本，未自动合并。` })
        } else if (!authorCompatible(a.authors, b.authors)) {
          suspects.push({ left, right, type: 'title_match_author_conflict', note: '题名一致但第一作者不兼容，未自动合并，需人工确认。' })
        } else {
          candidates.push({ priority: 2, left, right, method: 'exact_title_year' })
        }
      } else if (aTitle && bTitle && Math.min(aTitle.length, bTitle.length) >= 12) {
        const similarity = titleSimilarity(aTitle, bTitle)
        if (similarity >= TITLE_SIMILARITY_THRESHOLD) {
          const yearOk = !(yearA !== null && yearB !== null && Math.abs(yearA - yearB) > 1)
          const authorOk = authorCompatible(a.authors, b.authors)
          if (yearOk && authorOk) {
            if (strongDoiConflict) {
              suspects.push({ left, right, type: 'near_title_doi_conflict', note: `题名相似度 ${similarity.toFixed(3)} 但 DOI 不同（${doiA} vs ${doiB}），不自动合并，需人工确认。` })
            } else {
              suspects.push({ left, right, type: 'near_title_suspected_duplicate', note: `题名相似度 ${similarity.toFixed(3)}、年份与作者兼容，未自动合并，需人工确认。` })
            }
          }
        }
      }
    }
  }
  candidates.sort((a, b) => (a.priority - b.priority) || (a.left - b.left) || (a.right - b.right))
  for (const c of candidates) {
    const ra = find(c.left)
    const rb = find(c.right)
    if (ra === rb) continue
    const da = meta[ra].doi
    const db = meta[rb].doi
    if (da.size && db.size && [...da].every((d) => !db.has(d))) {
      blocked.push({ left: c.left, right: c.right, type: 'doi_conflict_blocked_merge', note: '合并被不同 DOI 阻断，保留为独立记录。' })
      continue
    }
    const keep = Math.min(ra, rb)
    const drop = Math.max(ra, rb)
    parent[drop] = keep
    for (const d of meta[drop].doi) meta[keep].doi.add(d)
    for (const a of meta[drop].arxiv) meta[keep].arxiv.add(a)
    // 记录直接合并依据，用于说明后续重复行如何归并到规范行
    c.keep = keep
    c.drop = drop
  }
  const duplicateInfo = new Map()
  for (let i = 0; i < n; i++) {
    const root = find(i)
    if (root !== i) duplicateInfo.set(i, root)
  }
  const suspectFlags = new Map()
  for (const s of suspects) {
    for (const idx of [s.left, s.right]) {
      if (!suspectFlags.has(idx)) suspectFlags.set(idx, [])
      suspectFlags.get(idx).push(s)
    }
  }
  const versionFlags = new Map()
  for (const v of versionRelations) {
    for (const idx of [v.left, v.right]) {
      if (!versionFlags.has(idx)) versionFlags.set(idx, [])
      versionFlags.get(idx).push(v)
    }
  }
  return { duplicateInfo, suspects, suspectFlags, versionRelations, versionFlags, blocked }
}

function poolMatchToFields(rec, matchResult) {
  const primary = matchResult.primary
  if (!primary) return { matchedId: '', matchedTitle: '', matchedYear: '', matchPool: '', matchBasis: '', matchBasisLabel: '', matchNote: '', matchSimilarity: null }
  const poolPrefix = primary.poolId === 'plugin' ? 'plugin_library_' : primary.poolId === 'rag' ? 'rag_' : ''
  return {
    matchedId: primary.poolEntryId || '',
    matchedTitle: primary.title || '',
    matchedYear: primary.year || '',
    matchPool: primary.poolId,
    matchPoolLabel: primary.poolLabel,
    matchBasis: primary.basis,
    matchBasisLabel: primary.poolId === 'plugin' && primary.basis === 'doi' ? 'DOI 与本插件此前导入候选一致' : primary.poolId === 'plugin' && primary.basis === 'exact_title' ? '规范化题名与本插件此前导入候选一致' : basisLabel(primary.basis),
    matchNote: primary.note || '',
    matchSimilarity: primary.similarity,
    matchYearDiff: primary.yearDiff,
  }
}

export function emptyFlags(record) {
  const hasAbstract = Boolean(cleanText(record.abstract))
  return {
    selectedForAi: false,
    readRecommended: false,
    ragCandidate: false,
    ragReason: '',
    evidenceLevel: hasAbstract ? '根据摘要初步判断' : '只有题录，待核验',
  }
}

// 主入口：对一组原始记录做 文件内去重 + 与已有库/RAG/此前导入候选比对。
// 返回的 rows 包含原始行顺序（含文件内部重复行），counts 始终满足 N = X + Y + Z + M。
export function deduplicateBatch(rawRecords, library, priorNew = []) {
  const records = rawRecords.map((r, i) => normalizeRecord(r, i))
  const pools = buildPools(library, priorNew)
  const within = clusterWithinFile(records)
  const rows = []
  for (let i = 0; i < records.length; i++) {
    const rec = records[i]
    const dupRoot = within.duplicateInfo.get(i)
    let base = {
      rowKey: `r${i + 1}`,
      sourceRow: i + 1,
      title: rec.title,
      authors: rec.authors,
      year: rec.year,
      doi: rec.doi,
      url: rec.url,
      journal: rec.journal,
      abstract: rec.abstract,
      language: rec.language,
      citationCount: rec.citationCount,
      source: rec.source,
      keywords: rec.keywords,
      type: rec.type,
      arxivId: rec.arxivId || '',
    }
    if (dupRoot !== undefined) {
      // 找到与规范行之间的直接合并依据（优先 DOI/arXiv/题名）
      const rootRec = records[dupRoot]
      let method = 'exact_title_year'
      if (rec.doi && normalizeDoi(rec.doi) && normalizeDoi(rec.doi) === normalizeDoi(rootRec.doi) && !normalizeDoi(rec.doi).startsWith('10.48550/arxiv.')) method = 'doi'
      else if (rec.arxivId && rec.arxivId === rootRec.arxivId) method = 'arxiv_id'
      rows.push({
        ...base,
        status: 'internal_duplicate',
        statusLabel: '文件内部重复',
        duplicateOfRow: dupRoot + 1,
        duplicateOfTitle: rootRec.title,
        matchedId: '',
        matchedTitle: rootRec.title,
        matchedYear: rootRec.year,
        matchPool: 'internal',
        matchPoolLabel: '文件内部',
        matchBasis: `file_duplicate_${method}`,
        matchBasisLabel: method === 'doi' ? '文件内 DOI 完全一致' : method === 'arxiv_id' ? '文件内 arXiv ID 一致' : '文件内规范化题名+年份/作者一致',
        matchNote: `与文件第 ${dupRoot + 1} 条为同一文献；本行计为文件内部重复，不分配新编号。`,
        matchSimilarity: null,
        inRag: false,
        ragId: '',
        paperId: '',
        flags: emptyFlags(rec),
        relations: [],
      })
      continue
    }
    const result = matchAgainstPools(rec, pools)
    let status = result.status
    let statusLabel = status === 'new' ? '全新候选文献' : status === 'existing' ? '已有文献' : '疑似重复'
    let matchFields = poolMatchToFields(rec, result)
    const relations = []
    const flagsForRow = within.suspectFlags.get(i) || []
    const versionForRow = within.versionFlags.get(i) || []
    if (status === 'new' && flagsForRow.length) {
      status = 'suspected'
      statusLabel = '疑似重复'
      const first = flagsForRow[0]
      const other = records[first.left === i ? first.right : first.left]
      matchFields = {
        ...matchFields,
        matchedId: '',
        matchedTitle: other?.title || '',
        matchedYear: other?.year || '',
        matchPool: 'internal',
        matchPoolLabel: '文件内部',
        matchBasis: first.type,
        matchBasisLabel: basisLabel(first.type),
        matchNote: first.note,
        matchSimilarity: null,
      }
      relations.push(...flagsForRow.map((s) => ({ ...s, otherRow: (s.left === i ? s.right : s.left) + 1 })))
    } else if (status === 'existing' && flagsForRow.length) {
      relations.push(...flagsForRow.map((s) => ({ ...s, otherRow: (s.left === i ? s.right : s.left) + 1, informational: true })))
    }
    if (versionForRow.length) {
      relations.push(...versionForRow.map((v) => ({ ...v, otherRow: (v.left === i ? v.right : v.left) + 1, informational: true })))
    }
    rows.push({
      ...base,
      status,
      statusLabel,
      duplicateOfRow: null,
      duplicateOfTitle: '',
      ...matchFields,
      inRag: result.inRag,
      ragId: result.ragId || '',
      paperId: '',
      flags: emptyFlags(rec),
      relations,
      versionNote: versionForRow.length ? `文件内存在同题名、年份相差超过 1 年的可能版本记录（第 ${versionForRow.map((v) => (v.left === i ? v.right : v.left) + 1).join('、')} 条）。` : '',
    })
  }
  const uniqueCount = rows.filter((r) => r.status !== 'internal_duplicate').length
  const counts = {
    rawCount: rows.length,
    uniqueCount,
    internalDuplicateCount: rows.length - uniqueCount,
    existingCount: rows.filter((r) => r.status === 'existing').length,
    suspectedCount: rows.filter((r) => r.status === 'suspected').length,
    newCount: rows.filter((r) => r.status === 'new').length,
  }
  return {
    rows,
    counts,
    relations: {
      internalDuplicates: rows.filter((r) => r.status === 'internal_duplicate').map((r) => ({ row: r.sourceRow, duplicateOfRow: r.duplicateOfRow, basis: r.matchBasis, note: r.matchNote })),
      internalSuspects: within.suspects.map((s) => ({ ...s, leftRow: s.left + 1, rightRow: s.right + 1 })),
      versionRelations: within.versionRelations.map((v) => ({ ...v, leftRow: v.left + 1, rightRow: v.right + 1 })),
      blockedMerges: within.blocked.map((b) => ({ ...b, leftRow: b.left + 1, rightRow: b.right + 1 })),
    },
  }
}

export function statusLabel(status) {
  return { new: '全新候选文献', existing: '已有文献', suspected: '疑似重复', internal_duplicate: '文件内部重复' }[status] || status || '—'
}

// 用于导出/模型工具的规范匹配说明
export function describeMatch(row) {
  const parts = []
  if (row.matchedId) parts.push(`匹配编号 ${row.matchedId}`)
  if (row.matchedTitle) parts.push(`匹配题名：${row.matchedTitle}`)
  if (row.matchBasisLabel) parts.push(`依据：${row.matchBasisLabel}`)
  if (row.matchNote) parts.push(row.matchNote)
  if (row.inRag) parts.push(`已进入 RAG${row.ragId ? `（${row.ragId}）` : ''}`)
  return parts.join('；') || '未匹配到已有文献'
}
