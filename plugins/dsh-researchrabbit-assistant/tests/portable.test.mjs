import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import { DEFAULT_DATA_ROOT, loadLibrary, loadLibrarySync } from '../lib/library.js'
import { buildExport } from '../lib/export.js'
import { createInitialState, PluginStore } from '../lib/store.js'
import { ResearchRabbitService } from '../lib/service.js'

test('示例库加载、导出报告按实际数量显示，不泄露本机目录', async t => {
  const config = { dataRoot: DEFAULT_DATA_ROOT }
  const library = await loadLibrary(config)
  assert.equal(library.demo, true)
  assert.deepEqual(library.counts, loadLibrarySync(config).counts)
  assert.equal(library.counts.existing, 4)
  assert.equal(library.counts.rag, 2)
  assert.equal(library.counts.ragChunks, 0)
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'rr-import-'))
  t.after(() => fs.rm(root, { recursive: true, force: true }))
  const store = new PluginStore(root).bindLibrary(library)
  const service = new ResearchRabbitService({ library, store })
  const fixture = buildExport({ kind: 'local_demo_fixture', format: 'csv', state: createInitialState(library), library })
  const preview = await service.previewImport({ filename: fixture.filename, format: 'csv', text: fixture.content })
  await service.commitImport({ previewId: preview.previewId })
  const output = buildExport({ kind: 'stats_report', format: 'md', state: await store.read(), library })
  assert.match(output.content, /不修改 4 篇候选文献主表/)
  assert.ok(!output.content.includes(library.dataRoot))
})

test('路径含空格和中文，换库后同编号不同 DOI 不沿用旧注释', async t => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), '新 资料库-'))
  t.after(() => fs.rm(root, { recursive: true, force: true }))
  const config = { dataRoot: root }
  assert.throws(() => loadLibrarySync(config), /无法读取/)
  await fs.copyFile(path.join(DEFAULT_DATA_ROOT, 'papers_unique.csv'), path.join(root, 'papers_unique.csv'))
  const registry = { papers: { R12: { paper_id: 'R12', title: 'Different document', doi: '10.5555/test-other' } } }
  await fs.writeFile(path.join(root, 'registry.json'), JSON.stringify(registry))
  const library = await loadLibrary(config)
  assert.equal(library.demo, false)
  const store = new PluginStore(root).bindLibrary(library)
  const service = new ResearchRabbitService({ library, store })
  assert.equal(service.serializePaper(library.rag[0], createInitialState(library)).researchValue, '')
  assert.deepEqual((await service.getStatePayload()).researchContext.seedResearchValues, {})
})
