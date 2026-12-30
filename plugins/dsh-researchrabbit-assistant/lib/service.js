// Host 服务编排：HTTP 路由、模型工具和 Client 共用同一份状态与只读资料库。
// 安全边界：所有文件读取仅限 library.js 中固定的只读来源；插件状态仅写入插件独立目录。

import { createHash, randomUUID } from 'node:crypto'
import path from 'node:path'
import {
  MAX_IMPORT_BYTES,
  ImportError,
  cleanText,
  normalizeDoi,
  detectImportFormat,
  parseCsvText,
  suggestFieldMapping,
  applyFieldMapping,
  parseBibTeX,
  parseRis,
  deduplicateBatch,
} from './dedup.js'
import {
  getPaperById,
  normalizePaperId,
  librarySnapshotForClient,
} from './library.js'
import {
  stateSummary,
  priorNewEntries,
  latestBatch,
  StoreError,
} from './store.js'
import {
  buildExport,
  buildSeedsExport,
  buildDoiList,
  buildPromptForSelected,
  rowRef,
  collectSelectedRows,
} from './export.js'
import { RESEARCH_CONTEXT } from './research-context.js'

export const ROUTE_BASE = '/api/researchrabbit'
const MAX_PREVIEWS = 5
const PREVIEW_TTL_MS = 30 * 60 * 1000

export class ServiceError extends Error {
  constructor(message, code = 'BAD_REQUEST', status = 400) {
    super(message)
    this.name = 'ServiceError'
    this.code = code
    this.status = status
  }
}

function asObject(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v) ? v : {}
}

export class ResearchRabbitService {
  constructor({ store, library, config = {} }) {
    this.store = store
    this.library = library
    this.config = config
    this.previews = new Map()
    this.store.bindLibrary(library)
    this.startedAt = new Date().toISOString()
  }

  libraryForClient() {
    return librarySnapshotForClient(this.library)
  }

  async getStatePayload() {
    const state = await this.store.read()
    return {
      state,
      summary: stateSummary(state, this.library),
      researchContext: {
        topic: RESEARCH_CONTEXT.topic,
        researchTitle: RESEARCH_CONTEXT.researchTitle,
        q1: RESEARCH_CONTEXT.q1,
        q2: RESEARCH_CONTEXT.q2,
        disclaimer: RESEARCH_CONTEXT.disclaimer,
        appEntry: RESEARCH_CONTEXT.appEntry,
        officialSite: RESEARCH_CONTEXT.officialSite,
        officialGuide: RESEARCH_CONTEXT.officialGuide,
        discoveryQuestions: RESEARCH_CONTEXT.discoveryQuestions,
        glossary: RESEARCH_CONTEXT.glossary,
        indicators: RESEARCH_CONTEXT.indicators,
        directionsA: RESEARCH_CONTEXT.directionsA,
        directionsB: RESEARCH_CONTEXT.directionsB,
        evidenceRules: RESEARCH_CONTEXT.evidenceRules,
        evidenceLevels: ['已有明确证据', '根据摘要初步判断', '只有题录，待核验', '当前材料无法判断'],
        seedResearchValues: Object.fromEntries(Object.entries(RESEARCH_CONTEXT.seedResearchValues)
          .filter(([id, info]) => this.library.rag.some(p => p.id === id && p.doi === info.doi))),
      },
    }
  }

  cleanupPreviews() {
    const now = Date.now()
    for (const [id, p] of this.previews) {
      if (now - p.createdAt > PREVIEW_TTL_MS) this.previews.delete(id)
    }
    while (this.previews.size >= MAX_PREVIEWS) {
      const oldest = this.previews.keys().next().value
      this.previews.delete(oldest)
    }
  }

  async previewImport(payload) {
    const data = asObject(payload)
    if (typeof data.text !== 'string' || !data.text.trim()) throw new ServiceError('文件内容为空，无法解析。', 'EMPTY_FILE')
    const bytes = Buffer.byteLength(data.text, 'utf8')
    if (bytes > MAX_IMPORT_BYTES) throw new ServiceError(`文件过大（${(bytes / 1024 / 1024).toFixed(1)} MB），单次导入上限 6 MB。`, 'FILE_TOO_LARGE')
    const filename = path.basename(cleanText(data.filename) || '未命名导入文件').slice(0, 300)
    const requested = cleanText(data.format || 'auto').toLowerCase()
    const format = ['auto', ''].includes(requested) ? detectImportFormat(data.text, filename) : requested === 'bib' ? 'bibtex' : requested
    if (!['csv', 'bibtex', 'ris'].includes(format)) throw new ServiceError('不支持的导入格式。请选择自动识别、CSV、BibTeX 或 RIS。', 'UNSUPPORTED_FORMAT')

    const state = await this.store.read()
    let rawRecords = []
    let headers = null
    let sampleRows = null
    let suggestedMapping = null
    let mapping = null
    let needsMapping = false
    let mappingMessage = ''

    if (format === 'csv') {
      let parsed
      try {
        parsed = parseCsvText(data.text)
      } catch (error) {
        throw new ServiceError(error instanceof ImportError ? error.message : `CSV 解析失败：${error.message}`, 'PARSE_ERROR')
      }
      headers = parsed.headers
      suggestedMapping = suggestFieldMapping(headers)
      if (data.mapping && typeof data.mapping === 'object' && !Array.isArray(data.mapping)) {
        mapping = {}
        for (const key of Object.keys(suggestedMapping)) {
          const chosen = cleanText(data.mapping[key])
          mapping[key] = chosen && headers.includes(chosen) ? chosen : ''
        }
      } else {
        mapping = { ...suggestedMapping }
      }
      sampleRows = parsed.rows.slice(0, 3).map((cells) => {
        const obj = {}
        headers.forEach((h, i) => { obj[h] = cells[i] ?? '' })
        return obj
      })
      // 标题为必填；未映射到标题时返回映射界面信息而不是直接失败，便于用户手动调整。
      if (!mapping.title) {
        return {
          previewId: null,
          needsMapping: true,
          message: '未能自动识别“标题”字段。请在下方手动选择各字段对应的 CSV 列，然后点击“按当前字段映射重新解析”。',
          filename,
          format,
          headers,
          sampleRows,
          suggestedMapping,
          mapping,
        }
      }
      const mapped = applyFieldMapping(headers, parsed.rows, mapping)
      const warnings = []
      const valid = []
      for (const rec of mapped) {
        if (!cleanText(rec.title) && !cleanText(rec.doi)) {
          warnings.push(`第 ${rec.sourceRow + 1} 行缺少标题与 DOI，已跳过。`)
          continue
        }
        valid.push(rec)
      }
      if (!valid.length) throw new ServiceError('CSV 中没有可导入的有效文献行（需要至少包含标题或 DOI）。', 'NO_VALID_ROWS')
      rawRecords = valid
      if (warnings.length) mappingMessage = warnings.join(' ')
    } else if (format === 'bibtex') {
      try {
        rawRecords = parseBibTeX(data.text)
      } catch (error) {
        throw new ServiceError(error instanceof ImportError ? error.message : `BibTeX 解析失败：${error.message}`, 'PARSE_ERROR')
      }
    } else {
      try {
        rawRecords = parseRis(data.text)
      } catch (error) {
        throw new ServiceError(error instanceof ImportError ? error.message : `RIS 解析失败：${error.message}`, 'PARSE_ERROR')
      }
    }

    const fileHash = createHash('sha256').update(format + '\n' + data.text.replace(/^\uFEFF/, '')).digest('hex')
    const duplicateFile = state.batches.find((b) => b.fileHash === fileHash) || null
    const priorNew = priorNewEntries(state)
    const deduped = deduplicateBatch(rawRecords, this.library, priorNew)
    const previewId = randomUUID()
    const warnings = []
    if (mappingMessage) warnings.push(mappingMessage)
    if (duplicateFile) warnings.push(`该文件已于 ${duplicateFile.importedAt} 作为批次 ${duplicateFile.batchId} 导入（${duplicateFile.filename}），同一文件不能重复导入；当前仅提供预览，不能提交。`)
    const preview = {
      id: previewId,
      filename,
      format,
      fileHash,
      rows: deduped.rows,
      counts: deduped.counts,
      relations: deduped.relations,
      mapping: mapping || null,
      headers,
      sampleRows,
      suggestedMapping,
      warnings,
      duplicateFile: duplicateFile ? { batchId: duplicateFile.batchId, filename: duplicateFile.filename, importedAt: duplicateFile.importedAt } : null,
      baseBatchCount: state.batches.length,
      baseNextRrNumber: state.nextRrNumber,
      createdAt: Date.now(),
      rawBytes: bytes,
    }
    this.cleanupPreviews()
    this.previews.set(previewId, preview)
    return {
      previewId,
      needsMapping: false,
      filename,
      format,
      rawBytes: bytes,
      headers,
      sampleRows,
      suggestedMapping,
      mapping,
      counts: deduped.counts,
      rows: deduped.rows,
      relations: deduped.relations,
      warnings,
      duplicateFile: preview.duplicateFile,
      canCommit: !duplicateFile,
      createdAt: new Date(preview.createdAt).toISOString(),
    }
  }

  async commitImport(payload) {
    const data = asObject(payload)
    const previewId = cleanText(data.previewId)
    const preview = this.previews.get(previewId)
    if (!preview || Date.now() - preview.createdAt > PREVIEW_TTL_MS) {
      throw new ServiceError('导入预览已过期或服务已重启，请重新选择文件并预览。', 'PREVIEW_EXPIRED')
    }
    if (preview.duplicateFile) throw new ServiceError('同一文件已导入过，不能重复提交。', 'DUPLICATE_FILE')
    const { state, result } = await this.store.commitBatch({
      preview: {
        ...preview,
        baseBatchCount: preview.baseBatchCount,
        baseNextRrNumber: preview.baseNextRrNumber,
      },
      filename: preview.filename,
      format: preview.format,
      fileHash: preview.fileHash,
    })
    this.previews.delete(previewId)
    return { state, summary: stateSummary(state, this.library), batch: result.batch }
  }

  async clearPreviews() {
    this.previews.clear()
  }

  async dispatchAction(action, rawPayload) {
    const payload = asObject(rawPayload)
    const act = cleanText(action)
    switch (act) {
      case 'setSeeds': {
        const { state } = await this.store.setSeeds(payload.ids)
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'addCustom': {
        const { state, result } = await this.store.addCustom(payload.paper || payload, payload.select !== false)
        return { state, summary: stateSummary(state, this.library), paper: result.paper }
      }
      case 'saveSeedSet': {
        const { state } = await this.store.saveSeedSet(payload.name, payload.ids)
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'deleteSeedSet': {
        const { state } = await this.store.deleteSeedSet(cleanText(payload.id))
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'restoreExamples': {
        const { state } = await this.store.restoreExamples()
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'previewImport':
        return this.previewImport(payload)
      case 'commitImport':
        return this.commitImport(payload)
      case 'updateRow': {
        const { state } = await this.store.updateRow(cleanText(payload.batchId), cleanText(payload.rowKey), payload.patch)
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'removeBatch': {
        const { state } = await this.store.removeBatch(cleanText(payload.batchId))
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'clearImports': {
        const { state } = await this.store.clearImports()
        this.previews.clear()
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'resetDemo': {
        const { state } = await this.store.resetDemo()
        this.previews.clear()
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'clearAllData': {
        const { state } = await this.store.clearAllPluginData()
        this.previews.clear()
        return { state, summary: stateSummary(state, this.library) }
      }
      case 'export': {
        const state = await this.store.read()
        return { export: buildExport({ kind: payload.kind, format: payload.format, state, library: this.library }) }
      }
      case 'exportSeeds': {
        const state = await this.store.read()
        return { export: buildSeedsExport(state, this.library) }
      }
      case 'buildPrompt': {
        const state = await this.store.read()
        const promptPayload = buildPromptForSelected(state, this.library)
        const { state: nextState, result: logged } = await this.store.logAnalysis({
          mode: 'clipboard',
          paperKeys: promptPayload.paperKeys,
          paperIds: promptPayload.paperIds,
          prompt: promptPayload.prompt,
          selectedCount: promptPayload.selectedCount,
        })
        return {
          promptPayload: { ...promptPayload, analysisRecordId: logged.analysisRecord.id },
          analysisRecord: logged.analysisRecord,
          state: nextState,
          summary: stateSummary(nextState, this.library),
        }
      }
      case 'getSelectedDois': {
        const state = await this.store.read()
        return { dois: buildDoiList(state, this.library) }
      }
      default:
        throw new ServiceError(`未知操作：${act || '(空)'}`, 'UNKNOWN_ACTION')
    }
  }

  // -------------------------------------------------------------------------
  // 模型工具查询
  // -------------------------------------------------------------------------

  serializePaper(paper, state) {
    const annotation = RESEARCH_CONTEXT.seedResearchValues?.[paper.id]
    const seedOverride = annotation?.doi && annotation.doi === paper.doi ? annotation : null
    return {
      id: paper.id,
      title: paper.title,
      authors: paper.authors,
      year: paper.year,
      journal: paper.journal || paper.venue || '',
      doi: paper.doi || '',
      url: paper.url || (paper.doi ? `https://doi.org/${paper.doi}` : ''),
      abstract: paper.abstract || '',
      language: paper.language || '',
      source: paper.source || '',
      citationCount: paper.citationCount ?? paper.citedBy ?? '',
      inRag: Boolean(paper.inRag),
      ragId: paper.ragId || '',
      ragChunks: paper.chunks ?? null,
      direction: paper.direction || '',
      isSeed: (state.seeds || []).includes(paper.id),
      researchValue: seedOverride?.value || paper.researchValue || '',
      evidenceNote: seedOverride?.evidence || paper.evidenceNote || '',
      evidenceLevel: seedOverride?.evidenceLevel || paper.evidenceLevel || (paper.abstract ? '根据摘要初步判断' : '只有题录，待核验'),
      sourceFile: paper.sourceFile || '',
    }
  }

  async getSeedsPayload() {
    const state = await this.store.read()
    const seeds = []
    for (const id of state.seeds || []) {
      const paper = getPaperById(this.library, state, id)
      if (paper) seeds.push(this.serializePaper(paper, state))
    }
    return {
      topic: RESEARCH_CONTEXT.topic,
      demo: this.library.demo,
      count: seeds.length,
      seeds,
      note: seeds.length ? '以上为当前已选种子论文（来自插件持久化状态）。' : '当前未选择任何种子论文。可调用者提示用户恢复 R12/R13 示例种子。',
    }
  }

  async getStatsPayload() {
    const state = await this.store.read()
    const summary = stateSummary(state, this.library)
    const batches = (state.batches || []).map((b) => ({
      batchId: b.batchId,
      filename: b.filename,
      format: b.format,
      importedAt: b.importedAt,
      counts: b.counts,
      equation: b.counts ? `${b.counts.rawCount} = ${b.counts.internalDuplicateCount} + ${b.counts.existingCount} + ${b.counts.suspectedCount} + ${b.counts.newCount}` : '',
    }))
    return {
      topic: RESEARCH_CONTEXT.topic,
      ...summary,
      ragCount: this.library.counts.rag,
      ragChunks: this.library.counts.ragChunks,
      library: {
        existingCount: this.library.counts.existing,
        ragCount: this.library.counts.rag,
        ragChunks: this.library.counts.ragChunks,
        sources: (this.library.sources || []).map((s) => ({ label: s.label, path: s.path.split(/[\\/]/).pop(), records: s.records, readOnly: true })),
      },
      batches,
      note: this.library.demo ? '离线示例库，仅含题录和示例登记，未附全文。' : '统计来自当前插件状态，未导入时对应字段为 null。',
    }
  }

  findImportedRow(state, ref) {
    const wanted = cleanText(ref)
    if (!wanted) return null
    const batches = state.batches || []
    if (wanted.includes(':')) {
      const idx = wanted.indexOf(':')
      const batchId = wanted.slice(0, idx)
      const rowKey = wanted.slice(idx + 1)
      const batch = batches.find((b) => b.batchId === batchId)
      const row = batch?.rows?.find((r) => r.rowKey === rowKey)
      if (batch && row) return { batch, row, ref: rowRef(batch, row) }
    }
    for (const batch of batches) {
      for (const row of batch.rows || []) {
        if (row.paperId && row.paperId === wanted) return { batch, row, ref: rowRef(batch, row) }
      }
    }
    for (const batch of batches) {
      for (const row of batch.rows || []) {
        if (row.rowKey === wanted) return { batch, row, ref: rowRef(batch, row) }
      }
    }
    for (const batch of batches) {
      for (const row of batch.rows || []) {
        if (row.matchedId && row.matchedId.toUpperCase() === wanted.toUpperCase()) return { batch, row, ref: rowRef(batch, row) }
      }
    }
    return null
  }

  serializeImportedRow(batch, row, { includeAbstract = true } = {}) {
    const ref = rowRef(batch, row)
    return {
      ref,
      batchId: batch.batchId,
      paperId: row.paperId || '',
      matchedId: row.matchedId || '',
      title: row.title,
      authors: row.authors || '',
      year: row.year || '',
      journal: row.journal || '',
      doi: row.doi || '',
      url: row.url || (row.doi ? `https://doi.org/${row.doi}` : ''),
      ...(includeAbstract ? { abstract: row.abstract || '' } : { hasAbstract: Boolean(row.abstract) }),
      language: row.language || '',
      citationCount: row.citationCount ?? '',
      source: row.source || '',
      keywords: row.keywords || '',
      status: row.status,
      statusLabel: row.statusLabel,
      matchPool: row.matchPool || '',
      matchPoolLabel: row.matchPoolLabel || '',
      matchBasis: row.matchBasis || '',
      matchBasisLabel: row.matchBasisLabel || '',
      matchNote: row.matchNote || '',
      matchSimilarity: row.matchSimilarity ?? null,
      matchedTitle: row.matchedTitle || '',
      matchedYear: row.matchedYear || '',
      inRag: Boolean(row.inRag),
      ragId: row.ragId || '',
      duplicateOfRow: row.duplicateOfRow ?? null,
      duplicateOfTitle: row.duplicateOfTitle || '',
      versionNote: row.versionNote || '',
      relations: row.relations || [],
      flags: row.flags || {},
      evidenceLevel: row.flags?.evidenceLevel || (row.abstract ? '根据摘要初步判断' : '只有题录，待核验'),
      sourceFile: batch.filename,
      importedAt: batch.importedAt,
      format: batch.format,
    }
  }

  async getCandidatesPayload(rawArgs = {}) {
    const args = asObject(rawArgs)
    const state = await this.store.read()
    const ids = Array.isArray(args.ids) ? args.ids.map(cleanText).filter(Boolean).slice(0, 100) : null
    const status = cleanText(args.status)
    const batchId = cleanText(args.batchId)
    const search = cleanText(args.search).toLowerCase()
    const selectedOnly = args.selectedForAi === true
    const marked = cleanText(args.marked)
    const limit = Math.min(200, Math.max(1, Number.isInteger(args.limit) ? args.limit : 50))
    const includeAbstract = args.includeAbstract !== false
    const all = []
    for (const batch of state.batches || []) {
      if (batchId && batch.batchId !== batchId) continue
      for (const row of batch.rows || []) all.push({ batch, row })
    }
    let items = []
    const notFound = []
    if (ids) {
      for (const id of ids) {
        const hit = this.findImportedRow(state, id)
        if (hit) items.push(hit)
        else notFound.push(id)
      }
    } else {
      items = all
      if (status && status !== 'all') items = items.filter(({ row }) => row.status === status)
      if (args.includeInternal === false || !status) items = items.filter(({ row }) => row.status !== 'internal_duplicate' || status === 'internal_duplicate')
      if (selectedOnly) items = items.filter(({ row }) => Boolean(row.flags?.selectedForAi))
      if (marked === 'read') items = items.filter(({ row }) => Boolean(row.flags?.readRecommended))
      if (marked === 'rag') items = items.filter(({ row }) => Boolean(row.flags?.ragCandidate))
      if (search) {
        items = items.filter(({ row }) => [row.title, row.authors, row.doi, row.journal, row.matchedId, row.paperId, row.abstract].some((v) => cleanText(v).toLowerCase().includes(search)))
      }
    }
    const total = items.length
    const selected = items.slice(0, limit)
    return {
      total,
      returned: selected.length,
      truncated: total > selected.length,
      notFound,
      filters: { ids, status: status || 'all', batchId: batchId || null, search: search || '', selectedOnly, marked: marked || null, limit },
      candidates: selected.map(({ batch, row }) => this.serializeImportedRow(batch, row, { includeAbstract })),
      note: '仅返回插件已导入的候选文献；不读取任意本地路径。疑似重复与文件内部重复均保留原状态，不自动合并。',
    }
  }

  async getPaperDetailsPayload(rawArgs = {}) {
    const args = asObject(rawArgs)
    const rawId = cleanText(args.id || args.ref || args.paperId)
    if (!rawId) throw new ServiceError('请提供文献编号（如 R12、P0202、RR001 或导入行引用）。', 'MISSING_ID')
    const state = await this.store.read()
    const imported = this.findImportedRow(state, rawId)
    if (imported) {
      const serialized = this.serializeImportedRow(imported.batch, imported.row)
      return {
        ...serialized,
        source: 'imported',
        bibliographicSource: serialized.source,
        note: '该记录来自插件持久化的导入批次；证据等级由现有字段判断，不代表已读全文。',
      }
    }
    const paper = getPaperById(this.library, state, rawId)
    if (paper) {
      const serialized = this.serializePaper(paper, state)
      return {
        ...serialized,
        source: paper.pool === 'rag' ? 'rag_registry' : paper.pool === 'custom' ? 'custom' : 'existing_library',
        bibliographicSource: serialized.source,
        snippet: paper.snippet || '',
        note: paper.pool === 'rag' ? '该文献有 RAG 注册表记录；正文片段未通过本工具返回。' : '该文献来自只读研究资料库；未附全文，不得据题录编造结论。',
      }
    }
    throw new ServiceError(`找不到文献编号：${rawId}。可用编号：当前种子、已有文献的 P 编号、RAG 的 R 编号、自定义 C 编号或已导入记录引用。`, 'NOT_FOUND', 404)
  }

  async getDedupPayload(rawArgs = {}) {
    const args = asObject(rawArgs)
    const state = await this.store.read()
    const batchId = cleanText(args.batchId) || latestBatch(state)?.batchId || ''
    const batch = (state.batches || []).find((b) => b.batchId === batchId)
    if (!batch) {
      return { batchId: null, counts: null, equation: '', rows: [], total: 0, note: '尚未导入任何文献。' }
    }
    const status = cleanText(args.status)
    const includeInternal = args.includeInternal !== false
    const limit = Math.min(500, Math.max(1, Number.isInteger(args.limit) ? args.limit : 200))
    let rows = (batch.rows || []).map((row) => this.serializeImportedRow(batch, row, { includeAbstract: args.includeAbstract === true }))
    if (status && status !== 'all') rows = rows.filter((r) => r.status === status)
    if (!includeInternal) rows = rows.filter((r) => r.status !== 'internal_duplicate')
    const total = rows.length
    const counts = batch.counts
    const equation = counts ? `${counts.rawCount} = ${counts.internalDuplicateCount} + ${counts.existingCount} + ${counts.suspectedCount} + ${counts.newCount}` : ''
    return {
      batchId: batch.batchId,
      filename: batch.filename,
      format: batch.format,
      importedAt: batch.importedAt,
      counts,
      equation,
      total,
      returned: Math.min(total, limit),
      truncated: total > limit,
      rows: rows.slice(0, limit),
      relations: batch.relations || null,
      note: '统计口径：本次导入 N = 文件内部重复 X + 已有文献 Y + 疑似重复 Z + 全新候选 M；已进入 RAG 是独立状态标记，不重复计数。',
    }
  }

  async getResearchContextPayload() {
    const state = await this.store.read()
    return {
      ...RESEARCH_CONTEXT,
      currentSeeds: [...(state.seeds || [])],
      evidenceLevels: ['已有明确证据', '根据摘要初步判断', '只有题录，待核验', '当前材料无法判断'],
      note: '以上为当前研究设计与上下文；不得将其当作文献发现结论，也不得根据题名编造结论、系数或样本。',
    }
  }
}

// 工具结果的紧凑文本渲染（模型实际读取 render 返回的文本）。
export function renderJsonLike(title, value) {
  return [{ type: 'text', text: `${title}\n${JSON.stringify(value, null, 2)}` }]
}

export function renderSeeds(_args, value) {
  const v = value || {}
  const lines = [`rr_get_seeds · 当前种子论文 ${v.count ?? 0} 篇 · 主题：${v.topic || ''}`]
  if (!v.seeds?.length) lines.push('（当前没有已选种子论文）')
  for (const [i, p] of (v.seeds || []).entries()) {
    lines.push('')
    lines.push(`${i + 1}. [${p.id}] ${p.title}`)
    lines.push(`   作者：${p.authors || '—'}；年份：${p.year || '—'}；期刊：${p.journal || '—'}；DOI：${p.doi || '—'}`)
    lines.push(`   链接：${p.url || '—'}；是否进入RAG：${p.inRag ? `是${p.ragId ? `（${p.ragId}）` : ''}` : '否'}；证据等级：${p.evidenceLevel || '—'}`)
    if (p.researchValue) lines.push(`   研究价值：${p.researchValue}`)
    if (p.evidenceNote) lines.push(`   证据依据：${p.evidenceNote}`)
  }
  if (v.note) lines.push('', v.note)
  return [{ type: 'text', text: lines.join('\n') }]
}

export function renderStats(_args, value) {
  const v = value || {}
  const lines = [
    'rr_get_library_stats · 文献库与本次导入统计',
    `- 已有文献数量（只读主表）：${v.library?.existingCount ?? '—'}`,
    `- RAG 知识库：${v.library?.ragCount ?? '—'} 篇 / ${v.library?.ragChunks ?? '—'} 片段`,
    `- 已选种子论文：${v.seedCount ?? 0} 篇`,
    `- 本次导入数量：${v.importCount === null || v.importCount === undefined ? '尚未导入' : v.importCount}`,
    `- 新增文献数量：${v.newCount === null || v.newCount === undefined ? '尚未导入' : v.newCount}`,
    `- 重复文献数量（文件内部重复 + 已有文献）：${v.duplicateCount === null || v.duplicateCount === undefined ? '尚未导入' : v.duplicateCount}`,
    `- 待人工核验数量（疑似重复）：${v.pendingReviewCount === null || v.pendingReviewCount === undefined ? '尚未导入' : v.pendingReviewCount}`,
    `- 历史批次：${v.batchCount ?? 0} 个；累计新增候选：${v.totalNewAcrossBatches ?? 0} 篇；分析提示词记录：${v.analysisRecordCount ?? 0} 条`,
  ]
  if (v.currentBatch?.counts) {
    const c = v.currentBatch.counts
    lines.push('', `当前批次 ${v.currentBatch.batchId}（${v.currentBatch.filename}）核对：${c.rawCount} = 文件内部重复 ${c.internalDuplicateCount} + 已有文献 ${c.existingCount} + 疑似重复 ${c.suspectedCount} + 新增候选 ${c.newCount}`)
  }
  for (const b of v.batches || []) lines.push(`批次 ${b.batchId}：${b.filename}；${b.equation}`)
  for (const s of v.library?.sources || []) lines.push(`只读来源：${s.label}（${s.records == null ? '仅核对文件存在' : s.records + ' 条'}）${s.path}`)
  if (v.note) lines.push('', v.note)
  return [{ type: 'text', text: lines.join('\n') }]
}

export function renderCandidates(_args, value) {
  const v = value || {}
  const lines = [`rr_get_candidates · 返回 ${v.returned ?? 0}/${v.total ?? 0} 条已导入候选（仅插件管理的数据）`]
  if (v.notFound?.length) lines.push(`未找到的编号：${v.notFound.join('、')}`)
  if (v.truncated) lines.push('结果已按 limit 截断；可提高 limit 或缩小 ids 范围。')
  for (const c of v.candidates || []) {
    lines.push('')
    lines.push(`[${c.ref}] ${c.paperId ? c.paperId + ' · ' : ''}${c.title || '(无标题)'}`)
    lines.push(`  作者：${c.authors || '—'}；年份：${c.year || '—'}；期刊：${c.journal || '—'}；DOI：${c.doi || '—'}；语言：${c.language || '—'}`)
    lines.push(`  链接：${c.url || '—'}；来源：${c.source || '—'}；被引：${c.citationCount === '' ? '未提供' : c.citationCount}`)
    lines.push(`  状态：${c.statusLabel}；匹配编号：${c.matchedId || '—'}；匹配依据：${c.matchBasisLabel || '—'}；是否进入RAG：${c.inRag ? `是${c.ragId ? `（${c.ragId}）` : ''}` : '否'}`)
    if (c.matchNote) lines.push(`  匹配说明：${c.matchNote}`)
    lines.push(`  标记：AI已选=${c.flags?.selectedForAi ? '是' : '否'}；推荐精读=${c.flags?.readRecommended ? '是' : '否'}；RAG候选=${c.flags?.ragCandidate ? '是' : '否'}；证据等级=${c.evidenceLevel || '—'}`)
    if (c.flags?.ragReason) lines.push(`  推荐理由：${c.flags.ragReason}`)
    lines.push(`  批次：${c.batchId}（${c.sourceFile}，${c.importedAt}）`)
    if (c.abstract) lines.push(`  摘要：${c.abstract}`)
    else if ('abstract' in c) lines.push('  摘要：当前导入材料未提供摘要（只能作题录级线索，不得推断方法或结论）。')
  }
  if (v.note) lines.push('', v.note)
  return [{ type: 'text', text: lines.join('\n') }]
}

export function renderDetails(_args, value) {
  const v = value || {}
  const lines = [`rr_get_paper_details · 来源：${v.source || '未知'}`]
  lines.push(`- 编号：${v.paperId || v.id || v.ref || '—'}（引用：${v.ref || v.id || '—'}）`)
  lines.push(`- 标题：${v.title || '—'}`)
  lines.push(`- 作者：${v.authors || '—'}；年份：${v.year || '—'}；期刊：${v.journal || '—'}；语言：${v.language || '—'}`)
  lines.push(`- DOI：${v.doi || '—'}；链接：${v.url || '—'}`)
  lines.push(`- 是否进入 RAG：${v.inRag ? `是${v.ragId ? `（${v.ragId}）` : ''}` : '否'}；isSeed=${v.isSeed === undefined ? '—' : v.isSeed ? '是' : '否'}；证据等级：${v.evidenceLevel || '—'}`)
  if (v.source === 'imported') {
    lines.push(`- 当前状态：${v.statusLabel}；匹配编号：${v.matchedId || '—'}；匹配依据：${v.matchBasisLabel || '—'}；匹配说明：${v.matchNote || '—'}`)
    lines.push(`- 批次：${v.batchId}（${v.sourceFile}，${v.importedAt}）；标记：推荐精读=${v.flags?.readRecommended ? '是' : '否'}；RAG候选=${v.flags?.ragCandidate ? '是' : '否'}；AI已选=${v.flags?.selectedForAi ? '是' : '否'}`)
    if (v.flags?.ragReason) lines.push(`- 推荐理由：${v.flags.ragReason}`)
    if (v.duplicateOfTitle) lines.push(`- 文件内重复于：第 ${v.duplicateOfRow} 行 ${v.duplicateOfTitle}`)
  }
  if (v.researchValue) lines.push(`- 研究价值：${v.researchValue}`)
  if (v.evidenceNote) lines.push(`- 证据依据：${v.evidenceNote}`)
  if (v.abstract) lines.push(`- 摘要：${v.abstract}`)
  else if (v.source !== 'rag_registry') lines.push('- 摘要：当前材料未提供摘要。')
  if (v.note) lines.push(`- 说明：${v.note}`)
  return [{ type: 'text', text: lines.join('\n') }]
}

export function renderDedup(_args, value) {
  const v = value || {}
  if (!v.batchId) return [{ type: 'text', text: `rr_get_dedup_results\n${v.note || '尚未导入任何文献。'}` }]
  const lines = [
    `rr_get_dedup_results · 批次 ${v.batchId}（${v.filename}，${v.format}，${v.importedAt}）`,
    `统计核对：本次导入 ${v.counts.rawCount} 条 → 文件内部重复 ${v.counts.internalDuplicateCount} 条 → 已有文献 ${v.counts.existingCount} 篇 → 疑似重复 ${v.counts.suspectedCount} 篇 → 新增候选 ${v.counts.newCount} 篇`,
    `核对式：${v.equation}`,
    `返回 ${v.returned}/${v.total} 行`,
  ]
  for (const r of v.rows || []) {
    lines.push(`- 第${r.duplicateOfRow ? `（重复自第${r.duplicateOfRow}行）` : ''}源行 ${r.paperId || r.ref} · [${r.statusLabel}] ${r.title}（${r.year || '—'}）DOI=${r.doi || '—'}；匹配编号=${r.matchedId || '—'}；依据=${r.matchBasisLabel || '—'}；RAG=${r.inRag ? '是' : '否'}；证据=${r.evidenceLevel}`)
    if (r.matchNote) lines.push(`    说明：${r.matchNote}`)
  }
  if (v.note) lines.push('', v.note)
  return [{ type: 'text', text: lines.join('\n') }]
}

export function renderResearchContext(_args, value) {
  const v = value || {}
  const lines = [
    'rr_get_research_context · 当前研究主题与上下文',
    `- 主题：${v.topic || '—'}`,
    `- 题目：${v.researchTitle || '—'}`,
    `- Q1：${v.q1 || '—'}`,
    `- Q2：${v.q2 || '—'}`,
    `- 当前种子：${(v.currentSeeds || []).join('、') || '无'}`,
  ]
  for (const ind of v.indicators || []) lines.push(`- ${ind.code} ${ind.name}：${ind.definition}`)
  lines.push(`- Y3 基准口径：${(v.y3Baseline || []).join('、')}`)
  lines.push(`- 方向 A：${(v.directionsA || []).map((d) => `${d.code} ${d.label}`).join('；')}`)
  lines.push(`- 方向 B：${(v.directionsB || []).map((d) => `${d.code} ${d.label}`).join('；')}`)
  lines.push('- 证据等级与真实性规则：')
  for (const r of v.evidenceRules || []) lines.push(`  - ${r}`)
  for (const r of v.forbiddenInferences || []) lines.push(`  - ${r}`)
  lines.push('- 拓展问题（仅作为待探索问题，不预置结论）：')
  for (const q of v.discoveryQuestions || []) lines.push(`  - ${q}`)
  if (v.disclaimer) lines.push(`- 说明：${v.disclaimer}`)
  if (v.note) lines.push('', v.note)
  return [{ type: 'text', text: lines.join('\n') }]
}

// 防止误用：提供方若不是纯文本渲染结果时直接报错。
export function firstText(value) {
  return Array.isArray(value) ? value.filter((x) => x && x.type === 'text').map((x) => x.text).join('\n') : String(value ?? '')
}

export { normalizePaperId, normalizeDoi, ImportError }
