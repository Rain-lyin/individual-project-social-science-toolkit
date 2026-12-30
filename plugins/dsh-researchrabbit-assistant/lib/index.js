// dsh-researchrabbit-assistant —— Host 半身
// 注册 6 个 rr_* 模型工具，并通过 dsh 0.3.0 的 connection.fetch.register 提供同源 HTTP 路由。
// 个人开发的 ResearchRabbit 辅助工具，通过标准文献文件进行数据交换。
// 不调用 ResearchRabbit 未公开接口，不读取 Cookie/密钥，不访问任意本地路径。

import { loadLibrarySync, SOURCE_SPECS } from './library.js'
import { PluginStore, resolveStateDir } from './store.js'
import { ResearchRabbitService, ROUTE_BASE, ServiceError } from './service.js'
import { buildResearchRabbitTools } from './tools.js'
import { StoreError } from './store.js'

export const name = 'researchrabbit-assistant'
export const inject = ['tools']

const JSON_HEADERS = {
  'content-type': 'application/json; charset=utf-8',
  'cache-control': 'no-store',
  'x-content-type-options': 'nosniff',
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS })
}

function isTrustedSameOrigin(request, url) {
  const origin = request.headers.get('origin')
  const site = request.headers.get('sec-fetch-site')
  const desktop = origin === 'dsh-app://app'
  if (site && !['same-origin', 'none'].includes(site) && !desktop) return false
  if (origin && !desktop) {
    try {
      const source = new URL(origin)
      if (!['http:', 'https:'].includes(source.protocol) || source.host !== (request.headers.get('host') || url.host)) return false
    } catch {
      return false
    }
  }
  return true
}

function errorResponse(error) {
  if (error instanceof ServiceError) {
    return jsonResponse({ ok: false, code: error.code, error: error.message }, error.status)
  }
  if (error instanceof StoreError) {
    const status = error.code === 'NOT_FOUND' ? 404 : error.code === 'DUPLICATE_FILE' || error.code === 'PREVIEW_STALE' ? 409 : 400
    return jsonResponse({ ok: false, code: error.code, error: error.message }, status)
  }
  const message = error instanceof Error ? error.message : String(error)
  return jsonResponse({ ok: false, code: 'INTERNAL_ERROR', error: message.slice(0, 800) }, 500)
}

export function apply(ctx, config = {}) {
  const library = loadLibrarySync(config)
  const base = resolveStateDir(process.env)
  const stateDir = library.demo && !process.env.RESEARCHRABBIT_STATE_DIR ? base + '-demo' : base
  const store = new PluginStore(stateDir)
  const service = new ResearchRabbitService({ store, library, config })
  const disposers = []
  let disposed = false
  let routeHandler = null

  const dispose = () => {
    if (disposed) return
    disposed = true
    for (const fn of disposers.splice(0).reverse()) {
      try {
        const out = fn?.()
        if (out && typeof out.catch === 'function') out.catch(() => {})
      } catch { /* 清理阶段不抛出 */ }
    }
  }

  console.log(`[dsh-researchrabbit-assistant] host plugin loaded! existing=${library.counts.existing}, rag=${library.counts.rag}, ragChunks=${library.counts.ragChunks}, tools=6, stateDir=${stateDir}`)

  try {
    const toolDefinitions = buildResearchRabbitTools(service)
    for (const definition of toolDefinitions) {
      disposers.push(ctx.tools.register(definition))
    }

    routeHandler = async (request) => {
      try {
        const url = new URL(request.url)
        if (!isTrustedSameOrigin(request, url)) {
          return jsonResponse({ ok: false, code: 'FORBIDDEN', error: '请从 DSH 页面同源访问本插件接口。' }, 403)
        }
        const pathname = url.pathname.replace(/\/+$/, '')
        if (pathname === `${ROUTE_BASE}/health`) {
          if (request.method !== 'GET') return jsonResponse({ ok: false, code: 'METHOD_NOT_ALLOWED', error: 'GET only' }, 405)
          return jsonResponse({
            ok: true,
            value: {
              plugin: 'dsh-researchrabbit-assistant',
              version: '1.0.0',
              host: 'dsh-researchrabbit-assistant',
              tools: toolDefinitions.map((t) => t.name),
              library: {
                existingCount: library.counts.existing,
                ragCount: library.counts.rag,
                ragChunks: library.counts.ragChunks,
                defaultSeedIds: library.defaultSeedIds,
                sources: library.sources.map((s) => ({ key: s.key, label: s.label, records: s.records, readOnly: true })),
              },
              disclaimer: '个人开发的ResearchRabbit辅助工具，通过标准文献文件进行数据交换。',
            },
          })
        }
        if (pathname === `${ROUTE_BASE}/state`) {
          if (request.method !== 'GET') return jsonResponse({ ok: false, code: 'METHOD_NOT_ALLOWED', error: 'GET only' }, 405)
          return jsonResponse({ ok: true, value: await service.getStatePayload() })
        }
        if (pathname === `${ROUTE_BASE}/library`) {
          if (request.method !== 'GET') return jsonResponse({ ok: false, code: 'METHOD_NOT_ALLOWED', error: 'GET only' }, 405)
          return jsonResponse({ ok: true, value: service.libraryForClient() })
        }
        if (pathname === `${ROUTE_BASE}/action`) {
          if (request.method !== 'POST') return jsonResponse({ ok: false, code: 'METHOD_NOT_ALLOWED', error: 'POST only' }, 405)
          if (request.headers.get('x-dsh-researchrabbit') !== '1') {
            return jsonResponse({ ok: false, code: 'FORBIDDEN', error: '缺少插件同源请求标识。' }, 403)
          }
          if (!(request.headers.get('content-type') || '').toLowerCase().startsWith('application/json')) {
            return jsonResponse({ ok: false, code: 'UNSUPPORTED_MEDIA_TYPE', error: '请求必须为 application/json。' }, 415)
          }
          const text = await request.text()
          if (Buffer.byteLength(text, 'utf8') > 8 * 1024 * 1024) {
            return jsonResponse({ ok: false, code: 'PAYLOAD_TOO_LARGE', error: '请求体过大（上限 8 MB）。' }, 413)
          }
          let body
          try {
            body = JSON.parse(text || '{}')
          } catch {
            return jsonResponse({ ok: false, code: 'INVALID_JSON', error: '请求 JSON 无法解析。' }, 400)
          }
          if (!body || typeof body !== 'object' || Array.isArray(body)) {
            return jsonResponse({ ok: false, code: 'INVALID_REQUEST', error: '请求结构无效。' }, 400)
          }
          const value = await service.dispatchAction(body.action, body.payload || {})
          return jsonResponse({ ok: true, value })
        }
        return jsonResponse({ ok: false, code: 'NOT_FOUND', error: '接口不存在。' }, 404)
      } catch (error) {
        return errorResponse(error)
      }
    }

    ctx.inject?.(['connection'], (host) => {
      const releaseState = host.connection?.fetch?.register({ path: `${ROUTE_BASE}/state`, methods: ['GET'], requestBody: 'buffered', fetch: routeHandler })
      const releaseLibrary = host.connection?.fetch?.register({ path: `${ROUTE_BASE}/library`, methods: ['GET'], requestBody: 'buffered', fetch: routeHandler })
      const releaseAction = host.connection?.fetch?.register({ path: `${ROUTE_BASE}/action`, methods: ['POST'], requestBody: 'buffered', fetch: routeHandler })
      const releaseHealth = host.connection?.fetch?.register({ path: `${ROUTE_BASE}/health`, methods: ['GET'], requestBody: 'buffered', fetch: routeHandler })
      let routeDisposed = false
      const releaseRoutes = () => {
        if (routeDisposed) return
        routeDisposed = true
        for (const fn of [releaseState, releaseLibrary, releaseAction, releaseHealth]) {
          if (typeof fn === 'function') fn()
        }
      }
      disposers.push(releaseRoutes)
      if (typeof host?.effect === 'function') host.effect(() => releaseRoutes, 'dsh-researchrabbit-assistant: connection routes')
    })

    if (typeof ctx.effect === 'function') ctx.effect(() => dispose, 'dsh-researchrabbit-assistant: lifecycle')
    ctx.on?.('dispose', dispose)
  } catch (error) {
    dispose()
    throw error
  }
}

export { SOURCE_SPECS }
