// 插件独立持久化：只写 $DSH_HOME/data/dsh-researchrabbit-assistant/state.json。
// 不修改 文献主表、RAG 向量库、My-Paper-Search 原始文件或 dsh 其它插件数据。

import fs from 'node:fs/promises'
import path from 'node:path'
import { randomUUID } from 'node:crypto'
import os from 'node:os'
import {
  MAX_IMPORT_RECORDS,
  cleanText,
  cleanTitle,
  cleanAuthors,
  normalizeDoi,
  parseYear,
  normTitle,
  detectLanguage,
  safeHttpUrl,
  ImportError,
} from './dedup.js'
import { normalizePaperId, getPaperById } from './library.js'

export const ALLOWED_EVIDENCE_LEVELS = ['已有明确证据', '根据摘要初步判断', '只有题录，待核验', '当前材料无法判断']
export const MAX_STATE_FILE_BYTES = 32 * 1024 * 1024

export class StoreError extends Error {
  constructor(message, code = 'STORE_ERROR') {
    super(message)
    this.name = 'StoreError'
    this.code = code
  }
}

export function resolveStateDir(env = process.env) {
  const explicit = cleanText(env.RESEARCHRABBIT_STATE_DIR)
  if (explicit) return path.resolve(explicit)
  const dshHome = cleanText(env.DSH_HOME) || path.join(os.homedir(), '.dsh')
  return path.join(path.resolve(dshHome), 'data', 'dsh-researchrabbit-assistant')
}

export function createInitialState(library) {
  return {
    version: 1,
    revision: 0,
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    seeds: [...(library.defaultSeedIds || [])],
    customPapers: [],
    savedSeedSets: [],
    batches: [],
    analysisRecords: [],
    nextRrNumber: 1,
    nextCustomNumber: 1,
    nextBatchNumber: 1,
  }
}

function isObject(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v)
}

export function normalizeLoadedState(raw, library) {
  if (!isObject(raw)) throw new StoreError('插件状态文件结构无效。', 'STATE_INVALID')
  const base = createInitialState(library)
  const state = {
    ...base,
    ...raw,
    version: 1,
    revision: Number.isInteger(raw.revision) && raw.revision >= 0 ? raw.revision : 0,
    seeds: Array.isArray(raw.seeds) ? raw.seeds.map(normalizePaperId).filter(Boolean) : base.seeds,
    customPapers: Array.isArray(raw.customPapers) ? raw.customPapers.filter(isObject) : [],
    savedSeedSets: Array.isArray(raw.savedSeedSets) ? raw.savedSeedSets.filter(isObject) : [],
    batches: Array.isArray(raw.batches) ? raw.batches.filter(isObject) : [],
    analysisRecords: Array.isArray(raw.analysisRecords) ? raw.analysisRecords.filter(isObject) : [],
    nextRrNumber: Number.isInteger(raw.nextRrNumber) && raw.nextRrNumber >= 1 ? raw.nextRrNumber : 1,
    nextCustomNumber: Number.isInteger(raw.nextCustomNumber) && raw.nextCustomNumber >= 1 ? raw.nextCustomNumber : 1,
    nextBatchNumber: Number.isInteger(raw.nextBatchNumber) && raw.nextBatchNumber >= 1 ? raw.nextBatchNumber : 1,
  }
  state.seeds = [...new Set(state.seeds)]
  return state
}

export function cloneState(state) {
  return structuredClone(state)
}

export function priorNewEntries(state) {
  const entries = []
  for (const batch of state.batches || []) {
    for (const row of batch.rows || []) {
      if (row.status === 'new' && row.paperId) {
        entries.push({
          id: row.paperId,
          title: row.title || '',
          authors: row.authors || '',
          year: row.year || '',
          doi: row.doi || '',
          arxivId: row.arxivId || '',
          inRag: false,
          ragId: '',
        })
      }
    }
  }
  return entries
}

export function latestBatch(state) {
  const batches = state.batches || []
  return batches.length ? batches[batches.length - 1] : null
}

export function stateSummary(state, library) {
  const batch = latestBatch(state)
  const counts = batch?.counts || null
  return {
    existingCount: library.counts.existing,
    ragCount: library.counts.rag,
    seedCount: state.seeds.length,
    batchCount: state.batches.length,
    customCount: state.customPapers.length,
    savedSeedSetCount: state.savedSeedSets.length,
    currentBatchId: batch?.batchId || null,
    currentBatch: batch
      ? {
          batchId: batch.batchId,
          filename: batch.filename,
          format: batch.format,
          importedAt: batch.importedAt,
          counts,
          duplicateCount: (counts?.internalDuplicateCount || 0) + (counts?.existingCount || 0),
          pendingCount: counts?.suspectedCount || 0,
        }
      : null,
    // 尚未导入时这些统计返回 null，界面显示 “—”
    importCount: counts ? counts.rawCount : null,
    newCount: counts ? counts.newCount : null,
    duplicateCount: counts ? (counts.internalDuplicateCount || 0) + (counts.existingCount || 0) : null,
    pendingReviewCount: counts ? counts.suspectedCount : null,
    totalNewAcrossBatches: state.batches.reduce((sum, b) => sum + (b.rows || []).filter((r) => r.status === 'new').length, 0),
    nextRrNumber: state.nextRrNumber,
    analysisRecordCount: state.analysisRecords.length,
  }
}

export class PluginStore {
  constructor(root) {
    this.dir = path.resolve(root || resolveStateDir())
    this.file = path.join(this.dir, 'state.json')
    this.library = null
    this.queue = Promise.resolve()
  }

  bindLibrary(library) {
    this.library = library
    return this
  }

  requireLibrary() {
    if (!this.library) throw new StoreError('研究资料库尚未加载。', 'LIBRARY_NOT_READY')
    return this.library
  }

  async init() {
    await fs.mkdir(this.dir, { recursive: true })
  }

  async read() {
    const lib = this.requireLibrary()
    await this.init()
    let stat
    try {
      stat = await fs.stat(this.file)
    } catch (error) {
      if (error?.code === 'ENOENT') return createInitialState(lib)
      throw error
    }
    if (stat.size > MAX_STATE_FILE_BYTES) throw new StoreError('插件状态文件过大（超过 32 MB），已拒绝读取以保护数据。', 'STATE_TOO_LARGE')
    let raw
    try {
      raw = JSON.parse((await fs.readFile(this.file, 'utf8')).replace(/^\uFEFF/, ''))
    } catch (error) {
      throw new StoreError(`插件状态文件无法解析：${error.message}。原文件未被覆盖，请先备份后检查。`, 'STATE_CORRUPT')
    }
    return normalizeLoadedState(raw, lib)
  }

  async write(state) {
    await this.init()
    const payload = JSON.stringify(state, null, 2)
    const temp = path.join(this.dir, `.state-${process.pid}-${randomUUID()}.tmp`)
    await fs.writeFile(temp, payload, 'utf8')
    try {
      await fs.rename(temp, this.file)
    } catch (error) {
      await fs.rm(temp, { force: true }).catch(() => {})
      throw error
    }
  }

  async mutate(mutator) {
    const run = async () => {
      const lib = this.requireLibrary()
      const current = await this.read()
      const draft = cloneState(current)
      const result = await mutator(draft, lib)
      draft.revision = current.revision + 1
      draft.updatedAt = new Date().toISOString()
      await this.write(draft)
      return { state: draft, result }
    }
    const next = this.queue.then(run, run)
    this.queue = next.catch(() => {})
    return next
  }

  async setSeeds(ids) {
    return this.mutate((state, lib) => {
      if (!Array.isArray(ids)) throw new StoreError('种子文献编号列表格式无效。', 'INVALID_SEEDS')
      if (ids.length > 1000) throw new StoreError('种子文献数量过多（最多 1000 篇）。', 'INVALID_SEEDS')
      const unique = []
      for (const raw of ids) {
        const id = normalizePaperId(raw)
        if (!id) continue
        if (!getPaperById(lib, state, id)) throw new StoreError(`找不到文献编号：${id}。`, 'UNKNOWN_PAPER')
        if (!unique.includes(id)) unique.push(id)
      }
      state.seeds = unique
      return { seeds: unique }
    })
  }

  async addCustom(payload, select = true) {
    return this.mutate((state, lib) => {
      const data = isObject(payload) ? payload : {}
      const title = cleanTitle(data.title)
      if (!title) throw new StoreError('手动录入文献时，标题不能为空。', 'INVALID_CUSTOM')
      if (title.length > 600) throw new StoreError('标题过长（最多 600 字符）。', 'INVALID_CUSTOM')
      const authors = cleanAuthors(data.authors).slice(0, 1000)
      const yearText = cleanText(data.year)
      const parsedYear = parseYear(yearText)
      if (yearText && !parsedYear) throw new StoreError('年份格式无效，请输入四位年份（如 2023）。', 'INVALID_CUSTOM')
      const rawDoi = cleanText(data.doi)
      const doi = rawDoi ? normalizeDoi(rawDoi) : ''
      if (rawDoi && !doi) throw new StoreError('DOI 格式无效（应以 10. 开头，例如 10.1000/xyz123）。', 'INVALID_CUSTOM')
      const rawUrl = cleanText(data.url)
      const url = rawUrl ? safeHttpUrl(rawUrl) : ''
      if (rawUrl && !url) throw new StoreError('原始链接格式无效，仅支持 http/https 链接。', 'INVALID_CUSTOM')
      const journal = cleanText(data.journal).slice(0, 300)
      const researchValue = cleanText(data.researchValue).slice(0, 1000)
      if (doi) {
        const existing = [...lib.existing, ...lib.rag, ...state.customPapers].find((p) => normalizeDoi(p.doi) && normalizeDoi(p.doi) === doi)
        if (existing) throw new StoreError(`该 DOI 已存在于文献 ${existing.id}，请直接选择已有文献，无需重复录入。`, 'DUPLICATE_CUSTOM')
      }
      const nTitle = normTitle(title)
      if (nTitle) {
        const sameTitle = [...state.customPapers].find((p) => normTitle(p.title) === nTitle && (!parsedYear || !parseYear(p.year) || Math.abs(parseYear(p.year) - parsedYear) <= 1))
        if (sameTitle) throw new StoreError(`已有题名相同的自定义文献 ${sameTitle.id}，请直接选择。`, 'DUPLICATE_CUSTOM')
      }
      const id = `C${String(state.nextCustomNumber || 1).padStart(3, '0')}`
      state.nextCustomNumber = (state.nextCustomNumber || 1) + 1
      const paper = {
        id,
        pool: 'custom',
        title,
        authors,
        year: parsedYear ? String(parsedYear) : '',
        journal,
        venue: journal,
        doi,
        url: url || (doi ? `https://doi.org/${doi}` : ''),
        abstract: '',
        snippet: '',
        language: detectLanguage(title),
        citedBy: '',
        citationCount: '',
        source: '手动录入',
        direction: '',
        inRag: false,
        ragId: '',
        researchValue,
        evidenceNote: '用户手动录入的题录信息，未核验原文。',
        evidenceLevel: '只有题录，待核验',
        createdAt: new Date().toISOString(),
      }
      state.customPapers.push(paper)
      if (select && !state.seeds.includes(id)) state.seeds.push(id)
      return { paper }
    })
  }

  async saveSeedSet(name, ids) {
    return this.mutate((state, lib) => {
      const label = cleanText(name).slice(0, 80)
      if (!label) throw new StoreError('请输入种子组合名称。', 'INVALID_SEED_SET')
      if (!Array.isArray(ids) || !ids.length) throw new StoreError('当前没有已选种子论文，无法保存组合。', 'INVALID_SEED_SET')
      const paperIds = []
      for (const raw of ids) {
        const id = normalizePaperId(raw)
        if (!getPaperById(lib, state, id)) throw new StoreError(`找不到文献编号：${id}。`, 'UNKNOWN_PAPER')
        if (!paperIds.includes(id)) paperIds.push(id)
      }
      const set = { id: `S-${randomUUID().slice(0, 8)}`, name: label, paperIds, createdAt: new Date().toISOString() }
      state.savedSeedSets.push(set)
      if (state.savedSeedSets.length > 50) state.savedSeedSets.splice(0, state.savedSeedSets.length - 50)
      return { seedSet: set }
    })
  }

  async deleteSeedSet(id) {
    return this.mutate((state) => {
      const index = state.savedSeedSets.findIndex((s) => s.id === id)
      if (index < 0) throw new StoreError('找不到要删除的种子组合。', 'NOT_FOUND')
      state.savedSeedSets.splice(index, 1)
      return { removed: id }
    })
  }

  async restoreExamples() {
    return this.mutate((state, lib) => {
      if (!lib.defaultSeedIds?.length) throw new StoreError('资料库中缺少 R12 / R13 示例种子元数据。', 'NO_EXAMPLES')
      state.seeds = [...lib.defaultSeedIds]
      return { seeds: state.seeds }
    })
  }

  async commitBatch({ preview, filename, format, fileHash }) {
    return this.mutate((state) => {
      const baseBatchCount = preview?.baseBatchCount
      const baseNextRr = preview?.baseNextRrNumber
      if (baseBatchCount !== state.batches.length || baseNextRr !== state.nextRrNumber) {
        throw new StoreError('导入库已在预览后发生变化（已有新批次提交），请重新选择文件预览。', 'PREVIEW_STALE')
      }
      const duplicate = state.batches.find((b) => b.fileHash && b.fileHash === fileHash)
      if (duplicate) throw new StoreError(`同一文件已于 ${duplicate.importedAt} 作为批次 ${duplicate.batchId} 导入（${duplicate.filename}），已阻止重复导入。`, 'DUPLICATE_FILE')
      if (!preview || !Array.isArray(preview.rows) || preview.rows.length > MAX_IMPORT_RECORDS) throw new StoreError('预览数据无效或过大，请重新解析文件。', 'INVALID_PREVIEW')
      const batchId = `B${String(state.nextBatchNumber || 1).padStart(4, '0')}`
      state.nextBatchNumber = (state.nextBatchNumber || 1) + 1
      let nextRr = state.nextRrNumber || 1
      const rows = preview.rows.map((row) => {
        const copy = structuredClone(row)
        if (copy.status === 'new') {
          copy.paperId = `RR${String(nextRr).padStart(3, '0')}`
          nextRr += 1
        } else {
          copy.paperId = ''
        }
        copy.flags = copy.flags || {
          selectedForAi: false,
          readRecommended: false,
          ragCandidate: false,
          ragReason: '',
          evidenceLevel: copy.abstract ? '根据摘要初步判断' : '只有题录，待核验',
        }
        return copy
      })
      state.nextRrNumber = nextRr
      const batch = {
        batchId,
        filename: cleanText(filename).slice(0, 300) || '未命名导入文件',
        format,
        fileHash,
        importedAt: new Date().toISOString(),
        counts: { ...preview.counts },
        rows,
        mapping: preview.mapping || null,
        warnings: preview.warnings || [],
        relations: preview.relations || null,
        rawCount: rows.length,
        demo: Boolean(preview.demo),
      }
      state.batches.push(batch)
      if (state.batches.length > 100) state.batches.splice(0, state.batches.length - 100)
      return { batch }
    })
  }

  async updateRow(batchId, rowKey, patch) {
    return this.mutate((state) => {
      const batch = state.batches.find((b) => b.batchId === batchId)
      if (!batch) throw new StoreError('找不到对应导入批次。', 'NOT_FOUND')
      const row = batch.rows.find((r) => r.rowKey === rowKey)
      if (!row) throw new StoreError('找不到对应文献记录。', 'NOT_FOUND')
      if (!isObject(patch)) throw new StoreError('标记参数无效。', 'INVALID_PATCH')
      const flags = row.flags || (row.flags = {})
      if (typeof patch.selectedForAi === 'boolean') flags.selectedForAi = patch.selectedForAi
      if (typeof patch.readRecommended === 'boolean') flags.readRecommended = patch.readRecommended
      if (typeof patch.ragCandidate === 'boolean') flags.ragCandidate = patch.ragCandidate
      if (patch.ragReason !== undefined) {
        if (typeof patch.ragReason !== 'string') throw new StoreError('推荐理由必须是文本。', 'INVALID_PATCH')
        flags.ragReason = cleanText(patch.ragReason).slice(0, 1500)
      }
      if (patch.evidenceLevel !== undefined) {
        if (!ALLOWED_EVIDENCE_LEVELS.includes(patch.evidenceLevel)) throw new StoreError('证据等级不在允许范围内。', 'INVALID_PATCH')
        flags.evidenceLevel = patch.evidenceLevel
      }
      return { batchId, rowKey, flags }
    })
  }

  async removeBatch(batchId) {
    return this.mutate((state) => {
      const index = state.batches.findIndex((b) => b.batchId === batchId)
      if (index < 0) throw new StoreError('找不到要移除的导入批次。', 'NOT_FOUND')
      state.batches.splice(index, 1)
      // nextRrNumber 不回退，避免 RR 编号被重新分配给其他文章
      return { removedBatchId: batchId }
    })
  }

  async clearImports() {
    return this.mutate((state) => {
      const removed = state.batches.length
      state.batches = []
      return { removedBatches: removed }
    })
  }

  async restoreSession(seeds) {
    return this.mutate((state, lib) => {
      const ids = []
      for (const raw of seeds || []) {
        const id = normalizePaperId(raw)
        if (id && getPaperById(lib, state, id) && !ids.includes(id)) ids.push(id)
      }
      state.seeds = ids.length ? ids : [...(lib.defaultSeedIds || [])]
      return { seeds: state.seeds }
    })
  }

  async resetDemo() {
    return this.mutate((state, lib) => {
      state.seeds = [...(lib.defaultSeedIds || [])]
      state.batches = []
      state.analysisRecords = []
      // 保留自定义文献与保存的种子组合；仅重置演示流程状态
      return { reset: 'demo' }
    })
  }

  async clearAllPluginData() {
    return this.mutate((state, lib) => {
      const fresh = createInitialState(lib)
      for (const key of Object.keys(state)) delete state[key]
      Object.assign(state, fresh)
      return { reset: 'all' }
    })
  }

  async logAnalysis(record) {
    return this.mutate((state) => {
      const item = {
        id: `A-${randomUUID().slice(0, 8)}`,
        createdAt: new Date().toISOString(),
        mode: cleanText(record.mode) || 'clipboard',
        paperKeys: Array.isArray(record.paperKeys) ? record.paperKeys.map(cleanText).slice(0, 100) : [],
        paperIds: Array.isArray(record.paperIds) ? record.paperIds.map(cleanText).slice(0, 100) : [],
        prompt: cleanText(record.prompt).slice(0, 30000),
        selectedCount: Number.isInteger(record.selectedCount) ? record.selectedCount : 0,
      }
      state.analysisRecords.push(item)
      if (state.analysisRecords.length > 50) state.analysisRecords.splice(0, state.analysisRecords.length - 50)
      return { analysisRecord: item }
    })
  }

  async importRawRecordsForTest() {
    // 仅测试辅助：不直接写入，测试通过 commitBatch 完成持久化。
    return { ready: true }
  }
}
