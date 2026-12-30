// Host 工具直调记录（非真实模型会话）：使用内置演示资料库 + 临时插件状态 + 本地功能测试夹具。
// 目的：为“6 个 rr_* 工具可执行、返回真实文献元数据”留下脱敏证据；真实 dsh 对话模型调用另见验收报告说明。
import fs from 'node:fs/promises'
import fss from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { loadLibrarySync } from '../../lib/library.js'
import { PluginStore } from '../../lib/store.js'
import { ResearchRabbitService } from '../../lib/service.js'
import { buildResearchRabbitTools } from '../../lib/tools.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const root = path.resolve(__dirname, '..', '..')
const evidence = path.resolve(root, 'tests', 'e2e-output')
const outDir = path.join(evidence, 'tool-call-records')
await fs.mkdir(outDir, { recursive: true })
const library = loadLibrarySync({ dataRoot: path.join(root, 'demo') })
const tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'rr-tool-record-'))
const store = new PluginStore(tmp).bindLibrary(library)
const service = new ResearchRabbitService({ store, library })

// 用本地功能测试夹具建立一个临时批次，仅用于演示工具读取“已导入候选”的能力
const csv = await fs.readFile(path.join(root, 'tests', 'fixtures', 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'), 'utf8')
const preview = await service.previewImport({ filename: 'LOCAL_TEST_ONLY_researchrabbit_demo.csv', format: 'csv', text: csv })
const committed = await service.commitImport({ previewId: preview.previewId })
const rr1 = committed.batch.rows.find((r) => r.paperId === 'RR001')
await service.dispatchAction('updateRow', { batchId: 'B0001', rowKey: rr1.rowKey, patch: { selectedForAi: true, readRecommended: true, ragCandidate: true, ragReason: '本地功能测试夹具：摘要含教育与居住归类测试关键词（非真实推荐）', evidenceLevel: '根据摘要初步判断' } })

const tools = buildResearchRabbitTools(service)
const calls = [
  { tool: 'rr_get_seeds', args: {}, case: '读取当前种子论文' },
  { tool: 'rr_get_library_stats', args: {}, case: '读取文献库与当前批次统计' },
  { tool: 'rr_get_research_context', args: {}, case: '读取研究主题、Q1/Q2、指标口径与真实性规则' },
  { tool: 'rr_get_candidates', args: { ids: ['RR001', 'RR002'] }, case: '按选中编号读取已导入候选元数据' },
  { tool: 'rr_get_dedup_results', args: { batchId: 'B0001', limit: 10 }, case: '读取去重结果与 N=X+Y+Z+M 核对' },
  { tool: 'rr_get_paper_details', args: { id: 'R12' }, case: '读取 R12 真实种子详情与研究价值依据' },
  { tool: 'rr_get_paper_details', args: { id: 'RR001' }, case: '读取本地测试候选 RR001 详情' },
]
const records = []
for (const call of calls) {
  const tool = tools.find((t) => t.name === call.tool)
  if (!tool) throw new Error('missing tool ' + call.tool)
  const started = Date.now()
  try {
    const value = await tool.execute(call.args)
    const rendered = tool.output.render(call.args, value)
    const text = rendered.map((b) => b.text || '').join('\n')
    records.push({
      timestamp: new Date().toISOString(),
      tool: call.tool,
      case: call.case,
      arguments: call.args,
      ok: true,
      durationMs: Date.now() - started,
      resultSummary: summarize(call.tool, value),
      renderedText: text.slice(0, 6000),
      renderedTextTruncated: text.length > 6000,
      renderedLength: text.length,
      outputContract: { type: tool.output.schema.type, additionalProperties: tool.output.schema.additionalProperties, renderBlocks: rendered.map((b) => b.type) },
    })
  } catch (error) {
    records.push({ timestamp: new Date().toISOString(), tool: call.tool, case: call.case, arguments: call.args, ok: false, error: String(error?.message || error).slice(0, 500) })
  }
}
function summarize(tool, v) {
  if (tool === 'rr_get_seeds') return { count: v.count, seeds: v.seeds.map((p) => ({ id: p.id, title: p.title, doi: p.doi, inRag: p.inRag, ragId: p.ragId, hasResearchValue: Boolean(p.researchValue), evidenceLevel: p.evidenceLevel })) }
  if (tool === 'rr_get_library_stats') return { existingCount: v.library.existingCount, ragCount: v.library.ragCount, ragChunks: v.ragChunks, seedCount: v.seedCount, importCount: v.importCount, newCount: v.newCount, duplicateCount: v.duplicateCount, pendingReviewCount: v.pendingReviewCount, batches: v.batches.map((b) => ({ batchId: b.batchId, equation: b.equation })) }
  if (tool === 'rr_get_candidates') return { total: v.total, returned: v.returned, notFound: v.notFound, candidates: v.candidates.map((c) => ({ ref: c.ref, paperId: c.paperId, title: c.title, year: c.year, doi: c.doi, status: c.status, inRag: c.inRag, evidenceLevel: c.evidenceLevel, flags: c.flags, abstractLength: (c.abstract || '').length })) }
  if (tool === 'rr_get_dedup_results') return { batchId: v.batchId, equation: v.equation, counts: v.counts, total: v.total, rows: v.rows.map((r) => ({ ref: r.ref, paperId: r.paperId, title: r.title, status: r.status, matchedId: r.matchedId, matchBasis: r.matchBasis, inRag: r.inRag, ragId: r.ragId })) }
  if (tool === 'rr_get_paper_details') return { source: v.source, id: v.paperId || v.id, title: v.title, doi: v.doi, inRag: v.inRag, ragId: v.ragId, isSeed: v.isSeed, researchValue: v.researchValue || '', evidenceNote: v.evidenceNote || '', evidenceLevel: v.evidenceLevel, note: v.note }
  if (tool === 'rr_get_research_context') return { topic: v.topic, q1: v.q1, q2: v.q2, indicators: v.indicators.map((i) => i.code + ' ' + i.name), y3Baseline: v.y3Baseline, directionsA: v.directionsA.map((d) => d.code), directionsB: v.directionsB.map((d) => d.code), currentSeeds: v.currentSeeds, evidenceRuleCount: (v.evidenceRules || []).length, discoveryQuestions: v.discoveryQuestions }
  return { keys: Object.keys(v || {}) }
}

const payload = {
  generatedAt: new Date().toISOString(),
  category: 'Host 工具直调测试（非真实 dsh 模型会话）',
  disclaimer: '本记录通过 Node 直接调用已注册的 rr_* 工具 execute/render 管线生成，使用内置演示资料库与临时插件状态；用于验证工具实现与真实元数据读取，不冒充真实对话模型的工具调用轨迹。真实 dsh 对话模型调用需要用户登录 dsh 模型或配置 API Key 后完成。',
  library: { existing: library.counts.existing, rag: library.counts.rag, ragChunks: library.counts.ragChunks, defaultSeedIds: library.defaultSeedIds },
  dataSourceNote: '候选 RR001/RR002 来自明确标识的 LOCAL_FUNCTIONAL_TEST_FIXTURE，仅用于测试工具读取已导入候选；不代表 ResearchRabbit 真实推荐。',
  toolNames: tools.map((t) => t.name),
  records,
}
await fs.writeFile(path.join(outDir, 'host-tool-direct-calls.json'), JSON.stringify(payload, null, 2), 'utf8')

const lines = ['# 模型工具调用记录（脱敏）', '', `- 生成时间：${payload.generatedAt}`, `- 类别：${payload.category}`, `- 工具数量：${tools.length}（${tools.map((t) => '`' + t.name + '`').join('、')}）`, '', `> ${payload.disclaimer}`, '', '## 运行环境与真实数据', '', `- 只读资料库：已有候选 ${library.counts.existing} 篇 / RAG ${library.counts.rag} 篇 / ${library.counts.ragChunks} 片段；默认种子 ${library.defaultSeedIds.join('、')}`, '- 临时插件状态：独立临时目录，不修改真实插件状态与任何科研原始数据；候选 RR001/RR002 来自明确标识的本地功能测试夹具。', '', '## 直调记录摘要', '', '| 序号 | 工具 | 场景 | 参数 | 结果 | 耗时 | 摘要 |', '| ---: | --- | --- | --- | --- | ---: | --- |']
records.forEach((r, i) => {
  const summ = r.ok ? JSON.stringify(r.resultSummary).slice(0, 260).replace(/\|/g, '\\|') : r.error
  lines.push(`| ${i + 1} | \`${r.tool}\` | ${r.case} | \`${JSON.stringify(r.arguments)}\` | ${r.ok ? '成功' : '失败'} | ${r.durationMs ?? '—'} ms | ${summ} |`)
})
lines.push('', '## 关键渲染文本（模型可见的 output.render 文本片段）', '')
for (const r of records.filter((x) => x.ok)) {
  lines.push(`### ${r.tool} · ${r.case}`)
  lines.push('')
  lines.push('```text')
  lines.push((r.renderedText || '').split('\n').slice(0, 28).join('\n') + ((r.renderedText || '').split('\n').length > 28 ? '\n…（完整内容见 host-tool-direct-calls.json）' : ''))
  lines.push('```')
  lines.push('')
}
lines.push('## 测试范围', '', '本次为离线工具直调，成功 ' + records.filter(r => r.ok).length + '/' + records.length + '。未验证模型调用和真实平台导出。')
await fs.writeFile(path.join(outDir, '模型工具调用记录（脱敏）.md'), lines.join('\n'), 'utf8')
console.log('records', records.length, 'allOk', records.every((r) => r.ok), 'out', outDir)
for (const r of records) if (!r.ok) console.log('FAILED', r.tool, r.error)

if (records.some(r => !r.ok)) process.exitCode = 1
await fs.rm(tmp, {recursive: true, force: true})
