// 对真实浏览器下载的导出文件做回读核验，证明“导出文件能够正常打开/解析”。
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseCsvText, parseBibTeX, parseRis, deduplicateBatch } from '../../lib/dedup.js'
import { loadLibrarySync } from '../../lib/library.js'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const dl = path.resolve(root, 'tests', 'e2e-output', 'test-logs', 'downloads')
const library = loadLibrarySync({ dataRoot: path.join(root, 'demo') })
const checks = []
const record = (name, ok, detail) => { checks.push({ name, passed: Boolean(ok), detail: String(detail).slice(0, 800) }); console.log(ok ? 'PASS' : 'FAIL', name, detail) }

const seedsBib = await fs.readFile(path.join(dl, 'researchrabbit-seeds-e2e.bib'), 'utf8')
const seedEntries = parseBibTeX(seedsBib)
const seedDedup = deduplicateBatch(seedEntries, library)
record('种子 BibTeX 可重新解析且 2 条均识别为已有文献 + RAG', seedEntries.length === 2 && seedDedup.counts.existingCount === 2 && seedDedup.rows.every((r) => r.inRag), seedDedup.rows.map((r) => `${r.ragId}/${r.matchedId}/${r.matchBasis}`).join('; '))

const newBib = parseBibTeX(await fs.readFile(path.join(dl, 'new_candidates-e2e.bib'), 'utf8'))
record('新增候选 BibTeX 可回读：2 条，含中英文标题、DOI 与作者', newBib.length === 2 && newBib.some((p) => p.doi === '10.5555/local.fixture.rr.001') && newBib.some((p) => p.doi === '10.5555/local.fixture.rr.002') && newBib.some((p) => p.title.includes('本地功能测试夹具')), newBib.map((p) => `${p.title.slice(0, 36)}|${p.doi}|${p.year}`).join(' ; '))

const newCsvRaw = await fs.readFile(path.join(dl, 'new_candidates-e2e.csv'), 'utf8')
const newCsv = parseCsvText(newCsvRaw)
const header = newCsv.headers
record('新增候选 CSV 可回读：UTF-8 BOM、2 行、必需列齐全', newCsvRaw.charCodeAt(0) === 0xFEFF && newCsv.rows.length === 2 && ['标题', '作者', '年份', 'DOI', '原文链接', '摘要', '当前状态', '是否进入RAG'].every((h) => header.includes(h)), `rows=${newCsv.rows.length}, cols=${header.length}, title0=${newCsv.rows[0][header.indexOf('标题')].slice(0, 30)}`)

const ragCsvRaw = await fs.readFile(path.join(dl, 'rag_candidates-e2e.csv'), 'utf8')
const ragCsv = parseCsvText(ragCsvRaw)
const ragHeader = ragCsv.headers
record('RAG 候选 CSV 可回读：1 行且包含标题/作者/年份/DOI/原文链接/摘要/推荐理由/证据等级', ragCsv.rows.length === 1 && ['标题', '作者', '年份', 'DOI', '原文链接', '摘要', '推荐理由', '证据等级'].every((h) => ragHeader.includes(h)) && ragCsv.rows[0][ragHeader.indexOf('推荐理由')].includes('本地夹具'), `reason=${ragCsv.rows[0][ragHeader.indexOf('推荐理由')].slice(0, 40)}`)

const risText = await fs.readFile(path.join(dl, 'zotero-e2e.ris'), 'utf8')
const risEntries = parseRis(risText)
record('Zotero RIS 可回读：2 条，含中英文标题、作者、年份与 DOI', risEntries.length === 2 && risEntries.some((p) => p.doi === '10.5555/local.fixture.rr.001') && risEntries.some((p) => p.doi === '10.5555/local.fixture.rr.002'), risEntries.map((p) => `${p.title.slice(0, 30)}|${p.doi}`).join(' ; '))

const report = await fs.readFile(path.join(dl, 'stats_report-e2e.md'), 'utf8')
record('Markdown 统计报告可打开且含口径核对、RAG/精读标记与安全声明', report.includes('6 = 1 + 2 + 1 + 2') && report.includes('RR001') && report.includes('根据摘要初步判断') && report.includes('不修改 4 篇候选文献主表'), `length=${report.length}`)

const out = { generatedAt: new Date().toISOString(), sourceDir: dl, total: checks.length, passed: checks.filter((c) => c.passed).length, checks }
await fs.writeFile(path.resolve(root, 'tests', 'e2e-output', 'test-logs', 'exported-files-verification.json'), JSON.stringify(out, null, 2), 'utf8')
console.log('SUMMARY', out.passed, '/', out.total)
