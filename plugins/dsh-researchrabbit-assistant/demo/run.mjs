// No DSH, account, model or user state required. Uses only bundled metadata.
import assert from 'node:assert/strict'
import { DEFAULT_DATA_ROOT, loadLibrarySync } from '../lib/library.js'
import { parseCsvText, suggestFieldMapping, applyFieldMapping, deduplicateBatch, parseBibTeX } from '../lib/dedup.js'
import { buildExport, buildSeedsExport } from '../lib/export.js'
import { createInitialState } from '../lib/store.js'

const library = loadLibrarySync({ dataRoot: DEFAULT_DATA_ROOT })
const state = createInitialState(library)
const entries = parseBibTeX(buildSeedsExport(state, library).content)
assert.deepEqual(entries.map(row => row.doi), ['10.1007/s10644-023-09571-z', '10.3390/su15108041'])
const demo = buildExport({ kind: 'local_demo_fixture', format: 'csv', state, library })
const parsed = parseCsvText(demo.content)
const records = applyFieldMapping(parsed.headers, parsed.rows, suggestFieldMapping(parsed.headers))
const { rows, counts } = deduplicateBatch(records, library)
const { rawCount, internalDuplicateCount, existingCount, suspectedCount, newCount } = counts
assert.deepEqual([rawCount, internalDuplicateCount, existingCount, suspectedCount, newCount], [6, 1, 2, 1, 2])
console.log('离线示例 · 已回读两篇种子题录。演示数据不代表真实推荐或全文入库。')
console.table(rows.map(row => ({ 行: row.sourceRow, 分类: row.status, 匹配: row.matchedId || '-', 题名: row.title.slice(0, 40) })))
console.log('共 %d 条，文件内重复 %d，库中已有 %d，疑似重复待核 %d，新增候选 %d。', rawCount, internalDuplicateCount, existingCount, suspectedCount, newCount)
