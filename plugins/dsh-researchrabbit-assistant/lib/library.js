// 只读研究数据加载器：仅访问固定的本地白名单文件，绝不接受浏览器/模型传入任意路径。
// 1) 已有候选文献主表（只读）
// 2) RAG 专题知识库 registry.json（只读）
// 3) 可选种子 BibTeX 仅做存在性核对，默认种子元数据来自 registry

import { readFile, access } from 'node:fs/promises'
import { existsSync, readFileSync, accessSync } from 'node:fs'
import path from 'node:path'
import { parseCsvText, cleanText, detectLanguage, normalizeDoi, extractArxiv } from './dedup.js'
import { RESEARCH_CONTEXT } from './research-context.js'

import { fileURLToPath } from 'node:url'

export const DEFAULT_DATA_ROOT = fileURLToPath(new URL('../demo/', import.meta.url))

export const SOURCE_SPECS = {
  papersCsv: {
    key: 'papersCsv',
    label: 'My-Paper-Search 已去重候选文献主表',
    relativePath: ['lesson2', 'my-paper-search-evidence-20261229', 'deduplication', 'papers_unique.csv'],
  },
  ragRegistry: {
    key: 'ragRegistry',
    label: 'Research RAG 消费结构升级专题知识库注册表',
    relativePath: ['lesson3', 'rag-consumption', 'registry.json'],
  },
  seedBib: {
    key: 'seedBib',
    label: 'ResearchRabbit 种子论文 BibTeX（R12 / R13）',
    relativePath: ['lesson2', 'ResearchRabbit-R12-R13.bib'],
  },
}

export function resolveDataRoot(config) {
  const configured = typeof config?.dataRoot === 'string' && config.dataRoot.trim() ? config.dataRoot.trim() : ''
  return path.resolve(configured || process.env.RESEARCHRABBIT_DATA_ROOT?.trim() || DEFAULT_DATA_ROOT)
}

export function sourcePaths(dataRoot) {
  const root = path.resolve(dataRoot || DEFAULT_DATA_ROOT)
  // Local compact library, or the original course directory supplied explicitly.
  if (root === path.resolve(DEFAULT_DATA_ROOT) || existsSync(path.join(root, 'papers_unique.csv')) || existsSync(path.join(root, 'registry.json'))) {
    return {
      papersCsv: path.join(root, 'papers_unique.csv'),
      ragRegistry: path.join(root, 'registry.json'),
      seedBib: path.join(root, 'seeds.bib'),
    }
  }
  const out = {}
  for (const spec of Object.values(SOURCE_SPECS)) out[spec.key] = path.join(root, ...spec.relativePath)
  return out
}

function mapCsvRows(headers, rows) {
  return rows.map((cells) => {
    const obj = {}
    headers.forEach((h, i) => {
      obj[h] = cleanText(cells[i] ?? '')
    })
    return obj
  })
}

function evidenceLevelForPaper(paper) {
  if (cleanText(paper.abstract)) return '根据摘要初步判断'
  return '只有题录，待核验'
}

export async function loadLibrary(config = {}) {
  const root = resolveDataRoot(config)
  const paths = sourcePaths(root)
  let papersRaw
  let registryRaw
  try {
    papersRaw = await readFile(paths.papersCsv, 'utf8')
  } catch (error) {
    throw new Error(`无法读取已有候选文献主表（只读）：${paths.papersCsv}（${error?.code || error?.message || error}）`)
  }
  try {
    registryRaw = await readFile(paths.ragRegistry, 'utf8')
  } catch (error) {
    throw new Error(`无法读取 RAG 知识库注册表（只读）：${paths.ragRegistry}（${error?.code || error?.message || error}）`)
  }
  let seedBibPresent = false
  try {
    await access(paths.seedBib)
    seedBibPresent = true
  } catch {
    seedBibPresent = false
  }
  return buildLibraryFromText({ papersRaw, registryRaw, root, paths, seedBibPresent })
}

// 同步加载版本：用于 Cordis 插件 apply 中同步注册工具与路由，避免启动时序竞态。
export function loadLibrarySync(config = {}) {
  const root = resolveDataRoot(config)
  const paths = sourcePaths(root)
  let papersRaw
  let registryRaw
  try {
    papersRaw = readFileSync(paths.papersCsv, 'utf8')
  } catch (error) {
    throw new Error(`无法读取已有候选文献主表（只读）：${paths.papersCsv}（${error?.code || error?.message || error}）`)
  }
  try {
    registryRaw = readFileSync(paths.ragRegistry, 'utf8')
  } catch (error) {
    throw new Error(`无法读取 RAG 知识库注册表（只读）：${paths.ragRegistry}（${error?.code || error?.message || error}）`)
  }
  let seedBibPresent = false
  try {
    accessSync(paths.seedBib)
    seedBibPresent = true
  } catch {
    seedBibPresent = false
  }
  return buildLibraryFromText({ papersRaw, registryRaw, root, paths, seedBibPresent })
}

function buildLibraryFromText({ papersRaw, registryRaw, root, paths, seedBibPresent }) {
  const { headers, rows } = parseCsvText(papersRaw)
  const objects = mapCsvRows(headers, rows)
  const existing = []
  const existingSeen = new Set()
  for (const row of objects) {
    const id = cleanText(row.paper_id || row.record_id)
    if (!id) continue
    if (existingSeen.has(id)) throw new Error('候选文献编号重复：' + id)
    existingSeen.add(id)
    const doi = normalizeDoi(row.doi)
    const matchedPoolIds = cleanText(row.matched_pool_ids)
    const ragMatch = matchedPoolIds.match(/rag_library:(R\d+)/)
    const inRag = cleanText(row.in_rag_library).toLowerCase() === 'yes' || Boolean(ragMatch)
    const title = cleanText(row.title)
    const abstract = cleanText(row.abstract)
    const language = cleanText(row.language) || detectLanguage(`${title}\n${abstract}`)
    existing.push({
      id,
      pool: 'existing',
      title,
      authors: cleanText(row.authors),
      year: cleanText(row.year),
      journal: cleanText(row.venue),
      venue: cleanText(row.venue),
      doi,
      arxivId: extractArxiv({ arxiv_id: row.arxiv_id, doi, url: row.url }),
      url: cleanText(row.url) || (doi ? `https://doi.org/${doi}` : ''),
      abstract,
      snippet: cleanText(row.snippet),
      language,
      citedBy: cleanText(row.cited_by),
      citationCount: /^\d+$/.test(cleanText(row.cited_by)) ? Number(row.cited_by) : '',
      source: cleanText(row.source) || cleanText(row.sources),
      sources: cleanText(row.sources),
      direction: cleanText(row.direction),
      inReviewPool: cleanText(row.in_review_pool).toLowerCase() === 'yes',
      inRag,
      ragId: ragMatch ? ragMatch[1] : '',
      matchedPoolIds,
      reviewPoolId: (matchedPoolIds.match(/review_pool:(R\d+)/) || [])[1] || '',
      workType: cleanText(row.work_type),
      sourceId: cleanText(row.source_id),
      sourceFile: path.relative(root, paths.papersCsv).split(path.sep).join('/'),
    })
  }
  if (!existing.length) throw new Error('已有候选文献主表读取成功，但没有识别到任何有效文献行。')

  let registry
  try {
    registry = JSON.parse(registryRaw.replace(/^\uFEFF/, ''))
  } catch (error) {
    throw new Error(`RAG 注册表 JSON 解析失败：${error.message}`)
  }
  if (!registry?.papers || typeof registry.papers !== 'object' || Array.isArray(registry.papers)) throw new Error('registry.json 需要 papers 对象。')
  const registryPapers = registry.papers
  const rag = Object.values(registryPapers).map((p) => {
    const id = cleanText(p.paper_id || p.id)
    if (!id || !cleanText(p.title)) throw new Error('RAG 注册条目需提供编号和标题。')
    const annotation = RESEARCH_CONTEXT.seedResearchValues?.[id]
    const seedOverride = annotation?.doi && annotation.doi === normalizeDoi(p.doi) ? annotation : null
    const journal = cleanText(p.journal)
    const title = cleanText(p.title)
    const doi = normalizeDoi(p.doi)
    const item = {
      id,
      pool: 'rag',
      title,
      authors: cleanText(p.authors),
      year: cleanText(p.year),
      journal,
      venue: journal,
      doi,
      url: doi ? `https://doi.org/${doi}` : '',
      abstract: '',
      snippet: '',
      language: cleanText(p.language) || detectLanguage(title),
      citedBy: '',
      citationCount: '',
      source: 'Research RAG 专题知识库',
      direction: cleanText(registryPapers[id]?.direction || ''),
      inRag: true,
      ragId: id,
      chunks: Number.isFinite(Number(p.raw_chunks)) ? Number(p.raw_chunks) : 0,
      tokens: Number.isFinite(Number(p.tokens)) ? Number(p.tokens) : null,
      sourceFile: path.relative(root, paths.ragRegistry).split(path.sep).join('/'),
      seedDefault: id === 'R12' || id === 'R13',
      researchValue: seedOverride?.value || '',
      evidenceNote: seedOverride?.evidence || '元数据来自 RAG 注册表，全文覆盖需单独核实。',
      evidenceLevel: seedOverride?.evidenceLevel || '只有题录，待核验',
    }
    return item
  })
  rag.sort((a, b) => a.id.localeCompare(b.id))

  for (const paper of [...existing, ...rag]) paper.evidenceLevel = paper.evidenceLevel || evidenceLevelForPaper(paper)

  const ragById = new Map(rag.map((p) => [p.id, p]))
  if (ragById.size !== rag.length) throw new Error('RAG 注册表存在重复编号。')
  const defaultSeedIds = ['R12', 'R13'].filter((id) => ragById.has(id))
  if (defaultSeedIds.length === 0) {
    // 极端情况下 registry 缺少种子元数据时，回退到 文献主表中带 RAG 标记的记录（但不伪造研究价值）
    for (const id of ['R12', 'R13']) {
      const hit = existing.find((p) => p.ragId === id || p.id === id)
      if (hit) defaultSeedIds.push(hit.id)
    }
  }

  return {
    demo: registry.demo === true,
    loadedAt: new Date().toISOString(),
    dataRoot: root,
    counts: {
      existing: existing.length,
      rag: rag.length,
      reviewPool: existing.filter((p) => p.inReviewPool).length,
      ragChunks: rag.reduce((sum, p) => sum + (p.chunks || 0), 0),
      zhExisting: existing.filter((p) => p.language === 'zh').length,
      enExisting: existing.filter((p) => p.language === 'en').length,
    },
    existing,
    rag,
    defaultSeedIds: [...new Set(defaultSeedIds)],
    sources: [
      { key: 'papersCsv', label: SOURCE_SPECS.papersCsv.label, path: paths.papersCsv, records: existing.length, readOnly: true },
      { key: 'ragRegistry', label: SOURCE_SPECS.ragRegistry.label, path: paths.ragRegistry, records: rag.length, readOnly: true },
      { key: 'seedBib', label: SOURCE_SPECS.seedBib.label, path: paths.seedBib, records: seedBibPresent ? null : 0, readOnly: true, present: seedBibPresent },
    ],
    registryCounts: registry?.counts || null,
  }
}

export function paperMaps(library, state) {
  const existing = new Map()
  const rag = new Map()
  const custom = new Map()
  for (const p of library.existing || []) existing.set(p.id, p)
  for (const p of library.rag || []) rag.set(p.id, p)
  for (const p of state?.customPapers || []) custom.set(p.id, p)
  return { existing, rag, custom }
}

export function normalizePaperId(id) {
  const s = cleanText(id)
  if (/^p\d+$/i.test(s)) return s.toUpperCase()
  if (/^r\d+$/i.test(s)) return s.toUpperCase()
  if (/^c\d+$/i.test(s)) return s.toUpperCase()
  return s
}

export function getPaperById(library, state, rawId) {
  const id = normalizePaperId(rawId)
  const maps = paperMaps(library, state)
  if (maps.rag.has(id)) return maps.rag.get(id)
  if (maps.existing.has(id)) return maps.existing.get(id)
  if (maps.custom.has(id)) return maps.custom.get(id)
  return null
}

export function seedRecordToPaper(library, state, id) {
  const paper = getPaperById(library, state, id)
  if (paper) return paper
  return null
}

export function librarySnapshotForClient(library) {
  return {
    demo: library.demo,
    loadedAt: library.loadedAt,
    dataRoot: library.dataRoot,
    counts: library.counts,
    defaultSeedIds: library.defaultSeedIds,
    sources: library.sources,
    existing: library.existing,
    rag: library.rag,
  }
}
