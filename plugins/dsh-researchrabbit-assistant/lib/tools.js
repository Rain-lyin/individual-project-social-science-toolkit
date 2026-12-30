// 6 个 dsh Host 模型工具：只读插件持久化状态与固定白名单研究资料。
// dsh 0.3.0rc2 要求 ctx.tools.register 的每个工具都声明 output: { schema, render }。

import {
  renderSeeds,
  renderStats,
  renderCandidates,
  renderDetails,
  renderDedup,
  renderResearchContext,
} from './service.js'

const simpleObjectSchema = { type: 'object', additionalProperties: true }

function tool(name, description, parameters, run, render) {
  return {
    name,
    description,
    parameters,
    output: {
      schema: simpleObjectSchema,
      render,
    },
    async execute(args) {
      return run(args || {})
    },
  }
}

export function buildResearchRabbitTools(service) {
  return [
    tool(
      'rr_get_seeds',
      '读取用户当前在 ResearchRabbit 文献发现助手（dsh-researchrabbit-assistant）中已选择的种子论文，返回真实题录、R12/R13 的研究价值（如有依据）、是否已进入 RAG 与证据等级。当用户问“我选了哪些种子论文/查看当前种子/当前种子文献”时调用；不访问任意本地文件。',
      { type: 'object', properties: {}, additionalProperties: false },
      () => service.getSeedsPayload(),
      renderSeeds,
    ),
    tool(
      'rr_get_library_stats',
      '读取 ResearchRabbit 文献发现助手的真实文献库与导入统计：已有候选文献、RAG 登记数与片段数、已选种子数、本次导入、文件内部重复、已有文献、疑似重复、新增候选数量及核对式。尚未导入时导入相关统计为 null（界面显示“—”）。当用户问文献库规模、最新导入统计或去重数量时调用。',
      { type: 'object', properties: {}, additionalProperties: false },
      () => service.getStatsPayload(),
      renderStats,
    ),
    tool(
      'rr_get_candidates',
      '读取用户通过 ResearchRabbit 导出文件（或本地测试夹具）导入到插件中的候选文献元数据、去重状态、RAG 标记与人工标记。默认只返回用户已导入的记录，不会返回全部文献；默认不分析任何论文，只有用户明确要求或已勾选时才分析。可用 ids 精确读取提示词中的引用编号（如 RR001、B0001:r3）；或用 status（new/existing/suspected/internal_duplicate）筛选。',
      {
        type: 'object',
        properties: {
          ids: {
            type: 'array',
            items: { type: 'string' },
            description: '要精确读取的引用编号列表（如 ["RR001","RR002"] 或 ["B0001:r5"]），最多 100 个。',
          },
          status: {
            type: 'string',
            enum: ['all', 'new', 'existing', 'suspected', 'internal_duplicate'],
            description: '按去重分类筛选；不传时返回所有非“文件内部重复”行。',
          },
          batchId: { type: 'string', description: '可选：只读取某批次，如 B0001。' },
          search: { type: 'string', description: '可选：按标题/作者/DOI/摘要等文本子串筛选。' },
          selectedForAi: { type: 'boolean', description: '可选：仅返回在界面中勾选为 AI 分析对象的文献。' },
          marked: { type: 'string', enum: ['read', 'rag'], description: '可选：仅返回已标记“推荐精读”（read）或“RAG候选”（rag）的文献。' },
          limit: { type: 'integer', description: '最多返回条数，1–200，默认 50。' },
          includeAbstract: { type: 'boolean', description: '是否包含摘要，默认 true；设为 false 可只读题录。' },
        },
        additionalProperties: false,
      },
      (args) => service.getCandidatesPayload(args),
      renderCandidates,
    ),
    tool(
      'rr_get_paper_details',
      '读取单篇文献的详细真实元数据。id 可以是当前种子编号（R12/R13）、已有文献编号（如 P0001/P0202）、RAG 编号（R04）、自定义编号（C001）、插件新候选编号（RR001）或导入行引用（B0001:r3）。仅可读取插件管理的资料库与已导入批次，不能读取任意系统文件。',
      {
        type: 'object',
        properties: {
          id: { type: 'string', description: '文献编号或导入行引用，例如 "R12"、"RR001"、"B0001:r3"。' },
        },
        required: ['id'],
        additionalProperties: false,
      },
      (args) => service.getPaperDetailsPayload(args),
      renderDetails,
    ),
    tool(
      'rr_get_dedup_results',
      '读取某次导入批次的去重结果与统计口径：本次导入 N = 文件内部重复 X + 已有文献 Y + 疑似重复 Z + 新增候选 M；已进入 RAG 为独立标记，不重复计数。可按 status 筛选或读取指定 batchId；不传 batchId 时读取最新批次。',
      {
        type: 'object',
        properties: {
          batchId: { type: 'string', description: '可选：批次编号，如 B0001；缺省为最新批次。' },
          status: { type: 'string', enum: ['all', 'new', 'existing', 'suspected', 'internal_duplicate'], description: '按状态筛选，缺省返回全部行。' },
          limit: { type: 'integer', description: '最多返回行数，1–500，默认 200。' },
          includeInternal: { type: 'boolean', description: '是否包含文件内部重复行，默认 true。' },
          includeAbstract: { type: 'boolean', description: '是否包含摘要，默认 false。' },
        },
        additionalProperties: false,
      },
      (args) => service.getDedupPayload(args),
      renderDedup,
    ),
    tool(
      'rr_get_research_context',
      '读取当前研究主题上下文：题目、Q1/Q2、Y1/Y2/Y3 三种消费升级指标、Y3 基准口径、Q2 四格归类、研究方向 A1–A5 与 B1–B4、证据等级与真实性规则、待探索问题。做相关性分析或判断消费升级测度口径时先调用；这些是研究设计上下文，不是文献发现结论。',
      { type: 'object', properties: {}, additionalProperties: false },
      () => service.getResearchContextPayload(),
      renderResearchContext,
    ),
  ]
}
