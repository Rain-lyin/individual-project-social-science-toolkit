import test, { after } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import fss from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import vm from 'node:vm'
import { fileURLToPath } from 'node:url'
import {
  parseCsvText, suggestFieldMapping, applyFieldMapping, parseBibTeX, parseRis,
  normalizeDoi, normTitle, parseYear, authorCompatible, titleSimilarity,
  deduplicateBatch, detectImportFormat, ImportError, MAX_IMPORT_RECORDS,
} from '../lib/dedup.js'
import { DEFAULT_DATA_ROOT, loadLibrarySync, getPaperById } from '../lib/library.js'
import { PluginStore, resolveStateDir, stateSummary, priorNewEntries } from '../lib/store.js'
import { buildExport, buildSeedsExport, buildBibTeX, buildRis, protectCsvFormula, buildPromptForSelected } from '../lib/export.js'
import { ResearchRabbitService, ServiceError, renderStats } from '../lib/service.js'
import { buildResearchRabbitTools } from '../lib/tools.js'
import { apply as applyHost } from '../lib/index.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const FIXTURES = path.join(__dirname, 'fixtures')
// Preserve the historical scale checks without shipping the private 454-record corpus.
// Only the four demo citations are bibliographic data. The filler rows and counts are synthetic.
const testRoot = await fs.mkdtemp(path.join(os.tmpdir(), 'rr-scale-'))
after(() => fs.rm(testRoot, { recursive: true, force: true }))
const registry = JSON.parse(await fs.readFile(path.join(DEFAULT_DATA_ROOT, 'registry.json'), 'utf8'))
let csv = (await fs.readFile(path.join(DEFAULT_DATA_ROOT, 'papers_unique.csv'), 'utf8')).trimEnd()
csv = csv.replace(/^paper_id,.*$/m, line => line + ',in_review_pool')
for (let i = 1; i <= 450; i++) {
  const id = 'R' + (1000 + i)
  const title = 'Synthetic regression fixture ' + i
  if (i <= 6) registry.papers[id] = { paper_id: id, title, raw_chunks: i === 6 ? 91 : 120 }
  csv += '\n' + ['P' + (1000 + i), title, 'Synthetic', 2000, '', '', i <= 6 ? 'rag_library:' + id : '', i <= 23 ? 'yes' : 'no'].join(',')
}
await fs.writeFile(path.join(testRoot, 'papers_unique.csv'), csv + '\n')
await fs.writeFile(path.join(testRoot, 'registry.json'), JSON.stringify(registry))
await fs.copyFile(path.join(DEFAULT_DATA_ROOT, 'seeds.bib'), path.join(testRoot, 'seeds.bib'))
const library = loadLibrarySync({ dataRoot: testRoot })

async function tempDir(prefix = 'rr-test-') {
  return fs.mkdtemp(path.join(testRoot, prefix))
}

async function makeService() {
  const dir = await tempDir()
  const store = new PluginStore(dir).bindLibrary(library)
  const service = new ResearchRabbitService({ store, library })
  return { service, store, dir }
}

test('模拟规模资料库只读加载：454 篇候选、RAG 8 篇/691 片段、R12/R13 默认种子', () => {
  assert.equal(library.counts.existing, 454)
  assert.equal(library.counts.rag, 8)
  assert.equal(library.counts.ragChunks, 691)
  assert.equal(library.counts.reviewPool, 23)
  assert.deepEqual(library.defaultSeedIds, ['R12', 'R13'])
  assert.ok(library.sources.every((s) => s.readOnly === true))
  assert.equal(library.sources.find((s) => s.key === 'papersCsv').records, 454)
  assert.equal(library.sources.find((s) => s.key === 'ragRegistry').records, 8)
  const r12 = library.rag.find((p) => p.id === 'R12')
  const r13 = library.rag.find((p) => p.id === 'R13')
  assert.match(r12.title, /Digital economy and consumption upgrading/i)
  assert.equal(r12.doi, '10.1007/s10644-023-09571-z')
  assert.match(r12.researchValue, /居住支出归入生存型消费/)
  assert.equal(r13.doi, '10.3390/su15108041')
  assert.match(r13.researchValue, /剔除居住消费/)
  assert.ok(r12.inRag && r13.inRag)
  assert.equal(library.existing.filter((p) => p.inRag).length, 8)
  assert.equal(library.existing.find((p) => p.id === 'P0202').ragId, 'R12')
  assert.equal(library.existing.find((p) => p.id === 'P0040').ragId, 'R13')
})

test('CSV 解析：BOM、逗号、双引号、多行摘要与中英文表头映射', () => {
  const csv = '\uFEFF标题,作者,年份,DOI,摘要,期刊\r\n' +
    '"居民收入, 消费升级与 ""引号"" 测试",张三; 李四,2024,https://doi.org/10.5555/TEST.001,"第一行摘要\r\n第二行, 含逗号与 ""引号""",测试期刊\r\n' +
    '"English Title, With Comma",Alice; Bob,2023,10.5555/test.002,"Multi-line\nabstract",Test Journal\r\n'
  const parsed = parseCsvText(csv)
  assert.deepEqual(parsed.headers, ['标题', '作者', '年份', 'DOI', '摘要', '期刊'])
  assert.equal(parsed.rows.length, 2)
  assert.equal(parsed.rows[0][0], '居民收入, 消费升级与 "引号" 测试')
  assert.match(parsed.rows[0][4], /第二行, 含逗号与 "引号"/)
  const mapping = suggestFieldMapping(parsed.headers)
  assert.equal(mapping.title, '标题')
  assert.equal(mapping.abstract, '摘要')
  assert.equal(mapping.journal, '期刊')
  const records = applyFieldMapping(parsed.headers, parsed.rows, mapping)
  assert.equal(records[0].title, '居民收入, 消费升级与 "引号" 测试')
  assert.equal(normalizeDoi(records[0].doi), '10.5555/test.001')
  assert.equal(records[0].year, '2024')
  assert.match(records[0].abstract, /\n/)
})

test('CSV 异常输入：未闭合引号与空文件给出明确错误', () => {
  assert.throws(() => parseCsvText('title,doi\n"unclosed,10.1/x\n'), /双引号/)
  assert.throws(() => parseCsvText('  \n '), /为空/)
  assert.throws(() => parseCsvText('title\n'), /没有数据行/)
})

test('BibTeX 解析：真实 R12/R13 种子与带中文/特殊字符的测试夹具', async () => {
  const realBib = fss.readFileSync(path.join(testRoot, 'seeds.bib'), 'utf8')
  const real = parseBibTeX(realBib)
  assert.equal(real.length, 2)
  assert.equal(real[0].doi, '10.1007/s10644-023-09571-z')
  assert.equal(real[1].doi, '10.3390/su15108041')
  assert.equal(real[1].journal, 'Sustainability')
  assert.match(real[0].authors, /Guo, Dong; Li, Lin; Qiao, Lu; Qi, Fengyu/)

  const fixture = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_rr_import.bib'), 'utf8')
  const parsed = parseBibTeX(fixture)
  assert.equal(parsed.length, 2)
  assert.equal(parsed[0].title, '【本地功能测试夹具】居民收入、消费结构升级与 Aging 研究')
  assert.equal(parsed[0].journal, '本地功能测试期刊（非真实）')
  assert.match(parsed[0].abstract, /双引号 "quote", 与 & 符号, 以及 100% 测试/)
  assert.match(parsed[1].title, /Income & Consumption Upgrading Test Record/)
  assert.match(parsed[1].abstract, /multiline text\. Second line of the synthetic abstract\./)
  assert.equal(parsed[1].authors, 'Fixture, Alice; Example, Bob')
  assert.equal(normalizeDoi(parsed[0].doi), '10.5555/local.fixture.bib.zh')
  assert.equal(detectImportFormat(fixture, 'x.bib'), 'bibtex')
})

test('BibTeX 导出：种子 R12/R13 有效、可重新导入、英文题名与 DOI 保持', async () => {
  const state = { seeds: ['R12', 'R13'], customPapers: [] }
  const exported = buildSeedsExport(state, library)
  assert.match(exported.filename, /^researchrabbit-seeds-\d{8}\.bib$/)
  assert.match(exported.content, /@article\{R12Guo2023,/)
  assert.match(exported.content, /@article\{R13Chen2023,/)
  assert.match(exported.content, /doi = \{10\.1007\/s10644-023-09571-z\}/)
  assert.match(exported.content, /author = \{Guo, Dong and Li, Lin and Qiao, Lu and Qi, Fengyu\}/)
  const reimported = parseBibTeX(exported.content)
  assert.equal(reimported.length, 2)
  assert.equal(reimported[0].doi, '10.1007/s10644-023-09571-z')
  assert.equal(normalizeDoi(reimported[1].doi), '10.3390/su15108041')
  assert.equal(normTitle(reimported[1].title), normTitle(getPaperById(library, state, 'R13').title))
  assert.equal(reimported[0].year, '2023')
  assert.match(reimported[0].journal, /Economic Change and Restructuring/)
  // 导出再用本插件规则去重应识别为已有文献 + RAG
  const dedup = deduplicateBatch(reimported, library)
  assert.equal(dedup.counts.existingCount, 2)
  assert.equal(dedup.counts.newCount, 0)
  assert.ok(dedup.rows.every((r) => r.inRag && r.status === 'existing'))

  const special = buildBibTeX([{ id: 'T1', title: '收入 & 消费_升级 100% {测试}', authors: '测试作者甲; 测试作者乙', journal: '测试期刊', year: '2026', doi: '10.5555/abc_def' }])
  const back = parseBibTeX(special)
  assert.equal(back[0].title, '收入 & 消费_升级 100% 测试')
  assert.equal(back[0].authors, '测试作者甲; 测试作者乙')
  // 作者不兼容时应拒绝按题名合并
  assert.equal(authorCompatible('Guo, Dong', 'Guo, Xiaoming'), false)
  assert.equal(authorCompatible('D Guo', 'Dong Guo'), true)
  assert.equal(authorCompatible('J. Smith', 'John Smith'), true)
})

test('RIS 解析与导出：多记录、多行摘要、中文题名与可重新导入', async () => {
  const fixture = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_rr_import.ris'), 'utf8')
  assert.equal(detectImportFormat(fixture, 'x.ris'), 'ris')
  const parsed = parseRis(fixture)
  assert.equal(parsed.length, 2)
  assert.equal(parsed[0].title, '【本地功能测试夹具】居民收入与消费结构升级 RIS 记录')
  assert.equal(parsed[0].year, '2026')
  assert.equal(parsed[0].doi, '10.5555/local.fixture.ris.zh')
  assert.match(parsed[0].abstract, /多行摘要拼合。.*第二行/)
  assert.equal(parsed[1].authors, 'Fixture, Alice; Example, Bob')
  const exported = buildRis([{ id: 'RR001', title: parsed[0].title, authors: parsed[0].authors, year: parsed[0].year, journal: parsed[0].journal, doi: parsed[0].doi, abstract: parsed[0].abstract, url: parsed[0].url }])
  assert.match(exported, /TY  - JOUR/)
  assert.match(exported, /ER  - /)
  const back = parseRis(exported)
  assert.equal(back.length, 1)
  assert.equal(back[0].title, parsed[0].title)
  assert.equal(back[0].doi, parsed[0].doi)
  assert.equal(back[0].year, '2026')
})

test('规范化规则：DOI、题名、年份、题名相似度与 arXiv', () => {
  assert.equal(normalizeDoi(' https://doi.org/10.1000/ABC.123. '), '10.1000/abc.123')
  assert.equal(normalizeDoi('doi: 10.1000/abc'), '10.1000/abc')
  assert.equal(normalizeDoi('not-a-doi'), '')
  assert.equal(normTitle('From “Aging Constraint” to {Silver} Dividend！'), normTitle('from aging constraint to silver dividend'))
  assert.equal(parseYear('Published 2023-05'), 2023)
  assert.equal(parseYear('n.d.'), null)
  const a = normTitle('Digital economy and consumption upgrading: scale effect or structure effect?')
  const b = normTitle('Digital economy and consumption upgrading: scale effect or structure effect')
  assert.equal(titleSimilarity(a, b), 1)
  const c = normTitle('Digital economy and consumption upgrading: scale effect or structure effects?')
  assert.ok(titleSimilarity(a, c) >= 0.92)
})

test('本地演示 CSV 夹具：内层去重 + 454/RAG 匹配 + DOI 冲突 + 中英文新增', async () => {
  const csv = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'), 'utf8')
  assert.match(csv, /LOCAL_FUNCTIONAL_TEST_FIXTURE/)
  const parsed = parseCsvText(csv)
  const mapping = suggestFieldMapping(parsed.headers)
  assert.equal(mapping.title, 'title')
  assert.equal(mapping.abstract, 'abstract')
  assert.equal(mapping.citation_count, 'citation_count')
  const records = applyFieldMapping(parsed.headers, parsed.rows, mapping)
  const result = deduplicateBatch(records, library)
  assert.equal(result.counts.rawCount, 6)
  assert.equal(result.counts.internalDuplicateCount, 1)
  assert.equal(result.counts.existingCount, 2)
  assert.equal(result.counts.suspectedCount, 1)
  assert.equal(result.counts.newCount, 2)
  assert.equal(result.counts.internalDuplicateCount + result.counts.existingCount + result.counts.suspectedCount + result.counts.newCount, result.counts.rawCount)
  const byRow = Object.fromEntries(result.rows.map((r) => [r.sourceRow, r]))
  assert.equal(byRow[1].status, 'existing')
  assert.equal(byRow[1].matchedId, 'P0001')
  assert.equal(byRow[1].matchBasis, 'doi')
  assert.equal(byRow[2].status, 'internal_duplicate')
  assert.equal(byRow[2].duplicateOfRow, 1)
  assert.equal(byRow[3].status, 'existing')
  assert.equal(byRow[3].inRag, true)
  assert.equal(byRow[3].ragId, 'R13')
  assert.equal(byRow[3].matchBasis, 'exact_title')
  assert.equal(byRow[4].status, 'suspected')
  assert.equal(byRow[4].matchBasis, 'exact_title_doi_conflict')
  assert.notEqual(byRow[4].status, 'existing')
  assert.equal(byRow[4].matchedId, 'P0002')
  assert.equal(byRow[4].matchedId, 'P0002')
  assert.equal(byRow[5].status, 'new')
  assert.equal(byRow[5].matchBasis, '')
  assert.equal(byRow[6].status, 'new')
  assert.match(byRow[6].title, /本地功能测试夹具/)
  assert.equal(byRow[6].language, 'zh')
  assert.equal(byRow[6].flags.evidenceLevel, '根据摘要初步判断')
})

test('DOI 冲突不自动合并；题名近似标记疑似；同一论文不同版本保留关系', () => {
  const records = [
    { title: 'A Study of Income and Consumption Structure Upgrading', authors: 'Smith, John', year: '2024', doi: '10.5555/a' },
    { title: 'A Study of Income and Consumption Structure Upgrading', authors: 'Smith, John', year: '2024', doi: '10.5555/b' },
    { title: 'A Study of Income and Consumption Structure Upgrading', authors: 'Smith, John', year: '2024', doi: '10.5555/a' },
  ]
  const r = deduplicateBatch(records, { existing: [], rag: [] })
  assert.equal(r.rows[0].status, 'suspected')
  assert.equal(r.rows[1].status, 'suspected')
  assert.equal(r.rows[2].status, 'internal_duplicate')
  assert.equal(r.counts.rawCount, 3)
  assert.equal(r.counts.internalDuplicateCount, 1)
  assert.equal(r.counts.newCount, 0)
  assert.equal(r.counts.suspectedCount, 2)
  // 同题名、不同 DOI 的干净独立文献（不涉及库）各自仍为不同行，未被合并
  assert.equal(r.rows.filter((x) => x.status !== 'internal_duplicate').length, 2)

  const version = deduplicateBatch([
    { title: 'Structural Transformation and Long Run Consumption Growth', authors: 'Lee, Ann', year: '2019', doi: '' },
    { title: 'Structural Transformation and Long Run Consumption Growth', authors: 'Lee, Ann', year: '2023', doi: '' },
  ], { existing: [], rag: [] })
  assert.equal(version.counts.internalDuplicateCount, 0)
  assert.equal(version.counts.newCount, 2)
  assert.ok(version.rows.every((x) => /可能版本/.test(x.versionNote)))
  assert.equal(version.relations.versionRelations.length, 1)

  const near = deduplicateBatch([{
    title: 'Digital Economy and Consumption Upgrading: Scale Effect or Structure Effect?',
    authors: 'Guo, Dong', year: '2023', doi: '',
  }], { existing: library.existing, rag: [] })
  // 去掉 DOI 后仍通过规范化题名识别为已有文献（R12 在 454 中）
  assert.equal(near.rows[0].status, 'existing')
  assert.equal(near.rows[0].matchedId, 'P0202')

  const nearTypo = deduplicateBatch([{
    title: 'Digital Economy and Consumption Upgrading: Scale Effects or Structure Effects?',
    authors: 'Guo, Dong', year: '2023', doi: '10.9999/unrelated-doi',
  }], { existing: library.existing, rag: [] })
  // DOI 不同且题名近似：不自动合并，应标记疑似重复（DOI 冲突）
  assert.equal(nearTypo.rows[0].status, 'suspected')
  assert.equal(nearTypo.rows[0].matchBasis, 'near_title_doi_conflict')

  const nearNoDoi = deduplicateBatch([{
    title: 'Digital Economy and Consumption Upgrading: Scale Effects or Structure Effects?',
    authors: 'Guo, Dong', year: '2023', doi: '',
  }], { existing: library.existing, rag: [] })
  assert.equal(nearNoDoi.rows[0].status, 'suspected')
  assert.equal(nearNoDoi.rows[0].matchBasis, 'near_title_high_similarity')
})

test('预览与服务层：真实 R12/R13 BibTeX 识别、文件内去重与重复文件阻止', async () => {
  const { service } = await makeService()
  const realBib = fss.readFileSync(path.join(testRoot, 'seeds.bib'), 'utf8')
  const preview = await service.previewImport({ filename: 'ResearchRabbit-R12-R13.bib', format: 'auto', text: realBib })
  assert.equal(preview.format, 'bibtex')
  assert.equal(preview.counts.rawCount, 2)
  assert.equal(preview.counts.existingCount, 2)
  assert.equal(preview.canCommit, true)
  assert.deepEqual(preview.rows.map((r) => r.ragId), ['R12', 'R13'])
  const committed = await service.commitImport({ previewId: preview.previewId })
  assert.equal(committed.batch.batchId, 'B0001')
  assert.equal(committed.batch.counts.newCount, 0)
  const second = await service.previewImport({ filename: 'ResearchRabbit-R12-R13.bib', format: 'auto', text: realBib })
  assert.equal(second.canCommit, false)
  assert.equal(second.duplicateFile.batchId, 'B0001')
  await assert.rejects(() => service.commitImport({ previewId: second.previewId }), /不能重复提交/)
})

test('导入预览与提交：本地演示 CSV、新编号 RR001/RR002、标记与持久化、重启后保留', async () => {
  const dir = await tempDir()
  const store = new PluginStore(dir).bindLibrary(library)
  const service = new ResearchRabbitService({ store, library })
  const csv = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'), 'utf8')
  const preview = await service.previewImport({ filename: 'LOCAL_TEST_ONLY_researchrabbit_demo.csv', format: 'csv', text: csv })
  assert.equal(preview.needsMapping, false)
  assert.equal(preview.canCommit, true)
  assert.equal(preview.counts.rawCount, 6)
  const res = await service.commitImport({ previewId: preview.previewId })
  const state = res.state
  assert.equal(res.batch.batchId, 'B0001')
  const newRows = res.batch.rows.filter((r) => r.status === 'new')
  assert.deepEqual(newRows.map((r) => r.paperId), ['RR001', 'RR002'])
  assert.equal(res.summary.importCount, 6)
  assert.equal(res.summary.newCount, 2)
  assert.equal(res.summary.duplicateCount, 3)
  assert.equal(res.summary.pendingReviewCount, 1)
  assert.equal(store && state.seeds.length, 2)

  // 人工标记与证据等级
  const rr1 = newRows[0]
  const updated = await service.dispatchAction('updateRow', { batchId: 'B0001', rowKey: rr1.rowKey, patch: { readRecommended: true, ragCandidate: true, ragReason: '摘要提到教育文化娱乐支出占比（测试理由）', evidenceLevel: '根据摘要初步判断', selectedForAi: true } })
  assert.equal(updated.state.batches[0].rows.find((r) => r.paperId === 'RR001').flags.ragCandidate, true)

  // 新插件实例（模拟重启）读取同一 state 目录
  const store2 = new PluginStore(dir).bindLibrary(library)
  const service2 = new ResearchRabbitService({ store: store2, library })
  const reloaded = await service2.getStatePayload()
  assert.equal(reloaded.summary.newCount, 2)
  assert.equal(reloaded.state.seeds.length, 2)
  const rr1re = reloaded.state.batches[0].rows.find((r) => r.paperId === 'RR001')
  assert.equal(rr1re.flags.ragCandidate, true)
  assert.equal(rr1re.flags.ragReason, '摘要提到教育文化娱乐支出占比（测试理由）')

  // 第二批次（BibTeX 测试夹具）新增 2 篇，RR 编号连续为 RR003/RR004
  const bib = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_rr_import.bib'), 'utf8')
  const p2 = await service2.previewImport({ filename: 'LOCAL_TEST_ONLY_rr_import.bib', format: 'bibtex', text: bib })
  assert.equal(p2.counts.newCount, 2)
  const c2 = await service2.commitImport({ previewId: p2.previewId })
  assert.deepEqual(c2.batch.rows.map((r) => r.paperId), ['RR003', 'RR004'])
  assert.equal(c2.state.batches.length, 2)

  // 第三批次：同一批新文献再次导入，应识别为与本插件此前导入候选重复，不新增 RR
  const p3 = await service2.previewImport({ filename: 'again.bib', format: 'bibtex', text: bib })
  assert.equal(p3.counts.newCount, 0)
  assert.equal(p3.counts.existingCount, 2)
  assert.ok(p3.rows.every((r) => r.matchPool === 'plugin' && r.matchedId.startsWith('RR')))

  // 删除批次不清空种子，编号不回退
  const removed = await service2.dispatchAction('removeBatch', { batchId: 'B0002' })
  assert.equal(removed.state.batches.length, 1)
  assert.equal(removed.state.nextRrNumber, 5)
})

test('手动种子、自定义文献校验、组合保存与恢复示例', async () => {
  const { service, store } = await makeService()
  const initial = await service.getStatePayload()
  assert.deepEqual(initial.state.seeds, ['R12', 'R13'])
  await service.dispatchAction('setSeeds', { ids: ['P0001', 'R12'] })
  assert.deepEqual((await service.getStatePayload()).state.seeds, ['P0001', 'R12'])
  await assert.rejects(() => service.dispatchAction('setSeeds', { ids: ['NOT_EXIST'] }), /找不到文献编号/)
  const saved = await service.dispatchAction('saveSeedSet', { name: '课堂演示组', ids: ['P0001', 'R12'] })
  assert.equal(saved.state.savedSeedSets.length, 1)
  const set = saved.state.savedSeedSets[0]
  await service.dispatchAction('restoreExamples', {})
  assert.deepEqual((await service.getStatePayload()).state.seeds, ['R12', 'R13'])
  await service.dispatchAction('setSeeds', { ids: set.paperIds })
  assert.deepEqual((await service.getStatePayload()).state.seeds, ['P0001', 'R12'])

  const added = await service.dispatchAction('addCustom', { paper: { title: '本地功能测试夹具：自定义录入条目（非真实文献）', authors: '测试作者', year: '2026', doi: '10.5555/local.fixture.custom.1', journal: '本地测试', url: 'https://example.invalid/custom' }, select: true })
  assert.equal(added.paper.id, 'C001')
  assert.ok(added.state.seeds.includes('C001'))
  assert.equal(getPaperById(library, added.state, 'C001').evidenceLevel, '只有题录，待核验')
  await assert.rejects(() => service.dispatchAction('addCustom', { paper: { title: '重复 DOI', doi: '10.5555/local.fixture.custom.1' } }), /DOI 已存在/)
  await assert.rejects(() => service.dispatchAction('addCustom', { paper: { title: '坏 DOI', doi: 'not-a-doi' } }), /DOI 格式无效/)
  await assert.rejects(() => service.dispatchAction('addCustom', { paper: { title: '' } }), /标题不能为空/)

  // 重置演示状态：清空批次/分析记录并恢复示例种子，但保留自定义文献与组合
  await service.dispatchAction('resetDemo', {})
  const afterDemo = await service.getStatePayload()
  assert.deepEqual(afterDemo.state.seeds, ['R12', 'R13'])
  assert.equal(afterDemo.state.customPapers.length, 1)
  assert.equal(afterDemo.state.savedSeedSets.length, 1)
  assert.equal(afterDemo.state.batches.length, 0)

  await service.dispatchAction('clearAllData', {})
  const cleared = await service.getStatePayload()
  assert.equal(cleared.state.customPapers.length, 0)
  assert.equal(cleared.state.savedSeedSets.length, 0)
  assert.deepEqual(cleared.state.seeds, ['R12', 'R13'])
  assert.equal(cleared.state.nextRrNumber, 1)
})

test('CSV 字段映射：缺少标题时返回映射界面；手动映射可重新解析', async () => {
  const { service } = await makeService()
  const csv = 'PaperName,Writer,PubYear,Identifier,Summary\n"LOCAL TEST FIXTURE: Mapped CSV Record","Fixture, Alice",2026,10.5555/local.fixture.mapped,LOCAL_FUNCTIONAL_TEST_FIXTURE\n'
  const first = await service.previewImport({ filename: 'mapped.csv', format: 'csv', text: csv })
  assert.equal(first.needsMapping, true)
  assert.ok(first.headers.includes('PaperName'))
  assert.equal(first.mapping.title, '')
  const mapped = await service.previewImport({ filename: 'mapped.csv', format: 'csv', text: csv, mapping: { title: 'PaperName', authors: 'Writer', year: 'PubYear', doi: 'Identifier', abstract: 'Summary' } })
  assert.equal(mapped.needsMapping, false)
  assert.equal(mapped.counts.rawCount, 1)
  assert.equal(mapped.counts.newCount, 1)
  assert.equal(mapped.rows[0].title, 'LOCAL TEST FIXTURE: Mapped CSV Record')
  assert.equal(mapped.rows[0].doi, '10.5555/local.fixture.mapped')
})

test('导出：CSV 公式注入防护、Markdown、BibTeX/RIS、RAG 候选字段、统计报告与备份', async () => {
  assert.equal(protectCsvFormula('=HYPERLINK("http://evil","x")'), '\'=HYPERLINK("http://evil","x")')
  assert.equal(protectCsvFormula('+cmd'), '\'+cmd')
  assert.equal(protectCsvFormula('-1+1'), '\'-1+1')
  assert.equal(protectCsvFormula('@SUM(A1:A2)'), '\'@SUM(A1:A2)')
  assert.equal(protectCsvFormula('\t=1'), '\'\t=1')
  assert.equal(protectCsvFormula('normal title'), 'normal title')

  const { service } = await makeService()
  const csv = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'), 'utf8')
  const preview = await service.previewImport({ filename: 'LOCAL_TEST_ONLY_researchrabbit_demo.csv', format: 'csv', text: csv })
  const committed = await service.commitImport({ previewId: preview.previewId })
  const rr1 = committed.batch.rows.find((r) => r.paperId === 'RR001')
  const rr2 = committed.batch.rows.find((r) => r.paperId === 'RR002')
  await service.dispatchAction('updateRow', { batchId: 'B0001', rowKey: rr1.rowKey, patch: { readRecommended: true, ragCandidate: true, ragReason: '=SUM(恶意公式测试)', evidenceLevel: '根据摘要初步判断', selectedForAi: true } })
  await service.dispatchAction('updateRow', { batchId: 'B0001', rowKey: rr2.rowKey, patch: { selectedForAi: true } })
  const state = (await service.getStatePayload()).state

  const allCsv = buildExport({ kind: 'all_imported', format: 'csv', state, library })
  assert.ok(allCsv.content.startsWith('\uFEFF'))
  assert.match(allCsv.content, /RR001/)
  assert.match(allCsv.content, /本地功能测试夹具/)
  assert.ok(allCsv.count === 5) // 6 rows - 1 internal duplicate
  const newCsv = buildExport({ kind: 'new_candidates', format: 'csv', state, library })
  assert.equal(newCsv.count, 2)
  const suspectedCsv = buildExport({ kind: 'suspected', format: 'csv', state, library })
  assert.equal(suspectedCsv.count, 1)
  assert.match(suspectedCsv.content, /DOI 冲突/)
  await assert.rejects(async () => buildExport({ kind: 'suspected', format: 'bibtex', state, library }), /不支持 BibTeX\/RIS/)
  const ragCsv = buildExport({ kind: 'rag_candidates', format: 'csv', state, library })
  assert.equal(ragCsv.count, 1)
  const headerLine = ragCsv.content.replace(/^\uFEFF/, '').split(/\r?\n/)[0]
  for (const col of ['标题', '作者', '年份', 'DOI', '原文链接', '摘要', '推荐理由', '证据等级']) assert.ok(headerLine.includes(col), `缺少 RAG 列 ${col}`)
  // 推荐理由以 = 开头，CSV 导出必须前置单引号，不能成为公式
  assert.match(ragCsv.content, /'=SUM\(恶意公式测试\)/)
  const ragMd = buildExport({ kind: 'rag_candidates', format: 'md', state, library })
  assert.match(ragMd.content, /不直接修改现有 RAG 向量数据库/)
  assert.match(ragMd.content, /推荐理由：=SUM\(恶意公式测试\)/)

  const newBib = buildExport({ kind: 'new_candidates', format: 'bibtex', state, library })
  const parsedBib = parseBibTeX(newBib.content)
  assert.equal(parsedBib.length, 2)
  assert.deepEqual(parsedBib.map((p) => p.doi).sort(), ['10.5555/local.fixture.rr.001', '10.5555/local.fixture.rr.002'])
  const zoteroRis = buildExport({ kind: 'zotero', format: 'ris', state, library })
  const parsedRis = parseRis(zoteroRis.content)
  assert.equal(parsedRis.length, 2)
  assert.equal(parsedRis.length, 2)
  const zoteroBib = buildExport({ kind: 'zotero', format: 'bibtex', state, library })
  assert.equal(parseBibTeX(zoteroBib.content).length, 2)

  const report = buildExport({ kind: 'stats_report', format: 'md', state, library })
  assert.match(report.content, /6 = 1 \+ 2 \+ 1 \+ 2/)
  assert.match(report.content, /研究时间：|生成时间/)
  assert.match(report.content, /不修改 454 篇候选文献主表/)
  const allMd = buildExport({ kind: 'all_imported', format: 'md', state, library })
  assert.match(allMd.content, /RR001/)
  const backup = buildExport({ kind: 'state_backup', format: 'json', state, library })
  assert.equal(JSON.parse(backup.content).state.batches.length, 1)
  const localFixture = buildExport({ kind: 'local_demo_fixture', format: 'csv', state: { batches: [] }, library })
  assert.match(localFixture.content, /LOCAL_FUNCTIONAL_TEST_FIXTURE/)
  assert.ok(localFixture.filename.startsWith('LOCAL_TEST_ONLY_'))
  await assert.rejects(async () => buildExport({ kind: 'read_first', format: 'csv', state: { ...state, batches: [] }, library }), /尚未标记推荐精读/)
  await assert.rejects(async () => buildExport({ kind: 'rag_candidates', format: 'csv', state: { ...state, batches: [] }, library }), /尚未标记 RAG 候选/)
})

test('AI 提示词：只包含用户勾选文献、包含真实元数据与工具调用要求，未选时不生成', async () => {
  const { service } = await makeService()
  const csv = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'), 'utf8')
  const preview = await service.previewImport({ filename: 'LOCAL_TEST_ONLY_researchrabbit_demo.csv', format: 'csv', text: csv })
  const committed = await service.commitImport({ previewId: preview.previewId })
  const state0 = (await service.getStatePayload()).state
  await assert.rejects(async () => buildPromptForSelected(state0, library), /尚未勾选任何文献/)
  const rr1 = committed.batch.rows.find((r) => r.paperId === 'RR001')
  await service.dispatchAction('updateRow', { batchId: 'B0001', rowKey: rr1.rowKey, patch: { selectedForAi: true } })
  const res = await service.dispatchAction('buildPrompt', {})
  const p = res.promptPayload
  assert.equal(p.selectedCount, 1)
  assert.deepEqual(p.refs, ['RR001'])
  assert.match(p.prompt, /RR001/)
  assert.match(p.prompt, /LOCAL TEST FIXTURE: Income and consumption structure upgrading/)
  assert.match(p.prompt, /rr_get_candidates/)
  assert.match(p.prompt, /rr_get_paper_details/)
  assert.match(p.prompt, /根据摘要初步判断/)
  assert.match(p.prompt, /不得根据论文题目编造研究结论/)
  assert.doesNotMatch(p.prompt, /RR002/)
  assert.doesNotMatch(p.prompt, /P0001/) // 未选中的已有文献不进入分析对象
  assert.equal(p.basis.length, 1)
  assert.equal(p.basis[0].hasAbstract, true)
  assert.equal(res.state.analysisRecords.length, 1)
  assert.equal(res.state.analysisRecords[0].selectedCount, 1)
  assert.equal(res.state.analysisRecords[0].mode, 'clipboard')
})

test('Host 工具：6 个 rr_* 工具注册执行、真实元数据、RAG 状态与范围限制', async () => {
  const { service } = await makeService()
  const tools = buildResearchRabbitTools(service)
  assert.deepEqual(tools.map((t) => t.name), ['rr_get_seeds', 'rr_get_library_stats', 'rr_get_candidates', 'rr_get_paper_details', 'rr_get_dedup_results', 'rr_get_research_context'])
  for (const t of tools) {
    assert.equal(t.output.schema.type, 'object')
    assert.equal(typeof t.output.render, 'function')
    assert.equal(typeof t.execute, 'function')
  }
  const seeds = await tools[0].execute({})
  assert.equal(seeds.count, 2)
  assert.equal(seeds.seeds[0].id, 'R12')
  assert.match(seeds.seeds[0].researchValue, /居住支出/)
  const seedsText = tools[0].output.render({}, seeds)
  assert.equal(seedsText[0].type, 'text')
  assert.match(seedsText[0].text, /R12/)
  const stats = await tools[1].execute({})
  assert.equal(stats.library.existingCount, 454)
  assert.equal(stats.ragCount, 8)
  assert.equal(stats.ragChunks, 691)
  assert.equal(stats.importCount, null)
  assert.match(renderStats({}, stats)[0].text, /尚未导入/)
  const ctx = await tools[5].execute({})
  assert.equal(ctx.topic, '居民收入与消费结构升级')
  assert.equal(ctx.indicators.length, 3)
  assert.ok(ctx.directionsA.some((d) => d.code === 'A1'))
  assert.ok(ctx.directionsB.some((d) => d.code === 'B1'))
  assert.match(ctx.q2, /医疗保健和居住支出/)

  const r12 = await tools[3].execute({ id: 'R12' })
  assert.equal(r12.source, 'rag_registry')
  assert.equal(r12.inRag, true)
  assert.match(r12.researchValue, /生存型消费/)
  assert.match(r12.evidenceNote, /p\.4722/)
  const p1 = await tools[3].execute({ id: 'P0001' })
  assert.equal(p1.source, 'existing_library')
  assert.equal(p1.doi, '10.1038/s41598-026-46808-z')
  await assert.rejects(() => tools[3].execute({ id: 'NOT-EXIST' }), /找不到文献编号/)
  // 路径样式输入不会被当作文件读取
  await assert.rejects(() => tools[3].execute({ id: 'C:/Windows/win.ini' }), /找不到文献编号/)

  const csv = await fs.readFile(path.join(FIXTURES, 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'), 'utf8')
  const preview = await service.previewImport({ filename: 'LOCAL_TEST_ONLY_researchrabbit_demo.csv', format: 'csv', text: csv })
  const committed = await service.commitImport({ previewId: preview.previewId })
  const rr1 = committed.batch.rows.find((r) => r.paperId === 'RR001')
  await service.dispatchAction('updateRow', { batchId: 'B0001', rowKey: rr1.rowKey, patch: { selectedForAi: true, ragCandidate: true, ragReason: '测试理由', evidenceLevel: '根据摘要初步判断' } })
  const cands = await tools[2].execute({ ids: ['RR001'] })
  assert.equal(cands.total, 1)
  assert.equal(cands.candidates[0].paperId, 'RR001')
  assert.equal(cands.candidates[0].status, 'new')
  assert.equal(cands.candidates[0].flags.ragCandidate, true)
  assert.match(cands.candidates[0].abstract, /LOCAL_FUNCTIONAL_TEST_FIXTURE/)
  assert.match(tools[2].output.render({}, cands)[0].text, /RR001/)
  const selected = await tools[2].execute({ selectedForAi: true })
  assert.equal(selected.total, 1)
  const dedup = await tools[4].execute({ batchId: 'B0001', includeAbstract: true })
  assert.equal(dedup.equation, '6 = 1 + 2 + 1 + 2')
  assert.equal(dedup.rows.length, 6)
  assert.equal(dedup.rows.find((r) => r.paperId === 'RR001').flags.selectedForAi, true)
  const detail = await tools[3].execute({ id: 'RR001' })
  assert.equal(detail.source, 'imported')
  assert.equal(detail.paperId, 'RR001')
  const unknown = await tools[2].execute({ ids: ['ZZZ'] })
  assert.deepEqual(unknown.notFound, ['ZZZ'])
})

test('Host apply：注册 6 个工具与 4 条 HTTP 路由；同源/请求头校验；工具可真实调用', async () => {
  const dir = await tempDir()
  const oldStateDir = process.env.RESEARCHRABBIT_STATE_DIR
  process.env.RESEARCHRABBIT_STATE_DIR = dir
  const registeredTools = []
  const routes = new Map()
  const injections = []
  const effects = []
  const ctx = {
    tools: { register(def) { registeredTools.push(def); return () => {} } },
    inject(services, cb) {
      injections.push(services)
      cb({
        connection: { fetch: { register(route) { routes.set(route.path, route); return () => routes.delete(route.path) } } },
        effect(fn) { effects.push(fn) },
      })
    },
    effect(fn) { effects.push(fn) },
    on() {},
  }
  try {
    applyHost(ctx, { dataRoot: testRoot })
    assert.deepEqual(registeredTools.map((t) => t.name), ['rr_get_seeds', 'rr_get_library_stats', 'rr_get_candidates', 'rr_get_paper_details', 'rr_get_dedup_results', 'rr_get_research_context'])
    assert.deepEqual([...routes.keys()].sort(), ['/api/researchrabbit/action', '/api/researchrabbit/health', '/api/researchrabbit/library', '/api/researchrabbit/state'])
    const healthHandler = routes.get('/api/researchrabbit/health').fetch
    const healthReq = new Request('http://127.0.0.1:3199/api/researchrabbit/health', { headers: { host: '127.0.0.1:3199', 'sec-fetch-site': 'same-origin' } })
    const health = await (await healthHandler(healthReq)).json()
    assert.equal(health.ok, true)
    assert.equal(health.value.library.existingCount, 454)
    assert.equal(health.value.tools.length, 6)
    const libRes = await (await routes.get('/api/researchrabbit/library').fetch(new Request('http://127.0.0.1:3199/api/researchrabbit/library', { headers: { host: '127.0.0.1:3199' } }))).json()
    assert.equal(libRes.value.existing.length, 454)
    assert.equal(libRes.value.rag.length, 8)
    // 跨站请求被拒绝
    const bad = await routes.get('/api/researchrabbit/state').fetch(new Request('http://127.0.0.1:3199/api/researchrabbit/state', { headers: { host: '127.0.0.1:3199', origin: 'https://evil.example', 'sec-fetch-site': 'cross-site' } }))
    assert.equal(bad.status, 403)
    // action 缺少标识被拒绝
    const actionHandler = routes.get('/api/researchrabbit/action').fetch
    const noHeader = await actionHandler(new Request('http://127.0.0.1:3199/api/researchrabbit/action', { method: 'POST', headers: { host: '127.0.0.1:3199', 'content-type': 'application/json' }, body: JSON.stringify({ action: 'setSeeds', payload: { ids: ['R12'] } }) }))
    assert.equal(noHeader.status, 403)
    const okAction = await actionHandler(new Request('http://127.0.0.1:3199/api/researchrabbit/action', { method: 'POST', headers: { host: '127.0.0.1:3199', 'content-type': 'application/json', 'x-dsh-researchrabbit': '1' }, body: JSON.stringify({ action: 'setSeeds', payload: { ids: ['R12'] } }) }))
    const okJson = await okAction.json()
    assert.equal(okJson.ok, true)
    assert.deepEqual(okJson.value.state.seeds, ['R12'])
    const badAction = await actionHandler(new Request('http://127.0.0.1:3199/api/researchrabbit/action', { method: 'POST', headers: { host: '127.0.0.1:3199', 'content-type': 'application/json', 'x-dsh-researchrabbit': '1' }, body: JSON.stringify({ action: 'noSuchAction', payload: {} }) }))
    assert.equal(badAction.status, 400)
    // 工具 execute 读取同一 state
    const seeds = await registeredTools[0].execute({})
    assert.equal(seeds.count, 1)
    assert.equal(seeds.seeds[0].id, 'R12')
  } finally {
    for (const fn of effects.reverse()) { try { fn() } catch { /* ignore */ } }
    if (oldStateDir === undefined) delete process.env.RESEARCHRABBIT_STATE_DIR
    else process.env.RESEARCHRABBIT_STATE_DIR = oldStateDir
  }
})

test('Client-UI bundle：ModuleLoader 契约、React 注入、main 与 sidebar.panellist 槽位注册', async () => {
  const source = await fs.readFile(path.join(__dirname, '..', 'lib', 'client.js'), 'utf8')
  let loaded = null
  const fakeReact = { createElement() {}, useState() {}, useEffect() {}, useRef() {}, useMemo() {} }
  const sandbox = { window: { __ModuleLoader__: { load(def) { loaded = def } } }, document: {}, console }
  vm.runInNewContext(source, sandbox, { filename: 'client.js' })
  assert.ok(loaded)
  assert.equal(loaded.id, 'dsh-researchrabbit-assistant')
  assert.equal(typeof loaded.factory, 'function')
  const plugin = loaded.factory((name) => { assert.equal(name, 'react'); return fakeReact })
  assert.ok(plugin.inject.includes('slots'))
  assert.equal(typeof plugin.apply, 'function')
  const slots = []
  const ctx = { slots: { inject(name, fn) { slots.push({ name, reg: fn() }) }, register(config, component) { return { config, component } } } }
  plugin.apply(ctx)
  assert.deepEqual(slots.map((s) => s.name), ['main', 'sidebar.panellist'])
  const main = slots[0].reg
  assert.equal(main.config.name, 'main')
  assert.equal(main.config.key, 'dsh-researchrabbit-assistant')
  assert.equal(main.config.inject().workbench, true)
  assert.equal(typeof main.component, 'function')
  const sidebar = slots[1].reg
  assert.equal(sidebar.config.name, 'sidebar.panellist')
  assert.equal(sidebar.config.id, 'dsh-researchrabbit-assistant')
  assert.equal(sidebar.config.label(), '文献发现')
  assert.equal(typeof sidebar.component, 'function')
})
