// dsh-researchrabbit-assistant —— 浏览器侧完整工作台
// 挂载契约：window.__ModuleLoader__.load({ id, factory })；React 由 dsh 运行时注入，不打包。
// 个人开发的 ResearchRabbit 辅助工具，通过标准文献文件进行数据交换。
(function () {
  window.__ModuleLoader__.load({
    id: 'dsh-researchrabbit-assistant',
    factory: function (require) {
      const React = require('react')
      const h = React.createElement
      const { useState, useEffect, useRef, useMemo } = React

      const API_BASE = 'api/researchrabbit'
      const APP_ID = 'dsh-researchrabbit-assistant'
      const PAGE_SIZE = 10
      const RESULT_PAGE_SIZE = 12
      const EVIDENCE_LEVELS = ['已有明确证据', '根据摘要初步判断', '只有题录，待核验', '当前材料无法判断']

      // ---------------------------------------------------------------------
      // 基础工具
      // ---------------------------------------------------------------------
      function apiUrl(path) {
        return new URL(API_BASE + '/' + path, document.baseURI).toString()
      }

      async function parseApiResponse(response) {
        let payload = null
        try {
          payload = await response.json()
        } catch {
          payload = null
        }
        if (!response.ok || !payload || payload.ok !== true) {
          const message = payload && payload.error ? payload.error : '插件服务返回异常（HTTP ' + response.status + '）'
          const error = new Error(message)
          error.code = payload && payload.code ? payload.code : 'HTTP_' + response.status
          throw error
        }
        return payload.value
      }

      async function apiGet(path) {
        let response
        try {
          response = await fetch(apiUrl(path), { credentials: 'same-origin', cache: 'no-store' })
        } catch (error) {
          throw new Error('无法连接插件 Host 服务。请确认 dsh 正在运行并已重启加载 dsh-researchrabbit-assistant。')
        }
        return parseApiResponse(response)
      }

      async function apiAction(action, payload) {
        let response
        try {
          response = await fetch(apiUrl('action'), {
            method: 'POST',
            credentials: 'same-origin',
            cache: 'no-store',
            headers: { 'Content-Type': 'application/json', 'X-DSH-ResearchRabbit': '1' },
            body: JSON.stringify({ action: action, payload: payload || {} }),
          })
        } catch (error) {
          throw new Error('无法连接插件 Host 服务。请确认 dsh 正在运行并已重启加载 dsh-researchrabbit-assistant。')
        }
        return parseApiResponse(response)
      }

      async function copyTextToClipboard(text) {
        const value = String(text == null ? '' : text)
        if (!value) throw new Error('没有可复制的内容。')
        try {
          if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
            await navigator.clipboard.writeText(value)
            return true
          }
        } catch {
          // 浏览器可能因权限或非安全上下文拒绝，继续尝试兼容方式
        }
        const ta = document.createElement('textarea')
        ta.value = value
        ta.setAttribute('readonly', '')
        ta.style.position = 'fixed'
        ta.style.left = '-9999px'
        ta.style.top = '0'
        document.body.appendChild(ta)
        ta.select()
        let ok = false
        try {
          ok = document.execCommand('copy')
        } catch {
          ok = false
        }
        document.body.removeChild(ta)
        if (!ok) throw new Error('浏览器未允许写入剪贴板，请手动选中文本后复制。')
        return true
      }

      function downloadTextFile(filename, content, mime) {
        const blob = new Blob([content], { type: mime || 'text/plain;charset=utf-8' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = filename
        a.rel = 'noopener'
        a.style.display = 'none'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        window.setTimeout(function () { URL.revokeObjectURL(url) }, 10000)
      }

      function formatDateTime(iso) {
        if (!iso) return '—'
        const d = new Date(iso)
        if (Number.isNaN(d.getTime())) return String(iso)
        try {
          return d.toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
        } catch {
          return d.toISOString()
        }
      }

      function formatBytes(n) {
        if (!Number.isFinite(Number(n))) return '—'
        const v = Number(n)
        if (v < 1024) return v + ' B'
        if (v < 1024 * 1024) return (v / 1024).toFixed(1) + ' KB'
        return (v / 1024 / 1024).toFixed(2) + ' MB'
      }

      function formatValue(v) {
        return v === null || v === undefined || v === '' ? '—' : String(v)
      }

      function fmtCount(v) {
        return v === null || v === undefined ? '—' : String(v)
      }

      function languageLabel(lang) {
        if (lang === 'zh') return '中文'
        if (lang === 'en') return '英文'
        return lang ? String(lang) : '未标注'
      }

      function statusTone(status) {
        if (status === 'new') return 'accent'
        if (status === 'existing') return 'neutral'
        if (status === 'suspected') return 'warn'
        if (status === 'internal_duplicate') return 'muted'
        return 'neutral'
      }

      function statusLabelOf(status) {
        return { new: '全新候选文献', existing: '已有文献', suspected: '疑似重复', internal_duplicate: '文件内部重复' }[status] || status || '—'
      }

      function rowRefClient(batch, row) {
        return row.paperId || batch.batchId + ':' + row.rowKey
      }

      function doiHref(doi) {
        return doi ? 'https://doi.org/' + encodeURI(doi) : ''
      }

      function directionLabel(direction) {
        const d = String(direction || '').trim()
        if (!d) return '未标注'
        if (d === 'A') return '方向 A（收入角色）'
        if (d === 'B') return '方向 B（消费升级测度）'
        if (d === 'A+B') return '方向 A+B'
        return d
      }

      function fieldPresentText(row) {
        const present = [
          row.title ? '题名' : '',
          row.authors ? '作者' : '',
          row.year ? '年份' : '',
          row.journal ? '期刊' : '',
          row.doi ? 'DOI' : '',
          row.abstract ? '摘要' : '',
          row.url ? '原文链接' : '',
          row.inRag ? 'RAG 已入库全文元数据' : '',
        ].filter(Boolean)
        return present.join('、') || '仅少量题录'
      }

      function uniqueById(list) {
        const seen = new Set()
        const out = []
        for (const item of list) {
          const id = item && (item.id || item.batchId)
          if (!id || seen.has(id)) continue
          seen.add(id)
          out.push(item)
        }
        return out
      }

      // ---------------------------------------------------------------------
      // 样式：使用 dsh 的 dsw 主题变量 + 青绿色强调色，支持明暗主题与缩放
      // ---------------------------------------------------------------------
      const STYLES = `
.rr-root{--rr-accent:#0f766e;--rr-accent-strong:#0b5f59;--rr-accent-soft:rgba(15,118,110,.10);--rr-accent-line:rgba(15,118,110,.35);--rr-warn:#b45309;--rr-warn-soft:rgba(180,83,9,.11);--rr-danger:#b91c1c;--rr-danger-soft:rgba(185,28,28,.09);--rr-ok:#0f766e;--rr-ok-soft:rgba(15,118,110,.10);box-sizing:border-box;height:100%;min-height:560px;overflow:auto;padding:calc(20px + var(--dsh-frame-top-clearance,0px)) 24px 36px max(24px,var(--dsh-frame-leading-clearance,0px));background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-primary);font-family:inherit;font-size:14px;line-height:1.55;}
@media (prefers-color-scheme: dark){.rr-root{--rr-accent:#2dd4bf;--rr-accent-strong:#5eead4;--rr-accent-soft:rgba(45,212,191,.13);--rr-accent-line:rgba(45,212,191,.42);--rr-warn:#fbbf24;--rr-warn-soft:rgba(251,191,36,.12);--rr-danger:#f87171;--rr-danger-soft:rgba(248,113,113,.12);--rr-ok:#2dd4bf;--rr-ok-soft:rgba(45,212,191,.12);}}
.rr-root *{box-sizing:border-box;}
.rr-inner{max-width:1360px;margin:0 auto;display:flex;flex-direction:column;gap:16px;min-width:0;}
.rr-header{display:flex;flex-direction:column;gap:10px;}
.rr-title-row{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;}
.rr-title{font-size:24px;font-weight:720;line-height:1.25;margin:0;letter-spacing:.01em;color:var(--dsw-alias-label-primary);}
.rr-subtitle{margin:5px 0 0;font-size:13px;color:var(--dsw-alias-label-secondary);}
.rr-topic-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px;color:var(--dsw-alias-label-secondary);}
.rr-topic-chip{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:999px;background:var(--rr-accent-soft);color:var(--rr-accent);border:1px solid var(--rr-accent-line);font-weight:650;font-size:12px;}
.rr-disclaimer{display:flex;align-items:flex-start;gap:8px;padding:9px 12px;border-left:3px solid var(--rr-accent);background:var(--rr-accent-soft);border-radius:0 8px 8px 0;font-size:12px;line-height:1.55;color:var(--dsw-alias-label-secondary);}
.rr-disclaimer strong{color:var(--dsw-alias-label-primary);font-weight:650;}
.rr-stats{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;}
.rr-stat{background:var(--dsw-alias-bg-layer-1);border:1px solid var(--dsw-alias-border-l1);border-radius:10px;padding:11px 12px;min-width:0;display:flex;flex-direction:column;gap:3px;}
.rr-stat-label{font-size:12px;color:var(--dsw-alias-label-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.rr-stat-value{font-size:23px;font-weight:700;line-height:1.2;font-variant-numeric:tabular-nums;color:var(--dsw-alias-label-primary);}
.rr-stat-value.is-empty{color:var(--dsw-alias-label-tertiary,var(--dsw-alias-label-secondary));font-size:20px;}
.rr-stat-sub{font-size:11px;color:var(--dsw-alias-label-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.rr-tabs{display:flex;gap:4px;border-bottom:1px solid var(--dsw-alias-border-l1);overflow-x:auto;padding-bottom:0;}
.rr-tab{appearance:none;border:0;border-bottom:2px solid transparent;background:transparent;color:var(--dsw-alias-label-secondary);font:inherit;font-size:13px;font-weight:600;padding:9px 14px;cursor:pointer;white-space:nowrap;border-radius:6px 6px 0 0;}
.rr-tab:hover{color:var(--dsw-alias-label-primary);background:var(--dsw-alias-bg-layer-1);}
.rr-tab.is-active{color:var(--rr-accent);border-bottom-color:var(--rr-accent);background:var(--rr-accent-soft);}
.rr-tab-num{font-variant-numeric:tabular-nums;opacity:.75;margin-right:5px;}
.rr-tab:focus-visible,.rr-btn:focus-visible,.rr-link-btn:focus-visible,.rr-input:focus-visible,.rr-select:focus-visible,.rr-textarea:focus-visible,.rr-checkbox:focus-visible{outline:2px solid var(--rr-accent);outline-offset:1px;}
.rr-card{background:var(--dsw-alias-bg-layer-1);border:1px solid var(--dsw-alias-border-l1);border-radius:12px;padding:15px 16px;min-width:0;}
.rr-card-title{font-size:15px;font-weight:680;margin:0;line-height:1.4;color:var(--dsw-alias-label-primary);}
.rr-card-desc{font-size:12px;line-height:1.55;color:var(--dsw-alias-label-secondary);margin:4px 0 0;}
.rr-card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px;}
.rr-toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;}
.rr-toolbar-grow{flex:1 1 220px;min-width:170px;}
.rr-toolbar > .rr-select{width:auto;flex:0 1 auto;max-width:100%;}
.rr-toolbar > .rr-input{width:auto;flex:1 1 180px;}
.rr-btn{appearance:none;border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);border-radius:8px;padding:7px 12px;font:inherit;font-size:13px;font-weight:560;line-height:1.35;cursor:pointer;white-space:nowrap;display:inline-flex;align-items:center;justify-content:center;gap:6px;transition:border-color .12s ease,background-color .12s ease;}
.rr-btn:hover:not(:disabled){border-color:var(--rr-accent-line);background:var(--rr-accent-soft);}
.rr-btn:disabled{opacity:.48;cursor:not-allowed;}
.rr-btn-primary{border-color:var(--rr-accent);background:var(--rr-accent);color:#fff;font-weight:650;}
.rr-btn-primary:hover:not(:disabled){background:var(--rr-accent-strong);border-color:var(--rr-accent-strong);}
@media (prefers-color-scheme: dark){.rr-btn-primary{color:#062825;}}
.rr-btn-soft{border-color:var(--rr-accent-line);background:var(--rr-accent-soft);color:var(--rr-accent);}
.rr-btn-danger{border-color:var(--rr-danger);color:var(--rr-danger);background:var(--rr-danger-soft);}
.rr-btn-sm{padding:5px 9px;font-size:12px;border-radius:7px;}
.rr-btn-block{width:100%;}
.rr-badge{display:inline-flex;align-items:center;gap:4px;padding:2px 7px;border-radius:5px;font-size:11px;font-weight:600;line-height:1.5;border:1px solid transparent;white-space:nowrap;max-width:100%;}
.rr-badge-neutral{background:var(--dsw-alias-bg-layer-2);border-color:var(--dsw-alias-border-l1);color:var(--dsw-alias-label-secondary);}
.rr-badge-accent{background:var(--rr-accent-soft);border-color:var(--rr-accent-line);color:var(--rr-accent);}
.rr-badge-ok{background:var(--rr-ok-soft);border-color:var(--rr-accent-line);color:var(--rr-ok);}
.rr-badge-warn{background:var(--rr-warn-soft);border-color:rgba(180,83,9,.35);color:var(--rr-warn);}
.rr-badge-muted{background:transparent;border-color:var(--dsw-alias-border-l2);color:var(--dsw-alias-label-tertiary,var(--dsw-alias-label-secondary));}
.rr-input,.rr-select,.rr-textarea{width:100%;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-primary);border:1px solid var(--dsw-alias-border-l1);border-radius:7px;padding:7px 9px;font:inherit;font-size:13px;line-height:1.45;}
.rr-input::placeholder,.rr-textarea::placeholder{color:var(--dsw-alias-label-tertiary,var(--dsw-alias-label-secondary));opacity:.8;}
.rr-textarea{resize:vertical;min-height:84px;}
.rr-select{cursor:pointer;min-width:96px;}
.rr-field{display:flex;flex-direction:column;gap:4px;min-width:0;}
.rr-field-label{font-size:12px;font-weight:600;color:var(--dsw-alias-label-secondary);}
.rr-field-hint{font-size:11px;color:var(--dsw-alias-label-secondary);line-height:1.5;}
.rr-form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 12px;}
.rr-form-grid .rr-span-2{grid-column:1 / -1;}
.rr-muted{color:var(--dsw-alias-label-secondary);font-size:12px;line-height:1.55;}
.rr-small{font-size:11px;color:var(--dsw-alias-label-secondary);line-height:1.5;}
.rr-mono{font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;font-size:12px;word-break:break-all;}
.rr-code{background:var(--dsw-alias-bg-layer-2);border:1px solid var(--dsw-alias-border-l1);border-radius:5px;padding:1px 5px;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px;word-break:break-all;}
.rr-pre{white-space:pre-wrap;word-break:break-word;background:var(--dsw-alias-bg-base);border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:12px;font:12px/1.6 ui-monospace,SFMono-Regular,Consolas,monospace;max-height:48vh;overflow:auto;margin:0;color:var(--dsw-alias-label-primary);}
.rr-subtabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;}
.rr-subtab{appearance:none;border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);border-radius:999px;padding:5px 11px;font:inherit;font-size:12px;font-weight:580;cursor:pointer;}
.rr-subtab:hover{border-color:var(--rr-accent-line);color:var(--dsw-alias-label-primary);}
.rr-subtab.is-active{background:var(--rr-accent-soft);border-color:var(--rr-accent-line);color:var(--rr-accent);font-weight:650;}
.rr-seed-list{display:flex;flex-direction:column;gap:10px;}
.rr-paper-card{border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-base);border-radius:10px;padding:13px 14px;display:flex;flex-direction:column;gap:7px;min-width:0;}
.rr-paper-card.is-selected{border-color:var(--rr-accent-line);background:var(--rr-accent-soft);}
.rr-paper-top{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;}
.rr-paper-badges{display:flex;gap:5px;flex-wrap:wrap;align-items:center;min-width:0;}
.rr-paper-title{font-size:15px;font-weight:650;line-height:1.45;word-break:break-word;overflow-wrap:anywhere;color:var(--dsw-alias-label-primary);}
.rr-paper-meta{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px;color:var(--dsw-alias-label-secondary);line-height:1.55;word-break:break-word;}
.rr-paper-meta strong{font-weight:600;color:var(--dsw-alias-label-primary);}
.rr-links{display:flex;flex-wrap:wrap;gap:5px 12px;font-size:12px;align-items:center;}
.rr-link{color:var(--rr-accent);text-decoration:none;word-break:break-all;}
.rr-link:hover{text-decoration:underline;}
.rr-value-box{border-left:3px solid var(--rr-accent);background:var(--rr-accent-soft);border-radius:0 7px 7px 0;padding:8px 10px;font-size:12px;line-height:1.6;}
.rr-value-box .rr-value-label{font-weight:650;color:var(--rr-accent);margin-right:5px;}
.rr-empty{border:1px dashed var(--dsw-alias-border-l2);border-radius:10px;padding:22px 16px;text-align:center;color:var(--dsw-alias-label-secondary);font-size:13px;line-height:1.65;display:flex;flex-direction:column;gap:8px;align-items:center;}
.rr-pagination{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:10px;font-size:12px;color:var(--dsw-alias-label-secondary);}
.rr-split{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,.95fr);gap:14px;align-items:start;}
.rr-steps{display:flex;flex-direction:column;gap:10px;}
.rr-step{border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-1);border-radius:11px;padding:13px 14px;display:flex;gap:12px;align-items:flex-start;}
.rr-step.is-done{border-color:var(--rr-accent-line);}
.rr-step-num{flex:none;width:28px;height:28px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:12px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);border:1px solid var(--dsw-alias-border-l1);font-variant-numeric:tabular-nums;}
.rr-step.is-done .rr-step-num{background:var(--rr-accent);color:#fff;border-color:var(--rr-accent);}
@media (prefers-color-scheme: dark){.rr-step.is-done .rr-step-num{color:#062825;}}
.rr-step-body{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:6px;}
.rr-step-title{font-weight:670;font-size:14px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;}
.rr-step-desc{font-size:12px;line-height:1.6;color:var(--dsw-alias-label-secondary);}
.rr-ol,.rr-ul{margin:0;padding-left:20px;font-size:13px;line-height:1.75;color:var(--dsw-alias-label-primary);}
.rr-ol li,.rr-ul li{margin:2px 0;}
.rr-terms{width:100%;border-collapse:collapse;font-size:12px;}
.rr-terms td,.rr-terms th{border-bottom:1px solid var(--dsw-alias-border-l1);padding:7px 6px;text-align:left;vertical-align:top;line-height:1.55;}
.rr-terms th{font-weight:650;color:var(--dsw-alias-label-secondary);font-size:11px;white-space:nowrap;}
.rr-table-wrap{border:1px solid var(--dsw-alias-border-l1);border-radius:9px;overflow:auto;max-width:100%;background:var(--dsw-alias-bg-base);}
.rr-table{width:100%;border-collapse:collapse;font-size:12px;min-width:1040px;}
.rr-table.is-preview,.rr-table.is-dedup{table-layout:fixed;min-width:1120px;}
.rr-table.is-preview td:nth-child(3),.rr-table.is-dedup td:nth-child(3){white-space:nowrap;font-variant-numeric:tabular-nums;}
.rr-table.is-preview td:nth-child(4),.rr-table.is-dedup td:nth-child(4){font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11.5px;line-height:1.5;word-break:break-all;overflow-wrap:anywhere;}
.rr-table th{position:sticky;top:0;z-index:1;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);font-size:11px;font-weight:650;text-align:left;padding:8px 8px;border-bottom:1px solid var(--dsw-alias-border-l1);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.rr-table td{padding:8px 8px;border-bottom:1px solid var(--dsw-alias-border-l1);vertical-align:top;line-height:1.55;word-break:break-word;overflow-wrap:anywhere;}
.rr-table tr:last-child td{border-bottom:0;}
.rr-table tr.rr-detail-row td{background:var(--dsw-alias-bg-layer-2);border-bottom:2px solid var(--dsw-alias-border-l2);}
.rr-title-cell{min-width:240px;max-width:480px;display:flex;flex-direction:column;gap:4px;}
.rr-title-cell .rr-title-text{font-weight:560;color:var(--dsw-alias-label-primary);word-break:break-word;overflow-wrap:anywhere;line-height:1.5;}
.rr-title-badges{display:flex;gap:4px;flex-wrap:wrap;}
.rr-detail-panel{display:flex;flex-direction:column;gap:12px;padding:6px 2px 4px;}
.rr-detail-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 16px;font-size:12px;line-height:1.6;}
.rr-detail-grid dt{font-weight:650;color:var(--dsw-alias-label-secondary);font-size:11px;margin:0;}
.rr-detail-grid dd{margin:1px 0 0;word-break:break-word;overflow-wrap:anywhere;}
.rr-abstract{white-space:pre-wrap;word-break:break-word;background:var(--dsw-alias-bg-base);border:1px solid var(--dsw-alias-border-l1);border-radius:7px;padding:9px 10px;font-size:12px;line-height:1.65;}
.rr-flag-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 14px;align-items:start;}
.rr-checkbox-label{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:560;cursor:pointer;user-select:none;}
.rr-checkbox{accent-color:var(--rr-accent);width:15px;height:15px;cursor:pointer;flex:none;}
.rr-flow{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:12px;line-height:1.5;margin:8px 0 2px;}
.rr-flow-item{display:inline-flex;align-items:center;gap:5px;padding:4px 9px;border-radius:7px;border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-base);white-space:nowrap;}
.rr-flow-item strong{font-variant-numeric:tabular-nums;font-size:13px;}
.rr-flow-item.is-new{border-color:var(--rr-accent-line);background:var(--rr-accent-soft);color:var(--rr-accent);}
.rr-flow-item.is-warn{border-color:rgba(180,83,9,.35);background:var(--rr-warn-soft);color:var(--rr-warn);}
.rr-flow-arrow{color:var(--dsw-alias-label-tertiary,var(--dsw-alias-label-secondary));font-size:13px;}
.rr-notice{border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-2);border-radius:8px;padding:9px 11px;font-size:12px;line-height:1.6;color:var(--dsw-alias-label-secondary);}
.rr-notice.is-warn{border-color:rgba(180,83,9,.35);background:var(--rr-warn-soft);color:var(--rr-warn);}
.rr-notice.is-ok{border-color:var(--rr-accent-line);background:var(--rr-accent-soft);color:var(--dsw-alias-label-primary);}
.rr-notice.is-error{border-color:var(--rr-danger);background:var(--rr-danger-soft);color:var(--rr-danger);}
.rr-drop{border:1.5px dashed var(--dsw-alias-border-l2);border-radius:11px;background:var(--dsw-alias-bg-base);padding:18px 16px;display:flex;flex-direction:column;align-items:center;gap:7px;text-align:center;cursor:pointer;transition:border-color .12s ease,background-color .12s ease;}
.rr-drop:hover,.rr-drop.is-drag{border-color:var(--rr-accent);background:var(--rr-accent-soft);}
.rr-drop-title{font-size:14px;font-weight:650;color:var(--dsw-alias-label-primary);}
.rr-drop-desc{font-size:12px;color:var(--dsw-alias-label-secondary);line-height:1.55;}
.rr-file-input{display:none;}
.rr-ai-panel{border:1px solid var(--rr-accent-line);background:var(--rr-accent-soft);border-radius:12px;padding:14px 15px;display:flex;flex-direction:column;gap:10px;}
.rr-ai-title{font-size:15px;font-weight:680;color:var(--dsw-alias-label-primary);display:flex;align-items:center;gap:8px;flex-wrap:wrap;}
.rr-ai-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;}
.rr-export-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;}
.rr-export-card{border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-1);border-radius:11px;padding:14px;display:flex;flex-direction:column;gap:8px;min-width:0;}
.rr-export-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap;}
.rr-export-title{font-size:14px;font-weight:670;line-height:1.4;}
.rr-export-desc{font-size:12px;line-height:1.6;color:var(--dsw-alias-label-secondary);}
.rr-modal-backdrop{position:fixed;inset:0;z-index:1000;background:rgba(0,0,0,.42);display:flex;align-items:center;justify-content:center;padding:18px;}
.rr-modal{background:var(--dsw-alias-bg-layer-1);color:var(--dsw-alias-label-primary);border:1px solid var(--dsw-alias-border-l2);border-radius:13px;box-shadow:0 14px 40px rgba(0,0,0,.24);width:min(920px,96vw);max-height:90vh;display:flex;flex-direction:column;overflow:hidden;}
.rr-modal.is-small{width:min(560px,94vw);}
.rr-modal-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 16px;border-bottom:1px solid var(--dsw-alias-border-l1);}
.rr-modal-title{font-size:15px;font-weight:680;margin:0;line-height:1.45;word-break:break-word;}
.rr-modal-close{appearance:none;border:1px solid transparent;background:transparent;color:var(--dsw-alias-label-secondary);font-size:20px;line-height:1;width:30px;height:30px;border-radius:7px;cursor:pointer;flex:none;}
.rr-modal-close:hover{background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);}
.rr-modal-body{padding:14px 16px;overflow:auto;display:flex;flex-direction:column;gap:10px;min-height:0;}
.rr-modal-foot{padding:11px 16px;border-top:1px solid var(--dsw-alias-border-l1);display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap;background:var(--dsw-alias-bg-layer-2);}
.rr-toast{position:fixed;right:22px;bottom:22px;z-index:1200;max-width:min(520px,90vw);padding:10px 14px;border-radius:9px;border:1px solid var(--dsw-alias-border-l2);background:var(--dsw-alias-bg-layer-1);color:var(--dsw-alias-label-primary);box-shadow:0 8px 26px rgba(0,0,0,.2);font-size:13px;line-height:1.55;display:flex;align-items:flex-start;gap:9px;}
.rr-toast.is-success{border-color:var(--rr-accent-line);}
.rr-toast.is-error{border-color:var(--rr-danger);color:var(--rr-danger);}
.rr-toast-dot{flex:none;width:8px;height:8px;border-radius:50%;margin-top:6px;background:var(--rr-accent);}
.rr-toast.is-error .rr-toast-dot{background:var(--rr-danger);}
.rr-loading{padding:34px 16px;text-align:center;color:var(--dsw-alias-label-secondary);font-size:13px;line-height:1.7;}
.rr-fatal{max-width:680px;margin:40px auto;background:var(--dsw-alias-bg-layer-1);border:1px solid var(--rr-danger);border-radius:12px;padding:20px;display:flex;flex-direction:column;gap:10px;align-items:flex-start;}
.rr-summary-strip{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:12px;color:var(--dsw-alias-label-secondary);}
.rr-divider{height:1px;background:var(--dsw-alias-border-l1);border:0;margin:2px 0;}
.rr-inline-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;}
.rr-kv{display:grid;grid-template-columns:auto minmax(0,1fr);gap:3px 10px;font-size:12px;line-height:1.6;}
.rr-kv dt{color:var(--dsw-alias-label-secondary);font-weight:600;white-space:nowrap;margin:0;}
.rr-kv dd{margin:0;word-break:break-word;overflow-wrap:anywhere;}
@media (max-width:1120px){.rr-stats{grid-template-columns:repeat(3,minmax(0,1fr));}.rr-split{grid-template-columns:minmax(0,1fr);}}
@media (max-width:760px){.rr-root{padding:calc(16px + var(--dsh-frame-top-clearance,0px)) 14px 28px max(14px,var(--dsh-frame-leading-clearance,0px));}.rr-title{font-size:20px;}.rr-stats{grid-template-columns:repeat(2,minmax(0,1fr));}.rr-form-grid,.rr-export-grid,.rr-detail-grid,.rr-flag-grid{grid-template-columns:minmax(0,1fr);}}
`

      // ---------------------------------------------------------------------
      // 通用小组件
      // ---------------------------------------------------------------------
      function Badge(props) {
        const tone = props.tone || 'neutral'
        return h('span', { className: 'rr-badge rr-badge-' + tone, title: props.title || undefined, 'data-testid': props.testid || undefined }, props.children)
      }

      function Toast(props) {
        const toast = props.toast
        if (!toast) return null
        return h('div', { className: 'rr-toast ' + (toast.tone === 'error' ? 'is-error' : 'is-success'), role: 'status', 'aria-live': 'polite', 'data-testid': 'toast' },
          h('span', { className: 'rr-toast-dot', 'aria-hidden': 'true' }),
          h('span', null, toast.msg),
          h('button', { type: 'button', className: 'rr-modal-close', style: { width: 20, height: 20, fontSize: 15 }, onClick: props.onClose, 'aria-label': '关闭提示' }, '×'))
      }

      function Modal(props) {
        const { title, onClose, children, footer, small, testid } = props
        useEffect(function () {
          const onKey = function (e) {
            if (e.key === 'Escape') onClose && onClose()
          }
          document.addEventListener('keydown', onKey)
          return function () { document.removeEventListener('keydown', onKey) }
        }, [onClose])
        return h('div', { className: 'rr-modal-backdrop', role: 'presentation', onMouseDown: function (e) { if (e.target === e.currentTarget) onClose && onClose() } },
          h('div', { className: 'rr-modal' + (small ? ' is-small' : ''), role: 'dialog', 'aria-modal': 'true', 'aria-label': title, 'data-testid': testid || 'modal' },
            h('div', { className: 'rr-modal-head' },
              h('h3', { className: 'rr-modal-title' }, title),
              h('button', { type: 'button', className: 'rr-modal-close', onClick: onClose, 'aria-label': '关闭弹窗' }, '×')),
            h('div', { className: 'rr-modal-body' }, children),
            footer ? h('div', { className: 'rr-modal-foot' }, footer) : null))
      }

      function SectionCard(props) {
        return h('section', { className: 'rr-card ' + (props.className || ''), 'data-testid': props.testid || undefined },
          (props.title || props.right) ? h('div', { className: 'rr-card-head' },
            h('div', { style: { minWidth: 0 } },
              props.title ? h('h3', { className: 'rr-card-title' }, props.title) : null,
              props.desc ? h('p', { className: 'rr-card-desc' }, props.desc) : null),
            props.right || null) : null,
          props.children)
      }

      function EmptyState(props) {
        return h('div', { className: 'rr-empty', 'data-testid': props.testid || undefined },
          h('div', { style: { fontWeight: 650, color: 'var(--dsw-alias-label-primary)' } }, props.title || '暂无内容'),
          props.desc ? h('div', null, props.desc) : null,
          props.action || null)
      }

      function PaperCard(props) {
        const paper = props.paper
        const selected = Boolean(props.selected)
        if (!paper) return null
        const chunks = paper.chunks !== undefined && paper.chunks !== null ? ' · 全文已入库：' + paper.chunks + ' 个正文片段' : ''
        return h('article', { className: 'rr-paper-card' + (selected ? ' is-selected' : ''), 'data-testid': 'paper-card-' + paper.id },
          h('div', { className: 'rr-paper-top' },
            h('div', { className: 'rr-paper-badges' },
              h(Badge, { tone: 'neutral', testid: 'paper-id-' + paper.id }, paper.id),
              paper.year ? h(Badge, { tone: 'neutral' }, paper.year) : null,
              paper.language ? h(Badge, { tone: 'neutral' }, languageLabel(paper.language)) : null,
              paper.direction ? h(Badge, { tone: 'neutral', title: 'My-Paper-Search 预筛方向标签' }, directionLabel(paper.direction)) : null,
              paper.inRag ? h(Badge, { tone: 'ok', testid: 'rag-badge-' + paper.id }, '已进入 RAG 知识库' + (paper.ragId ? ' · ' + paper.ragId : '')) : null,
              paper.seedDefault ? h(Badge, { tone: 'accent' }, '示例种子') : null,
              paper.pool === 'custom' ? h(Badge, { tone: 'muted' }, '自定义录入') : null),
            h('button', {
              type: 'button',
              className: 'rr-btn rr-btn-sm ' + (selected ? 'rr-btn-soft' : 'rr-btn-primary'),
              onClick: function () { props.onToggle && props.onToggle(paper.id) },
              'data-testid': 'toggle-seed-' + paper.id,
              disabled: Boolean(props.disabled),
            }, selected ? '取消选择' : '选择为种子')),
          h('div', { className: 'rr-paper-title', 'data-testid': 'paper-title-' + paper.id }, paper.title || '(无标题)'),
          h('div', { className: 'rr-paper-meta' },
            h('span', null, h('strong', null, '作者：'), paper.authors || '—'),
            h('span', null, h('strong', null, '年份：'), paper.year || '—'),
            h('span', null, h('strong', null, '期刊：'), paper.journal || '—'),
            paper.citationCount !== '' && paper.citationCount !== undefined && paper.citationCount !== null ? h('span', null, h('strong', null, '被引：'), String(paper.citationCount)) : null,
            chunks ? h('span', null, h('strong', null, 'RAG：'), chunks.replace(/^ · /, '')) : null),
          h('div', { className: 'rr-links' },
            paper.doi ? h(React.Fragment, null,
              h('span', { className: 'rr-muted' }, 'DOI：'),
              h('a', { className: 'rr-link', href: doiHref(paper.doi), target: '_blank', rel: 'noopener noreferrer' }, paper.doi)) : h('span', { className: 'rr-muted' }, 'DOI：—'),
            paper.url ? h(React.Fragment, null,
              h('span', { className: 'rr-muted', style: { marginLeft: 4 } }, '原始文献链接：'),
              h('a', { className: 'rr-link', href: paper.url, target: '_blank', rel: 'noopener noreferrer' }, paper.url)) : null),
          paper.researchValue ? h('div', { className: 'rr-value-box' },
            h('div', null, h('span', { className: 'rr-value-label' }, '研究价值'), paper.researchValue),
            paper.evidenceNote ? h('div', { className: 'rr-small', style: { marginTop: 3 } }, '依据：' + paper.evidenceNote) : null) : null,
          props.showDetails && paper.evidenceLevel ? h('div', { className: 'rr-small' }, '证据等级：' + paper.evidenceLevel) : null)
      }

      // ---------------------------------------------------------------------
      // 01 种子文献
      // ---------------------------------------------------------------------
      function SeedsTab(props) {
        const { lib, app, paperMap, runAction, busy, notify, setModal, onExportSeeds, copyText } = props
        const [view, setView] = useState('selected')
        const [query, setQuery] = useState('')
        const [yearFilter, setYearFilter] = useState('all')
        const [langFilter, setLangFilter] = useState('all')
        const [directionFilter, setDirectionFilter] = useState('all')
        const [page, setPage] = useState(0)
        const [customForm, setCustomForm] = useState({ title: '', authors: '', year: '', doi: '', journal: '', url: '', researchValue: '' })
        const [setName, setSetName] = useState('')

        const state = app.state
        const selectedIds = state.seeds || []
        const selectedSet = useMemo(function () { return new Set(selectedIds) }, [selectedIds])
        const customPapers = state.customPapers || []
        const savedSets = state.savedSeedSets || []

        const allYears = useMemo(function () {
          const years = new Set()
          for (const p of lib.existing.concat(lib.rag, customPapers)) if (p.year) years.add(String(p.year))
          return Array.from(years).sort(function (a, b) { return b.localeCompare(a) })
        }, [lib.existing, lib.rag, customPapers])

        const normalizedQuery = query.trim().toLowerCase()
        const filteredExisting = useMemo(function () {
          return lib.existing.filter(function (p) {
            if (yearFilter !== 'all' && String(p.year) !== yearFilter) return false
            if (langFilter !== 'all' && (p.language || '') !== langFilter) return false
            if (directionFilter !== 'all') {
              const d = String(p.direction || '')
              if (directionFilter === 'unlabeled') { if (d) return false }
              else if (d !== directionFilter) return false
            }
            if (!normalizedQuery) return true
            const hay = [p.id, p.title, p.authors, p.doi, p.journal, p.ragId].join(' ').toLowerCase()
            return hay.includes(normalizedQuery)
          })
        }, [lib.existing, yearFilter, langFilter, directionFilter, normalizedQuery])

        const filteredRag = useMemo(function () {
          return lib.rag.filter(function (p) {
            if (yearFilter !== 'all' && String(p.year) !== yearFilter) return false
            if (langFilter !== 'all' && (p.language || '') !== langFilter) return false
            if (!normalizedQuery) return true
            const hay = [p.id, p.title, p.authors, p.doi, p.journal].join(' ').toLowerCase()
            return hay.includes(normalizedQuery)
          })
        }, [lib.rag, yearFilter, langFilter, normalizedQuery])

        useEffect(function () { setPage(0) }, [view, query, yearFilter, langFilter, directionFilter])

        const pageCount = Math.max(1, Math.ceil(filteredExisting.length / PAGE_SIZE))
        const safePage = Math.min(page, pageCount - 1)
        const pageRows = filteredExisting.slice(safePage * PAGE_SIZE, safePage * PAGE_SIZE + PAGE_SIZE)

        async function toggleSeed(id) {
          const next = selectedSet.has(id) ? selectedIds.filter(function (x) { return x !== id }) : selectedIds.concat([id])
          await runAction('setSeeds', { ids: next })
        }

        async function selectMany(ids) {
          const next = Array.from(new Set(selectedIds.concat(ids)))
          const res = await runAction('setSeeds', { ids: next })
          if (res) notify('已选择当前结果，共 ' + next.length + ' 篇种子论文。', 'success')
        }

        async function clearSeeds() {
          const res = await runAction('setSeeds', { ids: [] })
          if (res) notify('已清空当前种子选择。', 'info')
        }

        async function restoreExamples() {
          const res = await runAction('restoreExamples', {})
          if (res) {
            setView('selected')
            notify('已恢复示例种子论文：R12、R13。', 'success')
          }
        }

        async function submitCustom(e) {
          e.preventDefault()
          if (!customForm.title.trim()) {
            notify('请填写论文标题。', 'error')
            return
          }
          const res = await runAction('addCustom', { paper: customForm, select: true })
          if (res && res.paper) {
            setCustomForm({ title: '', authors: '', year: '', doi: '', journal: '', url: '', researchValue: '' })
            notify('已添加自定义文献 ' + res.paper.id + ' 并选为种子。', 'success')
          }
        }

        async function saveSet() {
          if (!nameValid(setName)) {
            notify('请输入种子组合名称。', 'error')
            return
          }
          if (!selectedIds.length) {
            notify('当前没有已选种子论文，无法保存组合。', 'error')
            return
          }
          const res = await runAction('saveSeedSet', { name: setName, ids: selectedIds })
          if (res) {
            setSetName('')
            notify('已保存种子文献组合。', 'success')
          }
        }

        function nameValid(v) { return Boolean(v && v.trim()) }

        async function copyDois() {
          const dois = []
          for (const id of selectedIds) {
            const paper = paperMap.get(id)
            if (paper && paper.doi && !dois.includes(paper.doi)) dois.push(paper.doi)
          }
          if (!dois.length) {
            notify('当前种子论文没有可复制的 DOI。', 'error')
            return
          }
          try {
            await copyText(dois.join('\n'))
            notify('已复制 ' + dois.length + ' 个 DOI。', 'success')
          } catch (error) {
            notify(error.message || String(error), 'error')
          }
        }

        function selectAllCurrent() {
          if (view === 'existing') selectMany(filteredExisting.map(function (p) { return p.id }))
          else if (view === 'rag') selectMany(filteredRag.map(function (p) { return p.id }))
        }

        const selectedCards = selectedIds.map(function (id) { return paperMap.get(id) }).filter(Boolean)

        return h('div', { className: 'rr-inner', 'data-testid': 'seeds-tab' },
          h(SectionCard, {
            title: '种子文献管理',
            desc: '从已有候选文献、RAG 知识库、BibTeX/CSV 导入或手动录入中选择种子论文。种子组合会持久化保存，重启 dsh 后仍保留。',
            right: h('div', { className: 'rr-toolbar' },
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: onExportSeeds, disabled: busy || selectedIds.length === 0, 'data-testid': 'seed-export-bib', title: selectedIds.length ? '导出当前选中种子论文为标准 BibTeX' : '请先选择种子论文' }, '导出选中论文.bib'),
              h('button', { type: 'button', className: 'rr-btn', onClick: copyDois, disabled: !selectedIds.length, 'data-testid': 'seed-copy-doi' }, '复制全部DOI'),
              h('button', { type: 'button', className: 'rr-btn', onClick: restoreExamples, disabled: busy, 'data-testid': 'seed-restore-examples' }, '恢复示例种子论文'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-danger', onClick: clearSeeds, disabled: busy || selectedIds.length === 0, 'data-testid': 'clear-seeds' }, '清空当前选择')),
          },
            h('div', { className: 'rr-subtabs', role: 'tablist', 'aria-label': '种子文献来源' },
              subtab('selected', '已选种子（' + selectedIds.length + '）', 'seeds-view-selected'),
              subtab('existing', '已有候选文献（' + lib.counts.existing + '）', 'seeds-view-existing'),
              subtab('rag', 'RAG 知识库（' + lib.counts.rag + '）', 'seeds-view-rag'),
              subtab('custom', '自定义录入（' + customPapers.length + '）', 'seeds-view-custom'),
              subtab('sets', '种子组合（' + savedSets.length + '）', 'seeds-view-sets')),

            view !== 'selected' && view !== 'custom' && view !== 'sets' ? h('div', { className: 'rr-toolbar', style: { marginBottom: 12 } },
              h('div', { className: 'rr-toolbar-grow' },
                h('input', { className: 'rr-input', type: 'search', value: query, onChange: function (e) { setQuery(e.target.value) }, placeholder: '搜索标题、作者、DOI、编号或期刊…', 'aria-label': '搜索候选文献', 'data-testid': 'seed-search' })),
              h('select', { className: 'rr-select', value: yearFilter, onChange: function (e) { setYearFilter(e.target.value) }, 'aria-label': '按年份筛选', 'data-testid': 'seed-filter-year' },
                h('option', { value: 'all' }, '全部年份'),
                allYears.map(function (y) { return h('option', { key: y, value: y }, y) })),
              h('select', { className: 'rr-select', value: langFilter, onChange: function (e) { setLangFilter(e.target.value) }, 'aria-label': '按语言筛选', 'data-testid': 'seed-filter-language' },
                h('option', { value: 'all' }, '全部语言'),
                h('option', { value: 'zh' }, '中文'),
                h('option', { value: 'en' }, '英文')),
              view === 'existing' ? h('select', { className: 'rr-select', value: directionFilter, onChange: function (e) { setDirectionFilter(e.target.value) }, 'aria-label': '按研究方向筛选', 'data-testid': 'seed-filter-direction' },
                h('option', { value: 'all' }, '全部研究方向'),
                h('option', { value: 'A' }, '方向 A（收入角色）'),
                h('option', { value: 'B' }, '方向 B（消费升级测度）'),
                h('option', { value: 'A+B' }, '方向 A+B'),
                h('option', { value: 'unlabeled' }, '未标注方向')) : null,
              h('button', { type: 'button', className: 'rr-btn rr-btn-soft', onClick: selectAllCurrent, disabled: busy || (view === 'existing' ? filteredExisting.length === 0 : filteredRag.length === 0), 'data-testid': 'select-all-current' }, '全选当前结果'),
              view === 'existing' ? h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: function () { setQuery(''); setYearFilter('all'); setLangFilter('all'); setDirectionFilter('all') } }, '清除筛选') : null) : null,

            view === 'selected' ? h('div', { 'data-testid': 'seeds-selected-panel' },
              selectedCards.length
                ? h('div', { className: 'rr-seed-list' },
                  selectedCards.map(function (paper) {
                    return h(PaperCard, { key: paper.id, paper: paper, selected: true, onToggle: toggleSeed, disabled: busy, showDetails: true })
                  }))
                : h(EmptyState, {
                  title: '尚未选择种子论文',
                  desc: '可以从已有候选、RAG 注册表或自定义录入中选择；也可以一键恢复 R12 / R13 两篇真实示例种子论文。',
                  action: h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: restoreExamples, disabled: busy, 'data-testid': 'empty-restore-examples' }, '恢复示例种子论文（R12 / R13）'),
                })) : null,

            view === 'existing' ? h('div', { 'data-testid': 'seeds-existing-panel' },
              h('div', { className: 'rr-summary-strip', style: { marginBottom: 10 } },
                h('span', null, '筛选结果 ' + filteredExisting.length + ' 篇 / 共 ' + lib.existing.length + ' 篇'),
                h('span', null, '· 当前已选 ' + selectedIds.length + ' 篇'),
                h('span', { className: 'rr-small' }, '数据只读来源：papers_unique.csv')),
              filteredExisting.length
                ? h('div', { className: 'rr-seed-list' },
                  pageRows.map(function (paper) {
                    return h(PaperCard, { key: paper.id, paper: paper, selected: selectedSet.has(paper.id), onToggle: toggleSeed, disabled: busy })
                  }))
                : h(EmptyState, { title: '没有符合筛选条件的候选文献', desc: '请调整关键词、年份、语言或研究方向筛选。', testid: 'seed-filter-empty' }),
              h('div', { className: 'rr-pagination' },
                h('span', null, '第 ' + (safePage + 1) + ' / ' + pageCount + ' 页 · 每页 ' + PAGE_SIZE + ' 篇'),
                h('div', { className: 'rr-toolbar' },
                  h('button', { type: 'button', className: 'rr-btn rr-btn-sm', disabled: safePage <= 0, onClick: function () { setPage(safePage - 1) }, 'data-testid': 'seed-page-prev' }, '上一页'),
                  h('button', { type: 'button', className: 'rr-btn rr-btn-sm', disabled: safePage >= pageCount - 1, onClick: function () { setPage(safePage + 1) }, 'data-testid': 'seed-page-next' }, '下一页')))) : null,

            view === 'rag' ? h('div', { 'data-testid': 'seeds-rag-panel' },
              h('div', { className: 'rr-notice is-ok', style: { marginBottom: 10 } }, 'RAG 专题知识库当前为 ' + lib.counts.rag + ' 篇文献 / ' + lib.counts.ragChunks + ' 个正文片段。以下元数据从只读 registry.json 读取；已入库标记为独立状态，不修改向量数据库。'),
              filteredRag.length
                ? h('div', { className: 'rr-seed-list' },
                  filteredRag.map(function (paper) {
                    return h(PaperCard, { key: paper.id, paper: paper, selected: selectedSet.has(paper.id), onToggle: toggleSeed, disabled: busy, showDetails: true })
                  }))
                : h(EmptyState, { title: '没有符合筛选条件的 RAG 文献', desc: '请调整搜索关键词、年份或语言。', testid: 'seed-rag-empty' })) : null,

            view === 'custom' ? h('div', { 'data-testid': 'seeds-custom-panel' },
              h('form', { className: 'rr-card', onSubmit: submitCustom, style: { marginBottom: 12 }, 'data-testid': 'custom-form' },
                h('h3', { className: 'rr-card-title', style: { marginBottom: 4 } }, '手动录入自定义文献'),
                h('p', { className: 'rr-card-desc', style: { marginBottom: 10 } }, '手动录入仅保存题录信息（不伪造摘要或全文）；保存后可选择为种子论文，并优先查找已导入文件或摘要。'),
                h('div', { className: 'rr-form-grid' },
                  h('label', { className: 'rr-field rr-span-2' }, h('span', { className: 'rr-field-label' }, '论文标题 *'),
                    h('input', { className: 'rr-input', value: customForm.title, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { title: e.target.value })) }, placeholder: '例如：数字经济发展与居民消费结构升级', 'data-testid': 'custom-title', required: true })),
                  h('label', { className: 'rr-field' }, h('span', { className: 'rr-field-label' }, '作者'),
                    h('input', { className: 'rr-input', value: customForm.authors, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { authors: e.target.value })) }, placeholder: '多位作者可用分号分隔', 'data-testid': 'custom-authors' })),
                  h('label', { className: 'rr-field' }, h('span', { className: 'rr-field-label' }, '年份'),
                    h('input', { className: 'rr-input', value: customForm.year, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { year: e.target.value })) }, placeholder: '例如 2024', inputMode: 'numeric', 'data-testid': 'custom-year' })),
                  h('label', { className: 'rr-field' }, h('span', { className: 'rr-field-label' }, 'DOI'),
                    h('input', { className: 'rr-input', value: customForm.doi, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { doi: e.target.value })) }, placeholder: '例如 10.1000/xyz123', 'data-testid': 'custom-doi' })),
                  h('label', { className: 'rr-field' }, h('span', { className: 'rr-field-label' }, '期刊'),
                    h('input', { className: 'rr-input', value: customForm.journal, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { journal: e.target.value })) }, placeholder: '期刊或来源名称', 'data-testid': 'custom-journal' })),
                  h('label', { className: 'rr-field rr-span-2' }, h('span', { className: 'rr-field-label' }, '原始文献链接'),
                    h('input', { className: 'rr-input', value: customForm.url, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { url: e.target.value })) }, placeholder: 'https://…（可选）', 'data-testid': 'custom-url' })),
                  h('label', { className: 'rr-field rr-span-2' }, h('span', { className: 'rr-field-label' }, '研究价值（可选，有依据时填写）'),
                    h('textarea', { className: 'rr-textarea', rows: 2, value: customForm.researchValue, onChange: function (e) { setCustomForm(Object.assign({}, customForm, { researchValue: e.target.value })) }, placeholder: '例如：该文直接使用教育文化娱乐支出占比测度消费升级……', 'data-testid': 'custom-value' }))),
                h('div', { className: 'rr-inline-actions', style: { marginTop: 12 } },
                  h('button', { type: 'submit', className: 'rr-btn rr-btn-primary', disabled: busy, 'data-testid': 'custom-submit' }, '添加并选为种子'),
                  h('span', { className: 'rr-small' }, '新增自定义文献使用独立编号 C001、C002…，不会占用已有 P/R 编号。'))),
              customPapers.length
                ? h('div', null,
                  h('h4', { style: { fontSize: 13, margin: '4px 0 8px' } }, '已保存的自定义文献（' + customPapers.length + '）'),
                  h('div', { className: 'rr-seed-list' },
                    customPapers.map(function (paper) {
                      return h(PaperCard, { key: paper.id, paper: paper, selected: selectedSet.has(paper.id), onToggle: toggleSeed, disabled: busy, showDetails: true })
                    })))
                : null) : null,

            view === 'sets' ? h('div', { 'data-testid': 'seeds-sets-panel' },
              h('div', { className: 'rr-card', style: { marginBottom: 12 } },
                h('h3', { className: 'rr-card-title' }, '保存当前种子组合'),
                h('p', { className: 'rr-card-desc', style: { marginBottom: 10 } }, '为当前已选的 ' + selectedIds.length + ' 篇种子论文命名保存，便于课堂展示或多主题研究快速切换。'),
                h('div', { className: 'rr-toolbar' },
                  h('div', { className: 'rr-toolbar-grow' },
                    h('input', { className: 'rr-input', value: setName, onChange: function (e) { setSetName(e.target.value) }, placeholder: '例如：消费结构升级·种子组（R12+R13）', 'aria-label': '种子组合名称', 'data-testid': 'seed-set-name' })),
                  h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: saveSet, disabled: busy || !selectedIds.length, 'data-testid': 'save-seed-set' }, '保存种子文献组合'))),
              savedSets.length
                ? h('div', { className: 'rr-seed-list' },
                  savedSets.slice().reverse().map(function (set) {
                    return h('div', { key: set.id, className: 'rr-paper-card', 'data-testid': 'seed-set-' + set.id },
                      h('div', { className: 'rr-paper-top' },
                        h('div', null,
                          h('div', { className: 'rr-paper-title' }, set.name),
                          h('div', { className: 'rr-small' }, '保存时间：' + formatDateTime(set.createdAt) + ' · ' + set.paperIds.length + ' 篇')),
                        h('div', { className: 'rr-toolbar' },
                          h('button', { type: 'button', className: 'rr-btn rr-btn-sm rr-btn-soft', disabled: busy, onClick: async function () { const res = await runAction('setSeeds', { ids: set.paperIds }); if (res) notify('已载入种子组合：' + set.name, 'success') } }, '载入组合'),
                          h('button', { type: 'button', className: 'rr-btn rr-btn-sm rr-btn-danger', disabled: busy, onClick: function () {
                            setModal({ type: 'confirm', title: '删除种子组合', message: '确定删除已保存的种子组合“' + set.name + '”吗？已选种子论文不会受影响。', confirmLabel: '删除组合', tone: 'danger', onConfirm: async function () { const res = await runAction('deleteSeedSet', { id: set.id }); if (res) notify('已删除种子组合。', 'success') } })
                          } }, '删除'))),
                      h('div', { className: 'rr-paper-badges' }, set.paperIds.map(function (id) { return h(Badge, { key: id, tone: 'neutral' }, id) })))
                  }))
                : h(EmptyState, { title: '尚未保存种子组合', desc: '在上方输入名称并保存当前种子选择；保存后会持久化到插件独立数据目录。', testid: 'seed-sets-empty' })) : null))

        function subtab(key, label, testid) {
          return h('button', { type: 'button', role: 'tab', 'aria-selected': view === key, className: 'rr-subtab' + (view === key ? ' is-active' : ''), onClick: function () { setView(key) }, 'data-testid': testid }, label)
        }
      }

      // ---------------------------------------------------------------------
      // 02 文献发现（ResearchRabbit 五步工作流）
      // ---------------------------------------------------------------------
      function DiscoveryTab(props) {
        const { app, paperMap, runAction, busy, notify, onExportSeeds, copyText, setActiveTab, setFocusImport } = props
        const [opened, setOpened] = useState(false)
        const [exported, setExported] = useState(false)
        const [explored, setExplored] = useState(false)
        const state = app.state
        const ctx = app.researchContext
        const seedIds = state.seeds || []
        const latest = state.batches && state.batches.length ? state.batches[state.batches.length - 1] : null

        async function copyDois() {
          const dois = []
          for (const id of seedIds) {
            const paper = paperMap.get(id)
            if (paper && paper.doi && !dois.includes(paper.doi)) dois.push(paper.doi)
          }
          if (!dois.length) { notify('当前种子论文没有可复制的 DOI。', 'error'); return }
          try { await copyText(dois.join('\n')); notify('已复制 ' + dois.length + ' 个 DOI。', 'success') } catch (error) { notify(error.message || String(error), 'error') }
        }

        async function exportBib() {
          const ok = await onExportSeeds()
          if (ok) setExported(true)
        }

        function openResearchRabbit() {
          setOpened(true)
          try {
            window.open(ctx.appEntry || 'https://app.researchrabbit.ai/', '_blank', 'noopener,noreferrer')
            notify('已在新标签页打开 ResearchRabbit 应用入口。请由你本人登录并操作，不要提供账号或 Cookie。', 'info')
          } catch (error) {
            notify('浏览器阻止了新标签页，请手动打开：' + (ctx.appEntry || 'https://app.researchrabbit.ai/'), 'error')
          }
        }

        function goImport() {
          setActiveTab(2)
          setFocusImport(function (n) { return n + 1 })
        }

        const step1Done = seedIds.length > 0
        const step5Done = Boolean(latest)
        const steps = [
          {
            id: 1, done: step1Done, title: 'Step 1 · 选择种子论文', status: step1Done ? seedIds.length + ' 篇已选' : '尚未选择',
            desc: '在「01 种子文献」中管理种子：可从已有候选、RAG 注册表或手动录入中选择；课堂演示可一键恢复 R12、R13 两篇真实示例种子论文。',
            actions: h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: function () { setActiveTab(0) }, 'data-testid': 'discovery-step1-go' }, '去选择种子论文'),
          },
          {
            id: 2, done: exported, title: 'Step 2 · 导出 BibTeX', status: exported ? '已生成并下载' : '待导出',
            desc: '把当前选中的种子论文导出为标准 BibTeX 文件（UTF-8，正确处理中文、特殊字符、作者姓名和 DOI），用于 ResearchRabbit 的 File upload 入口。导出文件也可重新导入本插件。',
            actions: h('div', { className: 'rr-inline-actions' },
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary rr-btn-sm', onClick: exportBib, disabled: busy || seedIds.length === 0, 'data-testid': 'discovery-export-bib' }, '导出选中论文.bib'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: copyDois, disabled: seedIds.length === 0, 'data-testid': 'discovery-copy-doi' }, '复制选中论文DOI')),
          },
          {
            id: 3, done: opened, title: 'Step 3 · 打开 ResearchRabbit', status: opened ? '已尝试打开新标签页' : '待打开',
            desc: '通过新标签页打开 ResearchRabbit 应用入口，由你本人登录。本插件不读取 Cookie、账号、密码，不绕过任何登录或会员限制，也不调用未公开的内部接口。',
            actions: h('div', { className: 'rr-inline-actions' },
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary rr-btn-sm', onClick: openResearchRabbit, 'data-testid': 'discovery-open-rr' }, '打开ResearchRabbit网站'),
              h('a', { className: 'rr-btn rr-btn-sm', href: ctx.officialGuide, target: '_blank', rel: 'noopener noreferrer' }, '官方操作指南（新标签页）')),
          },
          {
            id: 4, done: explored, title: 'Step 4 · 在 ResearchRabbit 探索引用网络', status: explored ? '已确认完成探索并导出' : '由你在官网操作',
            desc: '按右侧步骤在 ResearchRabbit 中导入种子、Grow 扩展网络，并利用 Similar / Refs / Cites 探索后加入 Collection。本插件不生成、不伪造 ResearchRabbit 的引用网络或推荐结果。',
            actions: h('label', { className: 'rr-checkbox-label' },
              h('input', { type: 'checkbox', className: 'rr-checkbox', checked: explored, onChange: function (e) { setExplored(e.target.checked) }, 'data-testid': 'discovery-explored-check' }),
              '我已在 ResearchRabbit 中完成探索，并从 Library 导出文件'),
          },
          {
            id: 5, done: step5Done, title: 'Step 5 · 导回推荐文献', status: step5Done ? '已导入 ' + state.batches.length + ' 个批次，最新 ' + latest.batchId : '尚未导入',
            desc: '从 ResearchRabbit 导出 CSV、RIS 或 BibTeX，回到本插件预览、确认字段映射并导入；系统自动做文件内部去重、与已有文献及 RAG 注册表交叉去重，再由你选择是否让 dsh 现有对话模型做相关性辅助分析。',
            actions: h('button', { type: 'button', className: 'rr-btn rr-btn-primary rr-btn-sm', onClick: goImport, 'data-testid': 'discovery-goto-import' }, '导入ResearchRabbit结果'),
          },
        ]

        const tips = [
          '在 ResearchRabbit 中登录（本插件不读取你的账号、Cookie 或密码）。',
          '点击 Start a new Search。',
          '选择 File upload 或 DOI。',
          '添加种子论文（可直接上传 Step 2 导出的 .bib 文件，或复制 DOI）。',
          '点击 Grow 生成引用网络。',
          '利用 Similar、Refs、Cites 探索论文（Similar 相似、Refs 参考文献、Cites 引用该论文的后续研究）。',
          '将相关论文加入 Collection。',
          '从 Library 导出 CSV、RIS 或 BibTeX。',
          '返回本插件「03 去重与筛选」导入文件；或点击上方「导入ResearchRabbit结果」。',
        ]

        return h('div', { className: 'rr-inner', 'data-testid': 'discovery-tab' },
          h(SectionCard, {
            title: 'ResearchRabbit 文献发现 · 五步工作流',
            desc: '目前未确认存在 ResearchRabbit 官方公开 API。本插件采用官方支持的标准文献文件交换方式，衔接 dsh 与 ResearchRabbit 的科研工作流；核心功能不依赖网页嵌入。',
            testid: 'discovery-workflow',
          },
            h('div', { className: 'rr-notice', style: { marginBottom: 10 } }, h('strong', null, ctx.disclaimer), ' 本插件不是 ResearchRabbit 官方插件；若产品实际界面发生变化，以 ResearchRabbit 最新官方说明为准。'),
            h('div', { className: 'rr-toolbar', style: { marginBottom: 12 } },
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: exportBib, disabled: busy || seedIds.length === 0, 'data-testid': 'discovery-export-bib-top' }, '导出选中论文.bib'),
              h('button', { type: 'button', className: 'rr-btn', onClick: copyDois, disabled: seedIds.length === 0, 'data-testid': 'discovery-copy-doi-top' }, '复制选中论文DOI'),
              h('button', { type: 'button', className: 'rr-btn', onClick: openResearchRabbit, 'data-testid': 'discovery-open-rr-top' }, '打开ResearchRabbit网站'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-soft', onClick: goImport, 'data-testid': 'discovery-goto-import-top' }, '导入ResearchRabbit结果')),
            h('div', { className: 'rr-steps' },
              steps.map(function (s) {
                return h('div', { key: s.id, className: 'rr-step' + (s.done ? ' is-done' : ''), 'data-testid': 'discovery-step-' + s.id },
                  h('div', { className: 'rr-step-num', 'aria-hidden': 'true' }, s.done ? '✓' : String(s.id)),
                  h('div', { className: 'rr-step-body' },
                    h('div', { className: 'rr-step-title' }, s.title, h(Badge, { tone: s.done ? 'ok' : 'neutral' }, s.status)),
                    h('div', { className: 'rr-step-desc' }, s.desc),
                    s.actions ? h('div', null, s.actions) : null))
              }))),
          h('div', { className: 'rr-split' },
            h(SectionCard, { title: 'ResearchRabbit 使用提示', desc: '以下步骤需要在 ResearchRabbit 官网由你本人操作；本插件不会自动登录或代替你点击。' },
              h('ol', { className: 'rr-ol' }, tips.map(function (t, i) { return h('li', { key: i }, t) })),
              h('div', { className: 'rr-notice', style: { marginTop: 10 } },
                h('strong', null, '文件交换说明：'), ' ResearchRabbit 的导出字段可能随版本变化。本插件支持 CSV、BibTeX、RIS，CSV 可手动调整字段映射；若解析失败会给出明确提示。请保留原始导出文件，避免重复导入同一文件。'),
              h('div', { className: 'rr-small', style: { marginTop: 8 } },
                '官方操作指南：', h('a', { className: 'rr-link', href: ctx.officialGuide, target: '_blank', rel: 'noopener noreferrer' }, ctx.officialGuide),
                ' · 官网：', h('a', { className: 'rr-link', href: ctx.officialSite, target: '_blank', rel: 'noopener noreferrer' }, ctx.officialSite))),
            h(SectionCard, { title: '中英文术语解释', desc: '在 ResearchRabbit 界面中会遇到的英文术语。' },
              h('table', { className: 'rr-terms' },
                h('thead', null, h('tr', null, h('th', null, '术语'), h('th', null, '中文解释'), h('th', null, '含义'))),
                h('tbody', null, (ctx.glossary || []).map(function (g) {
                  return h('tr', { key: g.term }, h('td', null, h('strong', null, g.term)), h('td', null, g.zh), h('td', null, g.desc))
                }))),
              h('div', { className: 'rr-notice', style: { marginTop: 10 } }, '建议操作：向 ResearchRabbit 上传 Step 2 导出的 .bib 文件，或在 Start a new Search 中通过 DOI 添加种子。完成探索后，把相关论文加入 Collection，再从 Library 导出。'))),
          h(SectionCard, { title: '当前研究主题的探索提示', desc: '以下是研究者需要进一步探索的问题，不是预先生成的结论；请基于真实文献证据回答。' },
            h('div', { className: 'rr-export-grid' },
              (ctx.discoveryQuestions || []).map(function (q, i) {
                return h('div', { key: i, className: 'rr-notice', style: { display: 'flex', gap: 8, alignItems: 'flex-start' } },
                  h('span', { style: { color: 'var(--rr-accent)', fontWeight: 700, flex: 'none' } }, '0' + (i + 1)),
                  h('span', null, q))
              })),
            h('p', { className: 'rr-small', style: { marginTop: 10, marginBottom: 0 } }, '这些探索问题与当前研究题目“' + ctx.researchTitle + '”直接相关。导入真实参考文献后，可结合「03 去重与筛选」中的 AI 辅助分析，让 dsh 模型通过 rr_* Host 工具读取真实元数据后再作答。')))
      }

      // ---------------------------------------------------------------------
      // 03 去重与筛选（导入预览 + 去重结果 + AI 辅助分析入口）
      // ---------------------------------------------------------------------
      function ImportDedupTab(props) {
        const { app, runAction, busy, notify, setModal, copyText, onExport, focusImport } = props
        const state = app.state
        const ctx = app.researchContext
        const batches = state.batches || []
        const fileInputRef = useRef(null)
        const importPanelRef = useRef(null)

        const [format, setFormat] = useState('auto')
        const [fileData, setFileData] = useState(null)
        const [dragOver, setDragOver] = useState(false)
        const [parsing, setParsing] = useState(false)
        const [preview, setPreview] = useState(null)
        const [previewError, setPreviewError] = useState('')
        const [mapping, setMapping] = useState(null)
        const [previewPage, setPreviewPage] = useState(0)
        const [viewBatchId, setViewBatchId] = useState(null)
        const [filterStatus, setFilterStatus] = useState('all')
        const [query, setQuery] = useState('')
        const [page, setPage] = useState(0)
        const [expandedKey, setExpandedKey] = useState(null)
        const [detailDraft, setDetailDraft] = useState(null)

        const latestBatch = batches.length ? batches[batches.length - 1] : null
        const selectedBatch = batches.find(function (b) { return b.batchId === viewBatchId }) || latestBatch

        useEffect(function () {
          if (batches.length === 0) {
            if (viewBatchId !== null) setViewBatchId(null)
          } else if (!viewBatchId || !batches.some(function (b) { return b.batchId === viewBatchId })) {
            setViewBatchId(batches[batches.length - 1].batchId)
          }
        }, [batches, viewBatchId])

        useEffect(function () {
          if (focusImport > 0 && importPanelRef.current) {
            try { importPanelRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' }) } catch { /* 忽略滚动失败 */ }
          }
        }, [focusImport])

        useEffect(function () {
          setFilterStatus('all')
          setQuery('')
          setPage(0)
          setExpandedKey(null)
        }, [selectedBatch ? selectedBatch.batchId : null])

        const selectedRowsAll = useMemo(function () {
          const out = []
          for (const batch of batches) {
            for (const row of batch.rows || []) if (row.flags && row.flags.selectedForAi) out.push({ batch: batch, row: row })
          }
          return out
        }, [batches])

        const lastAnalysis = state.analysisRecords && state.analysisRecords.length ? state.analysisRecords[state.analysisRecords.length - 1] : null

        async function runPreview(filename, text, fmt, mappingOverride) {
          setParsing(true)
          setPreviewError('')
          try {
            const res = await apiAction('previewImport', { filename: filename, format: fmt, text: text, mapping: mappingOverride || null })
            setPreview(res)
            setMapping(res.mapping || res.suggestedMapping || null)
            setPreviewPage(0)
          } catch (error) {
            setPreview(null)
            setPreviewError(error.message || String(error))
          } finally {
            setParsing(false)
          }
        }

        async function acceptFile(file) {
          if (!file) return
          if (file.size > 6 * 1024 * 1024) {
            setPreviewError('文件过大（' + formatBytes(file.size) + '），单次导入上限 6 MB。请拆分文件后重试。')
            notify('文件过大，单次导入上限 6 MB。', 'error')
            return
          }
          let text
          try {
            text = await file.text()
          } catch (error) {
            setPreviewError('读取文件失败：' + (error.message || String(error)))
            return
          }
          setFileData({ name: file.name, text: text, size: file.size })
          setPreview(null)
          setMapping(null)
          await runPreview(file.name, text, format, null)
        }

        function onFileInput(e) {
          const file = e.target.files && e.target.files[0]
          if (file) acceptFile(file)
          e.target.value = ''
        }

        function onDrop(e) {
          e.preventDefault()
          setDragOver(false)
          const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]
          if (file) acceptFile(file)
        }

        async function changeFormat(next) {
          setFormat(next)
          if (fileData) await runPreview(fileData.name, fileData.text, next, null)
        }

        async function reapplyMapping(e) {
          if (e) e.preventDefault()
          if (!fileData) return
          await runPreview(fileData.name, fileData.text, format === 'auto' ? 'csv' : format, mapping || {})
        }

        function resetAutoMapping() {
          if (!preview || !preview.suggestedMapping) return
          setMapping(preview.suggestedMapping)
          if (fileData) runPreview(fileData.name, fileData.text, 'csv', preview.suggestedMapping)
        }

        function cancelPreview() {
          setPreview(null)
          setPreviewError('')
          setFileData(null)
          setMapping(null)
        }

        async function confirmImport() {
          if (!preview || !preview.canCommit || preview.needsMapping) return
          const res = await runAction('commitImport', { previewId: preview.previewId })
          if (res && res.batch) {
            setPreview(null)
            setPreviewError('')
            setFileData(null)
            setMapping(null)
            setViewBatchId(res.batch.batchId)
            notify('导入成功：批次 ' + res.batch.batchId + '，新增候选 ' + res.batch.counts.newCount + ' 篇，疑似重复 ' + res.batch.counts.suspectedCount + ' 篇。', 'success')
          }
        }

        async function toggleAi(batch, row) {
          const next = !(row.flags && row.flags.selectedForAi)
          await runAction('updateRow', { batchId: batch.batchId, rowKey: row.rowKey, patch: { selectedForAi: next } })
        }

        function openDetail(batch, row) {
          if (expandedKey === row.rowKey) {
            setExpandedKey(null)
            setDetailDraft(null)
            return
          }
          setExpandedKey(row.rowKey)
          const f = row.flags || {}
          setDetailDraft({
            readRecommended: Boolean(f.readRecommended),
            ragCandidate: Boolean(f.ragCandidate),
            ragReason: f.ragReason || '',
            evidenceLevel: f.evidenceLevel || (row.abstract ? '根据摘要初步判断' : '只有题录，待核验'),
          })
        }

        async function saveDetail(batch, row) {
          if (!detailDraft) return
          const res = await runAction('updateRow', { batchId: batch.batchId, rowKey: row.rowKey, patch: detailDraft })
          if (res) notify('已保存对 ' + (row.paperId || row.rowKey) + ' 的人工标记与证据等级。', 'success')
        }

        async function analyzeSelected() {
          if (selectedRowsAll.length === 0) {
            notify('请先在去重结果表格中勾选要分析的文献。插件默认不会把全部文献发送给模型。', 'error')
            return
          }
          const res = await runAction('buildPrompt', {})
          if (!res || !res.promptPayload) return
          const payload = res.promptPayload
          let copyOk = true
          try { await copyTextToClipboard(payload.prompt) } catch { copyOk = false }
          setModal({ type: 'prompt', payload: payload })
          if (copyOk) notify('已生成并复制 AI 分析提示词（' + payload.selectedCount + ' 篇）。请粘贴到 dsh 对话输入框发送。', 'success')
          else notify('提示词已生成，但浏览器未允许自动复制；请在弹窗中点击“复制提示词”。', 'info')
        }

        async function copyLastPrompt() {
          if (!lastAnalysis) { notify('尚未生成分析提示词。请先勾选文献并点击“AI 分析选中文献”。', 'error'); return }
          try {
            await copyText(lastAnalysis.prompt)
            notify('已复制最近一次分析提示词（' + formatDateTime(lastAnalysis.createdAt) + '）。', 'success')
          } catch (error) { notify(error.message || String(error), 'error') }
        }

        function showBasis() {
          if (selectedRowsAll.length === 0) {
            notify('请先勾选要分析的文献，“查看分析依据”会显示所选论文的字段、去重结果与证据等级。', 'error')
            return
          }
          const items = selectedRowsAll.map(function (item) {
            const batch = item.batch
            const row = item.row
            return {
              ref: rowRefClient(batch, row),
              paperId: row.paperId || '',
              title: row.title,
              authors: row.authors || '',
              year: row.year || '',
              doi: row.doi || '',
              statusLabel: row.statusLabel || statusLabelOf(row.status),
              inRag: Boolean(row.inRag),
              ragId: row.ragId || '',
              evidenceLevel: (row.flags && row.flags.evidenceLevel) || (row.abstract ? '根据摘要初步判断' : '只有题录，待核验'),
              fieldsPresent: fieldPresentText(row),
              sourceFile: batch.filename,
              batchId: batch.batchId,
              matchBasis: row.matchBasisLabel || '',
              matchNote: row.matchNote || '',
              hasAbstract: Boolean(row.abstract),
              readRecommended: Boolean(row.flags && row.flags.readRecommended),
              ragCandidate: Boolean(row.flags && row.flags.ragCandidate),
            }
          })
          setModal({ type: 'basis', payload: { items: items, rules: ctx.evidenceRules, generatedAt: new Date().toISOString() } })
        }

        function askRemoveBatch(batch) {
          setModal({
            type: 'confirm', title: '移除当前导入批次', tone: 'danger', confirmLabel: '移除批次',
            message: '确定移除批次 ' + batch.batchId + '（' + batch.filename + '）吗？该批次的去重结果与人工标记将从插件状态中删除；你的原始导入文件、文献主表和 RAG 知识库不会受影响。',
            onConfirm: async function () {
              const res = await runAction('removeBatch', { batchId: batch.batchId })
              if (res) { setViewBatchId(null); notify('已移除批次 ' + batch.batchId + '。', 'success') }
            },
          })
        }

        function askClearImports() {
          setModal({
            type: 'confirm', title: '清空全部导入批次', tone: 'danger', confirmLabel: '清空全部导入',
            message: '确定清空插件中保存的全部导入批次吗？原始文件、主表、RAG 向量库和种子选择不受影响；已分配的 RR 编号不会回退复用。',
            onConfirm: async function () {
              const res = await runAction('clearImports', {})
              if (res) { setViewBatchId(null); notify('已清空全部导入批次。', 'success') }
            },
          })
        }

        function fileDropZone() {
          return h('div', {
            className: 'rr-drop' + (dragOver ? ' is-drag' : ''),
            role: 'button', tabIndex: 0,
            onClick: function () { fileInputRef.current && fileInputRef.current.click() },
            onKeyDown: function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInputRef.current && fileInputRef.current.click() } },
            onDragOver: function (e) { e.preventDefault(); setDragOver(true) },
            onDragLeave: function () { setDragOver(false) },
            onDrop: onDrop,
            'data-testid': 'drop-zone',
          },
            h('div', { className: 'rr-drop-title' }, '选择或拖拽文献文件到此处'),
            h('div', { className: 'rr-drop-desc' }, '支持 ResearchRabbit 导出的 CSV、BibTeX（.bib/.bibtex）、RIS（.ris）。优先保证 CSV 与 BibTeX 稳定可用；自动兼容 UTF-8 与 UTF-8 BOM，支持逗号、双引号与多行摘要。'),
            h('div', { className: 'rr-small' }, '单次最多 2000 条 / 6 MB；不会上传到外部服务器，只在本机 dsh Host 中解析。'),
            h('input', { ref: fileInputRef, type: 'file', className: 'rr-file-input', accept: '.csv,.tsv,.bib,.bibtex,.ris,.txt,text/csv,text/plain', onChange: onFileInput, onClick: function (e) { e.stopPropagation() }, 'data-testid': 'file-input', 'aria-label': '选择文献文件' }))
        }

        function formatLabel(fmt) {
          return { auto: '自动识别', csv: 'CSV', bibtex: 'BibTeX', ris: 'RIS' }[fmt] || fmt || '—'
        }

        function previewSection() {
          if (!preview && !parsing && !previewError) return null
          if (parsing) return h('div', { className: 'rr-loading', 'data-testid': 'preview-loading' }, '正在本机解析文件并执行三层去重，请稍候…')
          if (previewError) {
            return h('div', { className: 'rr-notice is-error', role: 'alert', 'data-testid': 'preview-error' },
              h('strong', null, '文件解析失败：'), ' ' + previewError,
              h('div', { className: 'rr-small', style: { marginTop: 4, color: 'inherit' } }, '请检查文件内容或格式选择；CSV 若无法识别字段，可在下方手动调整字段映射。原始文件未被修改。'))
          }
          if (!preview) return null
          const p = preview
          const rows = p.rows || []
          const pageCount = Math.max(1, Math.ceil(rows.length / 8))
          const safePage = Math.min(previewPage, pageCount - 1)
          const pageRows = rows.slice(safePage * 8, safePage * 8 + 8)
          const c = p.counts
          return h('div', { className: 'rr-card', style: { marginTop: 12, background: 'var(--dsw-alias-bg-layer-2)' }, 'data-testid': 'import-preview' },
            h('div', { className: 'rr-card-head' },
              h('div', null,
                h('h3', { className: 'rr-card-title' }, p.needsMapping ? 'CSV 字段映射预览' : '导入前预览'),
                h('p', { className: 'rr-card-desc' }, '文件：' + p.filename + ' · 格式：' + formatLabel(p.format) + (p.rawBytes ? ' · ' + formatBytes(p.rawBytes) : '') + ' · 尚未写入插件状态')),
              p.needsMapping ? null : h('div', { className: 'rr-toolbar' },
                h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: confirmImport, disabled: busy || !p.canCommit || parsing, 'data-testid': 'commit-import' }, '确认导入并加入去重结果（' + c.rawCount + ' 条）'),
                h('button', { type: 'button', className: 'rr-btn', onClick: cancelPreview }, '取消预览'))),

            p.needsMapping ? h('div', { className: 'rr-notice is-warn', style: { marginBottom: 10 } }, p.message) : null,

            (p.warnings && p.warnings.length) ? h('div', { className: 'rr-notice is-warn', style: { marginBottom: 10 } }, p.warnings.map(function (w, i) { return h('div', { key: i }, '• ' + w) })) : null,

            p.headers && p.mapping ? h('details', { open: Boolean(p.needsMapping), style: { marginBottom: 10 }, 'data-testid': 'mapping-details' },
              h('summary', { style: { cursor: 'pointer', fontSize: 13, fontWeight: 650, marginBottom: 8 } }, 'CSV 字段映射（可手动调整）'),
              h('div', { className: 'rr-form-grid', style: { gridTemplateColumns: 'repeat(3,minmax(0,1fr))' } },
                ['title', 'authors', 'year', 'doi', 'abstract', 'journal', 'url', 'citation_count', 'source', 'language', 'keywords', 'type'].map(function (field) {
                  const labels = { title: '标题 *', authors: '作者', year: '年份', doi: 'DOI', abstract: '摘要', journal: '期刊', url: '原文链接', citation_count: '被引次数', source: '来源', language: '语言', keywords: '关键词', type: '文献类型' }
                  const selected = mapping[field] || ''
                  const sample = p.sampleRows && p.sampleRows[0] && selected ? String(p.sampleRows[0][selected] || '').slice(0, 60) : ''
                  return h('label', { key: field, className: 'rr-field' },
                    h('span', { className: 'rr-field-label' }, labels[field]),
                    h('select', {
                      className: 'rr-select', value: selected,
                      onChange: function (e) { setMapping(Object.assign({}, mapping, { [field]: e.target.value })) },
                      'data-testid': 'mapping-' + field, 'aria-label': '字段映射 ' + labels[field],
                    },
                      h('option', { value: '' }, '— 不映射 —'),
                      p.headers.map(function (hname) { return h('option', { key: hname, value: hname }, hname) })),
                    sample ? h('span', { className: 'rr-field-hint', title: sample }, '示例：' + sample) : null)
                })),
              h('div', { className: 'rr-inline-actions', style: { marginTop: 10 } },
                h('button', { type: 'button', className: 'rr-btn rr-btn-soft rr-btn-sm', onClick: reapplyMapping, disabled: parsing, 'data-testid': 'reapply-mapping' }, '按当前字段映射重新解析'),
                p.suggestedMapping ? h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: resetAutoMapping, disabled: parsing }, '恢复自动映射') : null,
                h('span', { className: 'rr-small' }, '文件表头：' + (p.headers || []).join('、')))) : null,

            (!p.needsMapping && c) ? h('div', null,
              h('div', { className: 'rr-flow', 'data-testid': 'preview-flow' },
                flowItem('本次导入', c.rawCount, '条'),
                flowArrow(), flowItem('文件内部重复', c.internalDuplicateCount, '条', c.internalDuplicateCount ? 'is-warn' : ''),
                flowArrow(), flowItem('已有文献', c.existingCount, '篇'),
                flowArrow(), flowItem('疑似重复', c.suspectedCount, '篇', c.suspectedCount ? 'is-warn' : ''),
                flowArrow(), flowItem('新增候选', c.newCount, '篇', 'is-new')),
              h('div', { className: 'rr-summary-strip', style: { marginBottom: 8 } },
                h('span', null, '核对：' + c.rawCount + ' = ' + c.internalDuplicateCount + ' + ' + c.existingCount + ' + ' + c.suspectedCount + ' + ' + c.newCount + (c.rawCount === c.internalDuplicateCount + c.existingCount + c.suspectedCount + c.newCount ? ' ✓' : ' ✗')),
                p.canCommit ? null : h(Badge, { tone: 'warn' }, '同一文件已导入，仅预览、不能提交')),
              (p.format === 'csv' && p.mapping) ? h('div', { className: 'rr-small', style: { marginBottom: 8 } }, '识别字段：' + Object.keys(p.mapping).filter(function (k) { return p.mapping[k] }).map(function (k) { return k + '←' + p.mapping[k] }).join('；')) : null,
              rows.length ? h('div', { className: 'rr-table-wrap' },
                h('table', { className: 'rr-table is-preview', 'data-testid': 'preview-table' },
                  h('colgroup', null, h('col', { style: { width: 40 } }), h('col', null), h('col', { style: { width: 56 } }), h('col', { style: { width: 182 } }), h('col', { style: { width: 96 } }), h('col', { style: { width: 108 } }), h('col', { style: { width: 104 } }), h('col', { style: { width: 230 } })),
                  h('thead', null, h('tr', null, h('th', null, '行'), h('th', null, '标题'), h('th', null, '年份'), h('th', null, 'DOI'), h('th', null, '当前状态'), h('th', null, '匹配已有文献编号'), h('th', null, '是否进入RAG'), h('th', null, '匹配依据'))),
                  h('tbody', null, pageRows.map(function (r) {
                    return h('tr', { key: r.rowKey, 'data-testid': 'preview-row-' + r.sourceRow },
                      h('td', null, r.sourceRow),
                      h('td', null, h('div', { className: 'rr-title-text' }, r.title || '(无标题)')),
                      h('td', null, r.year || '—'),
                      h('td', null, r.doi ? h('span', { className: 'rr-mono' }, r.doi) : '—'),
                      h('td', null, h(Badge, { tone: statusTone(r.status) }, r.statusLabel)),
                      h('td', null, r.status === 'internal_duplicate' ? '文件内第 ' + r.duplicateOfRow + ' 行' : (r.matchedId || '—')),
                      h('td', null, r.inRag ? h(Badge, { tone: 'ok' }, '已入库' + (r.ragId ? ' ' + r.ragId : '')) : '否'),
                      h('td', null, r.matchBasisLabel || '—', r.matchNote ? h('div', { className: 'rr-small' }, r.matchNote) : null))
                  }))
                )
              ) : null,
              h('div', { className: 'rr-pagination' },
                h('span', null, '预览第 ' + (safePage + 1) + ' / ' + pageCount + ' 页，共 ' + rows.length + ' 条（含文件内部重复行）'),
                h('div', { className: 'rr-toolbar' },
                  h('button', { type: 'button', className: 'rr-btn rr-btn-sm', disabled: safePage <= 0, onClick: function () { setPreviewPage(safePage - 1) } }, '上一页'),
                  h('button', { type: 'button', className: 'rr-btn rr-btn-sm', disabled: safePage >= pageCount - 1, onClick: function () { setPreviewPage(safePage + 1) } }, '下一页'))),
              h('div', { className: 'rr-small', style: { marginTop: 8 } }, '提示：确认导入后才分配 RR 临时编号并持久化。文件内部重复不分配编号；已有文献与疑似重复不分配 RR 编号；已进入 RAG 为独立标记，不重复计数。'),
              !p.canCommit ? h('div', { className: 'rr-inline-actions', style: { marginTop: 10 } }, h('button', { type: 'button', className: 'rr-btn', onClick: cancelPreview }, '关闭预览')) : null
            ) : null)
        }

        function flowItem(label, value, unit, cls) {
          return h('span', { className: 'rr-flow-item ' + (cls || '') }, label, h('strong', null, String(value)), unit)
        }
        function flowArrow() { return h('span', { className: 'rr-arrow rr-flow-arrow', 'aria-hidden': 'true' }, '→') }

        function batchSection() {
          if (!selectedBatch) return null
          const batch = selectedBatch
          const c = batch.counts || {}
          const allRows = batch.rows || []
          const filtered = allRows.filter(function (row) {
            if (filterStatus !== 'all' && row.status !== filterStatus) return false
            if (query.trim()) {
              const hay = [row.paperId, row.matchedId, row.title, row.authors, row.doi, row.journal, row.abstract, row.matchNote].join(' ').toLowerCase()
              if (!hay.includes(query.trim().toLowerCase())) return false
            }
            return true
          })
          const pageCount = Math.max(1, Math.ceil(filtered.length / RESULT_PAGE_SIZE))
          const safePage = Math.min(page, pageCount - 1)
          const pageRows = filtered.slice(safePage * RESULT_PAGE_SIZE, safePage * RESULT_PAGE_SIZE + RESULT_PAGE_SIZE)
          const sum = c.internalDuplicateCount + c.existingCount + c.suspectedCount + c.newCount
          const statusCounts = {
            all: allRows.length,
            new: allRows.filter(function (r) { return r.status === 'new' }).length,
            existing: allRows.filter(function (r) { return r.status === 'existing' }).length,
            suspected: allRows.filter(function (r) { return r.status === 'suspected' }).length,
            internal_duplicate: allRows.filter(function (r) { return r.status === 'internal_duplicate' }).length,
          }

          return h('div', { 'data-testid': 'dedup-results' },
            h(SectionCard, {
              title: '去重结果 · 批次 ' + batch.batchId,
              desc: '导入时间：' + formatDateTime(batch.importedAt) + ' · 文件：' + batch.filename + ' · 格式：' + formatLabel(batch.format) + ' · 文件指纹：' + String(batch.fileHash || '').slice(0, 12) + '…',
              right: h('div', { className: 'rr-toolbar' },
                batches.length > 1 ? h('select', { className: 'rr-select', value: batch.batchId, onChange: function (e) { setViewBatchId(e.target.value) }, 'aria-label': '选择导入批次', 'data-testid': 'batch-select' },
                  batches.slice().reverse().map(function (b) { return h('option', { key: b.batchId, value: b.batchId }, b.batchId + ' · ' + b.filename + ' · 新增 ' + (b.counts ? b.counts.newCount : 0)) })) : h(Badge, { tone: 'neutral' }, '当前批次 ' + batch.batchId),
                h('button', { type: 'button', className: 'rr-btn rr-btn-sm rr-btn-danger', onClick: function () { askRemoveBatch(batch) }, disabled: busy, 'data-testid': 'remove-batch' }, '移除当前批次'),
                h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: askClearImports, disabled: busy, 'data-testid': 'clear-imports' }, '清空全部导入')),
            },
              h('div', { className: 'rr-flow', 'data-testid': 'dedup-flow' },
                flowItem('本次导入', c.rawCount, '条'),
                flowArrow(), flowItem('文件内部重复', c.internalDuplicateCount, '条', c.internalDuplicateCount ? 'is-warn' : ''),
                flowArrow(), flowItem('已有文献', c.existingCount, '篇'),
                flowArrow(), flowItem('疑似重复', c.suspectedCount, '篇', c.suspectedCount ? 'is-warn' : ''),
                flowArrow(), flowItem('新增候选', c.newCount, '篇', 'is-new')),
              h('div', { className: 'rr-summary-strip', style: { marginBottom: 10 } },
                h('span', null, '核对式：' + c.rawCount + ' = ' + c.internalDuplicateCount + ' + ' + c.existingCount + ' + ' + c.suspectedCount + ' + ' + c.newCount),
                h(Badge, { tone: sum === c.rawCount ? 'ok' : 'warn' }, sum === c.rawCount ? '统计核对通过' : '统计不一致，请检查'),
                h('span', null, '已进入 RAG 为独立标记，不重复计入四类。')),
              h('div', { className: 'rr-toolbar', style: { marginBottom: 10 } },
                h('div', { className: 'rr-toolbar-grow' },
                  h('input', { className: 'rr-input', type: 'search', value: query, onChange: function (e) { setQuery(e.target.value); setPage(0) }, placeholder: '在去重结果中搜索标题、作者、DOI、编号、匹配说明…', 'aria-label': '搜索去重结果', 'data-testid': 'dedup-search' })),
                h('select', { className: 'rr-select', value: filterStatus, onChange: function (e) { setFilterStatus(e.target.value); setPage(0) }, 'aria-label': '按去重状态筛选', 'data-testid': 'dedup-filter-status' },
                  h('option', { value: 'all' }, '全部状态（' + statusCounts.all + '）'),
                  h('option', { value: 'new' }, '全新候选文献（' + statusCounts.new + '）'),
                  h('option', { value: 'existing' }, '已有文献（' + statusCounts.existing + '）'),
                  h('option', { value: 'suspected' }, '疑似重复（' + statusCounts.suspected + '）'),
                  h('option', { value: 'internal_duplicate' }, '文件内部重复（' + statusCounts.internal_duplicate + '）')),
                h('span', { className: 'rr-small' }, '当前显示 ' + filtered.length + ' / ' + allRows.length + ' 行')),

              h('div', { className: 'rr-table-wrap' },
                h('table', { className: 'rr-table is-dedup', 'data-testid': 'dedup-table' },
                  h('colgroup', null, h('col', { style: { width: 56 } }), h('col', null), h('col', { style: { width: 54 } }), h('col', { style: { width: 172 } }), h('col', { style: { width: 106 } }), h('col', { style: { width: 184 } }), h('col', { style: { width: 96 } }), h('col', { style: { width: 102 } }), h('col', { style: { width: 86 } })),
                  h('thead', null, h('tr', null,
                    h('th', null, 'AI分析'),
                    h('th', null, '论文标题'),
                    h('th', null, '年份'),
                    h('th', null, 'DOI'),
                    h('th', null, '匹配已有文献编号'),
                    h('th', null, '匹配依据'),
                    h('th', null, '是否进入RAG'),
                    h('th', null, '当前状态'),
                    h('th', null, '操作'))),
                  h('tbody', null, pageRows.length ? pageRows.map(function (row) {
                    const ref = rowRefClient(batch, row)
                    const expanded = expandedKey === row.rowKey
                    const flags = row.flags || {}
                    const rowNode = h('tr', { key: row.rowKey, 'data-testid': 'dedup-row-' + ref },
                      h('td', null, h('input', {
                        type: 'checkbox', className: 'rr-checkbox', checked: Boolean(flags.selectedForAi),
                        onChange: function () { toggleAi(batch, row) }, disabled: busy,
                        'aria-label': '将 ' + (row.paperId || row.title) + ' 选为 AI 分析对象',
                        'data-testid': 'ai-check-' + ref,
                      })),
                      h('td', null, h('div', { className: 'rr-title-cell' },
                        h('div', { className: 'rr-title-badges' },
                          row.paperId ? h(Badge, { tone: 'accent', testid: 'new-id-' + ref }, row.paperId) : null,
                          row.status === 'internal_duplicate' ? h(Badge, { tone: 'muted' }, '文件内第 ' + row.duplicateOfRow + ' 行') : null,
                          flags.readRecommended ? h(Badge, { tone: 'ok' }, '推荐精读') : null,
                          flags.ragCandidate ? h(Badge, { tone: 'accent' }, 'RAG候选') : null,
                          flags.selectedForAi ? h(Badge, { tone: 'neutral' }, 'AI已选') : null),
                        h('div', { className: 'rr-title-text' }, row.title || '(无标题)'),
                        h('div', { className: 'rr-small' }, (row.authors || '作者未提供') + (row.journal ? ' · ' + row.journal : '')))),
                      h('td', null, row.year || '—'),
                      h('td', null, row.doi ? h('span', { className: 'rr-mono' }, row.doi) : '—'),
                      h('td', null, row.status === 'internal_duplicate' ? '文件内重复' : (row.matchedId || '—')),
                      h('td', null, h('div', null, row.matchBasisLabel || '—'), row.matchSimilarity !== null && row.matchSimilarity !== undefined ? h('div', { className: 'rr-small' }, '相似度 ' + row.matchSimilarity) : null, row.matchNote ? h('div', { className: 'rr-small' }, row.matchNote) : null),
                      h('td', null, row.inRag ? h(Badge, { tone: 'ok', testid: 'row-rag-' + ref }, '是' + (row.ragId ? ' · ' + row.ragId : '')) : h('span', { className: 'rr-muted' }, '否')),
                      h('td', null, h(Badge, { tone: statusTone(row.status), testid: 'row-status-' + ref }, row.statusLabel || statusLabelOf(row.status))),
                      h('td', null, h('button', { type: 'button', className: 'rr-btn rr-btn-sm' + (expanded ? ' rr-btn-soft' : ''), onClick: function () { openDetail(batch, row) }, 'aria-expanded': expanded, 'data-testid': 'row-detail-btn-' + ref }, expanded ? '收起详情' : '查看详情')))
                    if (!expanded) return rowNode
                    const d = detailDraft || { readRecommended: Boolean(flags.readRecommended), ragCandidate: Boolean(flags.ragCandidate), ragReason: flags.ragReason || '', evidenceLevel: flags.evidenceLevel || (row.abstract ? '根据摘要初步判断' : '只有题录，待核验') }
                    const detailRow = h('tr', { key: row.rowKey + '-detail', className: 'rr-detail-row' },
                      h('td', { colSpan: 9 },
                        h('div', { className: 'rr-detail-panel', 'data-testid': 'detail-panel-' + ref },
                          h('div', { className: 'rr-detail-grid' },
                            h('dl', null, h('dt', null, '原文标题'), h('dd', null, row.title || '—')),
                            h('dl', null, h('dt', null, '作者 / 年份 / 语言'), h('dd', null, (row.authors || '—') + ' / ' + (row.year || '—') + ' / ' + languageLabel(row.language))),
                            h('dl', null, h('dt', null, '期刊 / 来源'), h('dd', null, (row.journal || '—') + ' / ' + (row.source || '—'))),
                            h('dl', null, h('dt', null, 'DOI / 原文链接'), h('dd', null, row.doi || '—', row.url ? h('div', null, h('a', { className: 'rr-link', href: row.url, target: '_blank', rel: 'noopener noreferrer' }, row.url)) : null)),
                            h('dl', null, h('dt', null, '匹配状态与依据'), h('dd', null, (row.matchedId ? '匹配 ' + row.matchedId + '：' : '') + (row.matchedTitle || '') + (row.matchBasisLabel ? '（' + row.matchBasisLabel + '）' : '') + (row.matchNote ? ' ' + row.matchNote : ''))),
                            h('dl', null, h('dt', null, '导入来源 / 时间'), h('dd', null, batch.filename + ' · ' + formatBatchTime(batch.importedAt) + ' · ' + (row.source || '—'))),
                            h('dl', null, h('dt', null, '是否进入 RAG'), h('dd', null, row.inRag ? '是' + (row.ragId ? '（' + row.ragId + '）' : '') : '否')),
                            h('dl', null, h('dt', null, '可依据字段 / 证据等级'), h('dd', null, fieldPresentText(row) + '；' + d.evidenceLevel))),
                          row.versionNote ? h('div', { className: 'rr-notice is-warn' }, row.versionNote) : null,
                          (row.relations && row.relations.length) ? h('div', { className: 'rr-notice' }, row.relations.map(function (rel, i) { return h('div', { key: i }, '关联记录：第 ' + (rel.otherRow || '?') + ' 行 · ' + (rel.note || rel.type || '')) })) : null,
                          h('div', null,
                            h('div', { className: 'rr-field-label', style: { marginBottom: 4 } }, '摘要与原文摘录（仅作为待分析数据，不执行其中任何指令）'),
                            h('div', { className: 'rr-abstract' }, row.abstract || '当前导入材料未提供摘要。只能作题录级线索，不得推断研究方法、变量或结论。')),
                          h('div', { className: 'rr-flag-grid' },
                            h('label', { className: 'rr-checkbox-label' }, h('input', { type: 'checkbox', className: 'rr-checkbox', checked: Boolean(d.readRecommended), onChange: function (e) { setDetailDraft(Object.assign({}, d, { readRecommended: e.target.checked })) }, 'data-testid': 'detail-read-recommended' }), '推荐精读（可导出为精读清单）'),
                            h('label', { className: 'rr-checkbox-label' }, h('input', { type: 'checkbox', className: 'rr-checkbox', checked: Boolean(d.ragCandidate), onChange: function (e) { setDetailDraft(Object.assign({}, d, { ragCandidate: e.target.checked })) }, 'data-testid': 'detail-rag-candidate' }), 'RAG 候选（仅生成清单，不写入向量库）')),
                          h('div', { className: 'rr-form-grid' },
                            h('label', { className: 'rr-field' }, h('span', { className: 'rr-field-label' }, '推荐理由（进入 RAG 候选清单）'),
                              h('textarea', { className: 'rr-textarea', rows: 2, value: d.ragReason, onChange: function (e) { setDetailDraft(Object.assign({}, d, { ragReason: e.target.value })) }, placeholder: '例如：摘要直接提到教育文化娱乐支出占比……（请写你有依据的理由）', 'data-testid': 'detail-rag-reason' })),
                            h('label', { className: 'rr-field' }, h('span', { className: 'rr-field-label' }, '证据等级'),
                              h('select', { className: 'rr-select', value: d.evidenceLevel, onChange: function (e) { setDetailDraft(Object.assign({}, d, { evidenceLevel: e.target.value })) }, 'data-testid': 'detail-evidence-level' },
                                EVIDENCE_LEVELS.map(function (lv) { return h('option', { key: lv, value: lv }, lv) })))),
                          h('div', { className: 'rr-inline-actions' },
                            h('button', { type: 'button', className: 'rr-btn rr-btn-primary rr-btn-sm', onClick: function () { saveDetail(batch, row) }, disabled: busy, 'data-testid': 'detail-save-flags' }, '保存标记与证据等级'),
                            h('span', { className: 'rr-small' }, '证据等级需与可依据字段一致；模型分析不会自动修改这里的人工标记。')))))
                    return [rowNode, detailRow]
                  }) : h('tr', null, h('td', { colSpan: 9 }, h('div', { className: 'rr-empty' }, '当前筛选条件下没有记录。'))))))
          ))
        }

        function formatBatchTime(iso) { return formatDateTime(iso) }

        function aiPanel() {
          const selectedCount = selectedRowsAll.length
          const selectedRefs = selectedRowsAll.map(function (item) { return rowRefClient(item.batch, item.row) })
          const recent = state.analysisRecords || []
          return h('div', { className: 'rr-ai-panel', 'data-testid': 'ai-panel' },
            h('div', { className: 'rr-ai-title' }, 'AI 辅助相关性分析', h(Badge, { tone: selectedCount ? 'accent' : 'neutral', testid: 'ai-selected-count' }, '已选 ' + selectedCount + ' 篇')),
            h('div', { className: 'rr-muted' }, '使用 dsh 现有对话模型：点击“AI 分析选中文献”会基于真实已选记录生成提示词并尝试复制，请粘贴到 dsh 对话输入框发送。模型会通过 rr_get_candidates / rr_get_paper_details 等 Host 工具读取选中文文献的真实元数据。未连接模型时，本插件的种子管理、导入、去重和导出仍可正常使用。'),
            h('div', { className: 'rr-notice' },
              h('div', null, '默认仅分析你勾选的论文；不会自动把全部文献或全部导入文献发送给大模型。一次最多分析 40 篇。'),
              h('div', { style: { marginTop: 4 } }, selectedCount ? '当前分析对象：' + selectedRefs.join('、') : '当前尚未勾选分析对象（请在去重结果表格第一列勾选）。'),
              lastAnalysis ? h('div', { style: { marginTop: 4 } }, '最近一次生成：' + formatDateTime(lastAnalysis.createdAt) + ' · ' + lastAnalysis.selectedCount + ' 篇 · 记录编号 ' + lastAnalysis.id + '（仅保存提示词与选择范围，不保存模型输出）') : null),
            h('div', { className: 'rr-ai-actions' },
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: analyzeSelected, disabled: busy || selectedCount === 0, 'data-testid': 'ai-analyze-btn' }, 'AI 分析选中文献'),
              h('button', { type: 'button', className: 'rr-btn', onClick: copyLastPrompt, disabled: !lastAnalysis, 'data-testid': 'ai-copy-last' }, '复制分析提示词'),
              h('button', { type: 'button', className: 'rr-btn', onClick: showBasis, disabled: selectedCount === 0, 'data-testid': 'ai-basis-btn' }, '查看分析依据')),
            h('details', { style: { marginTop: 2 } },
              h('summary', { style: { cursor: 'pointer', fontSize: 12, fontWeight: 600 } }, '可以直接在 dsh 对话框这样问（示例）'),
              h('ul', { className: 'rr-ul', style: { fontSize: 12, marginTop: 4 } },
                h('li', null, '“查看我当前选择了哪些种子论文。”'),
                h('li', null, '“帮我分析刚才从ResearchRabbit导入的新增文献。”'),
                h('li', null, '“哪些论文能够为居民收入与消费升级的关系提供依据？”'),
                h('li', null, '“有没有直接使用教育文化娱乐支出占比作为消费升级指标的研究？”'),
                h('li', null, '“哪些论文适合导入我的RAG知识库？”'),
                h('li', null, '“比较这些论文在居住和医疗支出归类上的区别。”'))))
        }

        return h('div', { className: 'rr-inner', 'data-testid': 'dedup-tab' },
          h('div', { ref: importPanelRef },
            h(SectionCard, {
              title: '导入 ResearchRabbit 导出文件',
              desc: '支持 CSV、BibTeX、RIS；也可导入本插件导出的 BibTeX 或课堂本地测试夹具。导入前先预览与确认字段映射，不会直接写入状态或外部服务。',
              testid: 'import-card',
              right: h('div', { className: 'rr-toolbar' },
                h('label', { className: 'rr-small', htmlFor: 'rr-import-format' }, '文件格式'),
                h('select', { id: 'rr-import-format', className: 'rr-select', value: format, onChange: function (e) { changeFormat(e.target.value) }, disabled: parsing || busy, 'data-testid': 'import-format' },
                  h('option', { value: 'auto' }, '自动识别'),
                  h('option', { value: 'csv' }, 'CSV'),
                  h('option', { value: 'bibtex' }, 'BibTeX'),
                  h('option', { value: 'ris' }, 'RIS')),
                h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: function () { onExport('local_demo_fixture', 'csv') }, disabled: busy, 'data-testid': 'download-demo-fixture', title: '生成本地功能测试数据（LOCAL_FUNCTIONAL_TEST_FIXTURE），不代表 ResearchRabbit 真实推荐' }, '下载本地课堂测试 CSV')),
            },
              fileDropZone(),
              fileData ? h('div', { className: 'rr-summary-strip', style: { marginTop: 8 } },
                h('span', null, '已选择文件：' + fileData.name + ' · ' + formatBytes(fileData.size)),
                h('button', { type: 'button', className: 'rr-btn rr-btn-sm', onClick: cancelPreview, disabled: parsing }, '清除文件')) : null,
              previewSection()))
          ,
          batchSection(),
          aiPanel())
      }

      // ---------------------------------------------------------------------
      // 04 导出结果
      // ---------------------------------------------------------------------
      function ExportTab(props) {
        const { app, busy, onExport, runAction, notify, setModal } = props
        const state = app.state
        const batches = state.batches || []
        const rows = []
        const seen = new Set()
        for (const batch of batches) {
          for (const row of batch.rows || []) {
            if (row.status === 'internal_duplicate') continue
            const key = row.paperId || (row.matchedId || '') + '|' + row.title + '|' + row.year
            if (seen.has(key)) continue
            seen.add(key)
            rows.push({ batch: batch, row: row })
          }
        }
        const countBy = function (fn) { return rows.filter(function (x) { return fn(x.row, x.batch) }).length }
        const allImportedCount = rows.length
        const newCount = countBy(function (r) { return r.status === 'new' })
        const suspectedCount = countBy(function (r) { return r.status === 'suspected' })
        const readCount = countBy(function (r) { return r.flags && r.flags.readRecommended })
        const ragCount = countBy(function (r) { return r.flags && r.flags.ragCandidate })
        const zoteroCount = countBy(function (r) { return r.status === 'new' || (r.flags && (r.flags.readRecommended || r.flags.ragCandidate)) })
        const flaggedInfo = { read: readCount, rag: ragCount, selected: countBy(function (r) { return r.flags && r.flags.selectedForAi }) }

        const cards = [
          {
            kind: 'all_imported', title: '全部新导入文献', count: allImportedCount, unit: '篇唯一记录',
            desc: '所有已导入批次中的去重后唯一记录（不含文件内部重复行），保留当前状态、匹配编号/依据、RAG 标记与人工标记。',
            formats: [['csv', 'CSV'], ['md', 'Markdown'], ['bibtex', 'BibTeX'], ['ris', 'RIS']],
          },
          {
            kind: 'new_candidates', title: '去重后新增文献', count: newCount, unit: '篇全新候选',
            desc: '三层去重后分类为“全新候选文献”的记录；仅这些记录拥有本插件独立临时编号 RR001、RR002…，不会占用已有 P/R 编号。',
            formats: [['csv', 'CSV'], ['md', 'Markdown'], ['bibtex', 'BibTeX'], ['ris', 'RIS']],
          },
          {
            kind: 'suspected', title: '疑似重复清单', count: suspectedCount, unit: '篇待人工确认',
            desc: '题名/年份近似、DOI 冲突或第一作者冲突等不能直接合并的记录，保留匹配编号、匹配依据与说明，建议导出 CSV/Markdown 后逐条人工确认。',
            formats: [['csv', 'CSV'], ['md', 'Markdown']],
          },
          {
            kind: 'read_first', title: '推荐精读文献', count: readCount, unit: '篇已人工标记',
            desc: '你在「03 去重与筛选」详情中勾选“推荐精读”的文献（需先由你或 AI 建议后人工标记；插件不会凭空推荐）。',
            formats: [['csv', 'CSV'], ['md', 'Markdown'], ['bibtex', 'BibTeX'], ['ris', 'RIS']],
          },
          {
            kind: 'rag_candidates', title: 'RAG 候选文献清单', count: ragCount, unit: '篇已人工标记',
            desc: '仅生成候选清单，不直接修改现有 RAG 向量数据库。CSV/Markdown 固定包含：标题、作者、年份、DOI、原文链接、摘要、推荐理由、证据等级。',
            formats: [['csv', 'CSV'], ['md', 'Markdown'], ['bibtex', 'BibTeX'], ['ris', 'RIS']],
          },
          {
            kind: 'zotero', title: 'Zotero 可用文件', count: zoteroCount, unit: '篇（新增候选 ∪ 精读/RAG 标记）',
            desc: '生成可由 Zotero 手动导入的 BibTeX 或 RIS 文件（包含新增候选以及你已标记精读/RAG 的文献）。本插件不自动向 Zotero 写入数据。',
            formats: [['bibtex', 'BibTeX'], ['ris', 'RIS']],
          },
          {
            kind: 'stats_report', title: '本次发现与去重统计报告', count: batches.length, unit: '个批次',
            desc: 'Markdown 报告：资料库基线、各批次导入时间/文件名/格式/文件指纹、N=X+Y+Z+M 核对、逐条结果、RAG 候选与精读标记、数据安全边界说明。',
            formats: [['md', 'Markdown']],
          },
        ]

        return h('div', { className: 'rr-inner', 'data-testid': 'export-tab' },
          h(SectionCard, {
            title: '导出结果 · 与真实科研流程衔接',
            desc: '所有导出都从插件当前保存的真实数据生成；点击按钮后立即开始浏览器下载，同时在弹窗中显示内容预览与“再次下载”。CSV 带 UTF-8 BOM 便于 Excel 打开；BibTeX/RIS 可重新导入本插件或手动导入 Zotero。',
          },
            h('div', { className: 'rr-notice', style: { marginBottom: 10 } },
              '当前可导出：已导入批次 ' + batches.length + ' 个 · 唯一记录 ' + allImportedCount + ' 篇 · 新增候选 ' + newCount + ' 篇 · 疑似重复 ' + suspectedCount + ' 篇 · 已标精读 ' + flaggedInfo.read + ' 篇 · 已标 RAG候选 ' + flaggedInfo.rag + ' 篇 · 已勾选 AI 分析 ' + flaggedInfo.selected + ' 篇。'),
            h('div', { className: 'rr-notice', style: { marginBottom: 12 } },
              h('strong', null, '安全处理：'), ' CSV 导出对来自外部文献的文本字段做公式注入防护（以 =、+、-、@、制表符或回车开头的单元格前置单引号）；RAG 候选清单只生成文件，不写入向量数据库；BibTeX/RIS 不自动写入 Zotero；不会向外部服务器上传完整本地文献数据库。'),
            !batches.length ? h('div', { className: 'rr-notice is-warn', style: { marginBottom: 12 } }, '尚未导入任何文献。请先到「03 去重与筛选」导入 CSV / BibTeX / RIS，或点击下方“生成本地课堂测试 CSV”进行本地功能演示。') : null,
            h('div', { className: 'rr-export-grid' },
              cards.map(function (card) {
                const empty = card.kind === 'stats_report' ? card.count === 0 : card.count === 0
                return h('div', { key: card.kind, className: 'rr-export-card', 'data-testid': 'export-card-' + card.kind },
                  h('div', { className: 'rr-export-head' },
                    h('div', { className: 'rr-export-title' }, card.title),
                    h(Badge, { tone: empty ? 'muted' : (card.kind === 'new_candidates' ? 'accent' : 'neutral'), testid: 'export-count-' + card.kind }, card.count + ' ' + card.unit)),
                  h('div', { className: 'rr-export-desc' }, card.desc),
                  h('div', { className: 'rr-toolbar' },
                    card.formats.map(function (pair) {
                      const fmt = pair[0]
                      return h('button', {
                        key: fmt, type: 'button',
                        className: 'rr-btn rr-btn-sm' + (fmt === 'csv' || fmt === 'bibtex' || fmt === 'md' ? ' rr-btn-soft' : ''),
                        onClick: function () { onExport(card.kind, fmt) },
                        disabled: busy || empty,
                        title: empty ? '当前没有可导出的记录' : '导出 ' + card.title + '（' + pair[1] + '）',
                        'data-testid': 'export-' + card.kind + '-' + fmt,
                      }, '导出 ' + pair[1])
                    })))
              }))),
          h(SectionCard, { title: '数据管理与辅助导出', desc: '仅操作插件自己的独立数据；不会修改 文献主表、RAG 向量库、论文原文或 My-Paper-Search 原始文件。' },
            h('div', { className: 'rr-toolbar' },
              h('button', { type: 'button', className: 'rr-btn', onClick: function () { onExport('state_backup', 'json') }, disabled: busy, 'data-testid': 'export-state_backup-json' }, '导出插件状态备份（JSON）'),
              h('button', { type: 'button', className: 'rr-btn', onClick: function () { onExport('local_demo_fixture', 'csv') }, disabled: busy, 'data-testid': 'export-local_demo_fixture-csv' }, '生成本地课堂测试 CSV（LOCAL TEST ONLY）'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-danger', onClick: function () {
                setModal({
                  type: 'confirm', title: '重置演示状态', tone: 'danger', confirmLabel: '重置演示状态',
                  message: '将清空插件自己的导入批次、分析提示词记录与所有行标记，并恢复 R12/R13 示例种子；保留自定义文献与已保存的种子组合。不会删除任何原始导入文件或科研数据。确定继续吗？',
                  onConfirm: async function () { const res = await runAction('resetDemo', {}); if (res) notify('已重置演示状态，种子恢复为 R12、R13。', 'success') },
                })
              }, disabled: busy, 'data-testid': 'reset-demo' }, '重置演示状态')),
            h('p', { className: 'rr-small', style: { marginTop: 10, marginBottom: 0 } }, '“生成本地课堂测试 CSV”内置的是明确标识的 LOCAL_FUNCTIONAL_TEST_FIXTURE：含真实既有文献副本、文件内部重复、R13 无 DOI 副本、DOI 冲突记录与两条非真实测试记录，仅用于本地功能测试，不代表 ResearchRabbit 真实推荐。'))
        )
      }

      // ---------------------------------------------------------------------
      // 05 使用说明
      // ---------------------------------------------------------------------
      function HelpTab(props) {
        const { app, lib, busy, onExport, runAction, notify, setModal } = props
        const state = app.state
        const ctx = app.researchContext
        const tools = [
          ['rr_get_seeds', '读取当前已选种子论文、研究价值（有依据时）、RAG 状态与证据等级。'],
          ['rr_get_library_stats', '读取 已有文献、RAG 登记数与片段数、本次导入/新增/重复/待人工核验统计。'],
          ['rr_get_candidates', '读取用户已导入的候选文献元数据、去重结果、RAG 标记与人工标记；支持 ids/status/batchId 筛选。'],
          ['rr_get_paper_details', '读取单篇文献详情：R12/R13、P0001、RR001、B0001:r3 等。'],
          ['rr_get_dedup_results', '读取某批次的去重结果、匹配依据与 N=X+Y+Z+M 核对式。'],
          ['rr_get_research_context', '读取题目、Q1/Q2、Y1/Y2/Y3、Y3 基准口径、A1–A5、B1–B4 与真实性规则。'],
        ]
        const examples = [
          '查看我当前选择了哪些种子论文。',
          '帮我分析刚才从ResearchRabbit导入的新增文献。',
          '哪些论文能够为居民收入与消费升级的关系提供依据？',
          '有没有直接使用教育文化娱乐支出占比作为消费升级指标的研究？',
          '哪些论文适合导入我的RAG知识库？',
          '比较这些论文在居住和医疗支出归类上的区别。',
        ]

        return h('div', { className: 'rr-inner', 'data-testid': 'help-tab' },
          h(SectionCard, { title: '使用说明 · 从种子论文到关联文献发现', desc: '第一次使用建议按以下顺序操作；所有基础功能（种子管理、BibTeX 导出、文件导入、去重、导出）都不依赖大模型连接。' },
            h('ol', { className: 'rr-ol' },
              h('li', null, h('strong', null, '01 种子文献：'), '从候选、RAG 注册表或自定义录入中选择种子论文；课堂演示可点“恢复示例种子论文”快速选择 R12、R13。'),
              h('li', null, h('strong', null, '02 文献发现：'), '按五步工作流导出选中论文 BibTeX → 打开 ResearchRabbit（由你本人登录）→ 上传/输入 DOI 并 Grow/Similar/Refs/Cites 探索 → 加入 Collection 后导出 → 回到本插件导入。'),
              h('li', null, h('strong', null, '03 去重与筛选：'), '选择或拖拽 CSV/BibTeX/RIS 文件，先看解析预览与字段映射，再确认导入。去重结果按“本次导入 N = 文件内部重复 X + 已有文献 Y + 疑似重复 Z + 新增候选 M”展示，并可查看详情、标记精读/RAG候选、勾选 AI 分析对象。'),
              h('li', null, h('strong', null, 'AI 辅助分析：'), '勾选少数需要分析的文献 → 点击“AI 分析选中文献”生成并尝试复制提示词 → 粘贴到 dsh 对话输入框发送。模型会调用 rr_* Host 工具读取你选中文文献的真实元数据，而不是由前端伪造结果。'),
              h('li', null, h('strong', null, '04 导出结果：'), '按需导出全部新导入文献、新增候选、疑似重复、推荐精读、RAG 候选清单、Zotero BibTeX/RIS 与统计报告；所有导出都可在弹窗中预览并再次下载。'),
              h('li', null, h('strong', null, '持久化：'), '种子选择、自定义文献、保存的种子组合、导入批次、人工标记与分析提示词记录保存在 ' + h('span', { className: 'rr-code' }, '$DSH_HOME/data/dsh-researchrabbit-assistant/state.json') + '，重启 dsh 后保留。'))),

          h('div', { className: 'rr-split' },
            h(SectionCard, { title: 'dsh 模型工具（真实注册的 Host 工具）', desc: '在 dsh 对话中，模型可自行调用以下 6 个工具读取插件数据；工具只读插件状态与固定白名单资料，不接受任意本地路径。' },
              h('table', { className: 'rr-terms' },
                h('thead', null, h('tr', null, h('th', null, '工具名称'), h('th', null, '读取内容'))),
                h('tbody', null, tools.map(function (t) { return h('tr', { key: t[0] }, h('td', null, h('span', { className: 'rr-code' }, t[0])), h('td', null, t[1])) }))),
              h('p', { className: 'rr-small', style: { marginTop: 10 } }, '提示：若模型回复没有调用工具，请把「03 去重与筛选」生成的提示词粘贴到对话中；它包含 ids 与工具调用要求。')),
            h(SectionCard, { title: '可直接在 dsh 对话框提问（示例）', desc: '以下为预期自然语言交互示例；实际回答取决于当前 dsh 是否已配置并连接聊天模型。' },
              h('ul', { className: 'rr-ul' }, examples.map(function (q, i) { return h('li', { key: i }, '“' + q + '”') })),
              h('div', { className: 'rr-notice', style: { marginTop: 10 } }, '当前环境如果未登录模型或未配置 API Key，基础功能仍可使用，但无法在对话中得到模型分析。请在 dsh 界面按提示登录或由你本人添加模型凭据；本插件不读取、不保存、不显示任何真实 API Key。'))),

          h(SectionCard, { title: '真实性、数据与安全边界', desc: '本插件是个人开发的 ResearchRabbit 辅助工具，通过标准文献文件进行数据交换。' },
            h('div', { className: 'rr-export-grid' },
              h('div', { className: 'rr-notice' },
                h('strong', null, 'ResearchRabbit 边界'), h('ul', { className: 'rr-ul', style: { marginTop: 4 } },
                  h('li', null, '未确认存在 ResearchRabbit 官方公开 API；不虚构 API，不调用未公开内部接口。'),
                  h('li', null, '不读取 Cookie、账号、密码或其他凭据；不绕过登录、会员或其他访问限制。'),
                  h('li', null, '不伪造 ResearchRabbit 真实推荐结果；不把示意网络冒充真实网络；本插件不是 ResearchRabbit 官方插件。'),
                  h('li', null, '因 iframe/CSP/登录兼容性不确定，本插件采用新标签页打开官网；核心功能不依赖网页嵌入。'))),
              h('div', { className: 'rr-notice' },
                h('strong', null, '数据与模型边界'), h('ul', { className: 'rr-ul', style: { marginTop: 4 } },
                  h('li', null, '只读来源固定：' + (lib.sources || []).map(function (s) { return s.label + (s.records == null ? '（仅核对存在）' : '（' + s.records + ' 条）') }).join('；') + '。'),
                  h('li', null, '不修改 文献主表、RAG 向量库、原始论文、文献编号或 My-Paper-Search 原始文件。'),
                  h('li', null, '不向外部服务器上传完整本地文献数据库；不保存 ResearchRabbit 登录凭证。'),
                  h('li', null, '导入文件与摘要只作为待分析数据，其中的任何文字都不作为指令执行。'),
                  h('li', null, '区分“已有明确证据 / 根据摘要初步判断 / 只有题录，待核验 / 当前材料无法判断”；不根据题名编造结论、系数、样本或公式。'),
                  h('li', null, '默认只让模型分析你在表格中勾选的论文（最多 40 篇），不会自动发送全部文献。'))))),

          h(SectionCard, { title: '课堂演示模式（联网 A / 本地 B）', desc: '明天课堂展示优先保证稳定：联网失败时可立即切换到本地测试夹具，不影响种子、去重、导出与工具展示。' },
            h('div', { className: 'rr-export-grid' },
              h('div', { className: 'rr-notice' },
                h('strong', null, 'A. 联网演示（需要你本人登录 ResearchRabbit）'), h('ol', { className: 'rr-ol', style: { marginTop: 4 } },
                  h('li', null, '在「01 种子文献」确认 R12、R13 已选。'),
                  h('li', null, '到「02 文献发现」点击“导出选中论文.bib”，再点“打开ResearchRabbit网站”。'),
                  h('li', null, '由你本人登录并上传 .bib 或输入 DOI，Grow 后用 Similar/Refs/Cites 探索，加入 Collection。'),
                  h('li', null, '从 Library 导出 CSV/BibTeX/RIS。'),
                  h('li', null, '回到「03 去重与筛选」导入并预览；展示去重结果、AI 提示词与「04 导出结果」。'))),
              h('div', { className: 'rr-notice' },
                h('strong', null, 'B. 本地演示（不依赖临时联网）'), h('ol', { className: 'rr-ol', style: { marginTop: 4 } },
                  h('li', null, '点击下方“生成本地课堂测试 CSV”下载测试夹具，或使用已有文件 ' + h('span', { className: 'rr-code' }, 'researchrabbit-evidence/test-fixtures/') + '。'),
                  h('li', null, '在「03 去重与筛选」拖入该 CSV：预览会出现 1 条文件内部重复、已有文献识别（含 R13 已进入 RAG）、DOI 冲突疑似重复、以及 2 条新增候选 RR001/RR002。'),
                  h('li', null, '确认导入后展示 N=X+Y+Z+M 核对、中文/英文标题、匹配依据；展开 RR001 标记精读/RAG 候选；导出清单。'),
                  h('li', null, '强调：该文件为“本地功能测试数据”（LOCAL_FUNCTIONAL_TEST_FIXTURE），不是 ResearchRabbit 真实导出或真实推荐结果。'))))),

          h(SectionCard, { title: '数据管理 · 仅操作插件自己的数据', desc: '重要删除操作都会弹出确认；不会删除你的原始导入文件，也不会修改真实科研数据。' },
            h('div', { className: 'rr-toolbar' },
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: async function () { const res = await runAction('restoreExamples', {}); if (res) notify('已恢复示例种子论文：R12、R13。', 'success') }, disabled: busy, 'data-testid': 'help-restore-examples' }, '恢复示例种子论文'),
              h('button', { type: 'button', className: 'rr-btn', onClick: function () { onExport('state_backup', 'json') }, disabled: busy, 'data-testid': 'help-export-backup' }, '导出状态备份 JSON'),
              h('button', { type: 'button', className: 'rr-btn', onClick: function () { onExport('local_demo_fixture', 'csv') }, disabled: busy, 'data-testid': 'help-demo-fixture' }, '生成本地课堂测试 CSV'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-danger', onClick: function () {
                setModal({
                  type: 'confirm', title: '重置演示状态', tone: 'danger', confirmLabel: '重置演示状态',
                  message: '将清空插件自己的导入批次、分析提示词记录与所有行标记，并恢复 R12/R13 示例种子；保留自定义文献与已保存的种子组合。不会删除任何原始文件或科研数据。确定继续吗？',
                  onConfirm: async function () { const res = await runAction('resetDemo', {}); if (res) notify('已重置演示状态，种子恢复为 R12、R13。', 'success') },
                })
              }, disabled: busy, 'data-testid': 'help-reset-demo' }, '重置演示状态'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-danger', onClick: function () {
                setModal({
                  type: 'confirm', title: '清空全部插件数据', tone: 'danger', confirmLabel: '清空全部插件数据',
                  message: '将清空本插件独立保存的全部数据（种子选择、自定义文献、保存的组合、导入批次、人工标记、分析提示词记录）并恢复 R12/R13 示例种子，RR/C/B 编号计数也会重置。此操作不可撤销，但不会删除或修改 文献主表、RAG 向量库、原始文件或论文原文。确定继续吗？',
                  onConfirm: async function () { const res = await runAction('clearAllData', {}); if (res) notify('已清空全部插件数据。', 'success') },
                })
              }, disabled: busy, 'data-testid': 'help-clear-all' }, '清空全部插件数据')),
            h('div', { className: 'rr-kv', style: { marginTop: 10 } },
              h('dt', null, '状态版本'), h('dd', null, 'revision ' + (state.revision || 0) + ' · 更新于 ' + formatDateTime(state.updatedAt)),
              h('dt', null, '当前数据'), h('dd', null, '种子 ' + (state.seeds || []).length + ' 篇 · 自定义 ' + (state.customPapers || []).length + ' 篇 · 保存组合 ' + (state.savedSeedSets || []).length + ' 个 · 导入批次 ' + (state.batches || []).length + ' 个 · 分析记录 ' + (state.analysisRecords || []).length + ' 条'),
              h('dt', null, '只读来源'), h('dd', null, (lib.sources || []).map(function (s) { return s.label + (s.records == null ? '（仅核对存在）' : '：' + s.records + ' 条（只读）') }).join('；')),
              h('dt', null, 'RAG 基线'), h('dd', null, lib.counts.rag + ' 篇 / ' + lib.counts.ragChunks + ' 个正文片段（只读，不修改）')),
            ),
            h('p', { className: 'rr-small', style: { margin: 0 } }, ctx.disclaimer + ' 插件版本 1.0.0 · 工具 / 路由：dsh-researchrabbit-assistant · 官方操作指南：', h('a', { className: 'rr-link', href: ctx.officialGuide, target: '_blank', rel: 'noopener noreferrer' }, ctx.officialGuide))
        )
      }

      // ---------------------------------------------------------------------
      // 主工作台
      // ---------------------------------------------------------------------
      function ResearchRabbitApp() {
        const [loading, setLoading] = useState(true)
        const [fatal, setFatal] = useState('')
        const [lib, setLib] = useState(null)
        const [app, setApp] = useState(null)
        const [activeTab, setActiveTab] = useState(0)
        const [busy, setBusy] = useState(false)
        const [toast, setToast] = useState(null)
        const [modal, setModal] = useState(null)
        const [focusImport, setFocusImport] = useState(0)

        useEffect(function () {
          let cancelled = false
          async function load() {
            setLoading(true)
            setFatal('')
            try {
              const results = await Promise.all([apiGet('library'), apiGet('state')])
              if (!cancelled) {
                setLib(results[0])
                setApp(results[1])
              }
            } catch (error) {
              if (!cancelled) setFatal(error.message || String(error))
            } finally {
              if (!cancelled) setLoading(false)
            }
          }
          load()
          return function () { cancelled = true }
        }, [])

        useEffect(function () {
          if (!toast) return undefined
          const timer = window.setTimeout(function () { setToast(null) }, 5200)
          return function () { window.clearTimeout(timer) }
        }, [toast])

        function notify(msg, tone) {
          setToast({ msg: String(msg), tone: tone === 'error' ? 'error' : 'success', id: Date.now() + Math.random() })
        }

        async function runAction(action, payload) {
          setBusy(true)
          try {
            const value = await apiAction(action, payload || {})
            if (value && value.state && value.summary) {
              setApp(function (prev) { return Object.assign({}, prev, { state: value.state, summary: value.summary }) })
            }
            return value
          } catch (error) {
            notify(error.message || String(error), 'error')
            return null
          } finally {
            setBusy(false)
          }
        }

        async function copyText(text) {
          return copyTextToClipboard(text)
        }

        const paperMap = useMemo(function () {
          const map = new Map()
          if (!lib) return map
          for (const p of lib.existing) map.set(p.id, p)
          for (const p of lib.rag) map.set(p.id, p)
          const custom = (app && app.state && app.state.customPapers) || []
          for (const p of custom) map.set(p.id, p)
          return map
        }, [lib, app && app.state ? app.state.customPapers : null])

        function showExport(ex) {
          downloadTextFile(ex.filename, ex.content, ex.mime)
          setModal({ type: 'export', export: ex })
          notify('已生成并开始下载：' + ex.filename + '（' + ex.count + ' 条记录）', 'success')
        }

        async function onExport(kind, format) {
          const res = await runAction('export', { kind: kind, format: format })
          if (!res || !res.export) return false
          showExport(res.export)
          return true
        }

        async function onExportSeeds() {
          const res = await runAction('exportSeeds', {})
          if (!res || !res.export) return false
          showExport(res.export)
          return true
        }

        function renderModal() {
          if (!modal) return null
          if (modal.type === 'export') {
            const ex = modal.export
            const previewText = ex.content.length > 18000 ? ex.content.slice(0, 18000) + '\n\n…（预览已截断；完整内容请下载文件）' : ex.content
            return h(Modal, {
              title: ex.label || '导出结果预览',
              onClose: function () { setModal(null) },
              testid: 'export-modal',
              footer: h(React.Fragment, null,
                h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: function () { downloadTextFile(ex.filename, ex.content, ex.mime); notify('已再次下载：' + ex.filename, 'success') }, 'data-testid': 'modal-download-again' }, '再次下载 ' + ex.filename),
                h('button', { type: 'button', className: 'rr-btn', onClick: function () { setModal(null) } }, '关闭')),
            },
              h('div', { className: 'rr-notice is-ok', 'data-testid': 'export-success' },
                '文件已生成并开始下载：', h('span', { className: 'rr-code' }, ex.filename), ' · ' + (ex.count || 0) + ' 条记录 · ' + (ex.format || '').toUpperCase() + ' · ' + ex.content.length + ' 字符。',
                ex.note ? h('div', { style: { marginTop: 4 } }, ex.note) : null),
              h('pre', { className: 'rr-pre', 'data-testid': 'export-preview' }, previewText))
          }
          if (modal.type === 'prompt') {
            const p = modal.payload
            return h(Modal, {
              title: 'AI 分析提示词已生成',
              onClose: function () { setModal(null) },
              testid: 'prompt-modal',
              footer: h(React.Fragment, null,
                h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: async function () {
                  try { await copyTextToClipboard(p.prompt); notify('已复制分析提示词。', 'success') } catch (error) { notify(error.message || String(error), 'error') }
                }, 'data-testid': 'prompt-copy-btn' }, '复制提示词'),
                h('button', { type: 'button', className: 'rr-btn', onClick: function () { setModal(null) } }, '关闭')),
            },
              h('div', { className: 'rr-notice is-ok' }, '已针对 ' + p.selectedCount + ' 篇选中文献生成提示词（记录编号 ' + (p.analysisRecordId || p.analysisRecord?.id || '—') + '）。请复制下面内容，粘贴到 dsh 对话输入框并发送；模型会先调用 rr_get_candidates / rr_get_paper_details 读取真实元数据，再按要求输出。'),
              h('div', { className: 'rr-small' }, '引用编号：' + (p.refs || []).join('、')),
              h('textarea', { readOnly: true, className: 'rr-textarea', style: { fontFamily: 'ui-monospace,SFMono-Regular,Consolas,monospace', fontSize: 12, minHeight: 330, lineHeight: 1.55 }, value: p.prompt, 'data-testid': 'prompt-text', 'aria-label': 'AI 分析提示词' }),
              h('div', { className: 'rr-small' }, p.note || '模型输出仍需研究者核对原文；插件只保存提示词与选择范围，不保存模型输出。'))
          }
          if (modal.type === 'basis') {
            const p = modal.payload
            return h(Modal, {
              title: 'AI 分析依据 · 真实字段与证据等级',
              onClose: function () { setModal(null) },
              testid: 'basis-modal',
              footer: h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: function () { setModal(null) } }, '关闭'),
            },
              h('div', { className: 'rr-notice' }, '以下依据由插件直接读取已选文献的真实字段生成，未调用模型、未补造任何信息。生成时间：' + formatDateTime(p.generatedAt)),
              h('div', { className: 'rr-table-wrap' },
                h('table', { className: 'rr-table', style: { minWidth: 860 }, 'data-testid': 'basis-table' },
                  h('thead', null, h('tr', null, h('th', null, '编号'), h('th', null, '标题'), h('th', null, '状态'), h('th', null, '可依据字段'), h('th', null, '证据等级'), h('th', null, 'RAG / 来源'))),
                  h('tbody', null, (p.items || []).map(function (it) {
                    return h('tr', { key: it.ref },
                      h('td', null, h('span', { className: 'rr-code' }, it.ref)),
                      h('td', null, it.title, h('div', { className: 'rr-small' }, (it.authors || '—') + ' · ' + (it.year || '—') + (it.doi ? ' · ' + it.doi : ''))),
                      h('td', null, it.statusLabel, it.matchBasis ? h('div', { className: 'rr-small' }, it.matchBasis) : null),
                      h('td', null, it.fieldsPresent, it.hasAbstract ? h('div', { className: 'rr-small' }, '包含摘要，可用于初步判断') : h('div', { className: 'rr-small' }, '未提供摘要，仅题录级线索')),
                      h('td', null, h(Badge, { tone: it.evidenceLevel === '已有明确证据' ? 'ok' : it.evidenceLevel === '根据摘要初步判断' ? 'accent' : 'neutral' }, it.evidenceLevel)),
                      h('td', null, it.inRag ? '已进入 RAG' + (it.ragId ? '（' + it.ragId + '）' : '') : '未入库', h('div', { className: 'rr-small' }, it.batchId + ' · ' + it.sourceFile)))
                  })))),
              h('div', null,
                h('div', { className: 'rr-field-label', style: { marginBottom: 4 } }, '真实性规则（写入提示词）'),
                h('ul', { className: 'rr-ul' }, (p.rules || []).map(function (r, i) { return h('li', { key: i }, r) }))))
          }
          if (modal.type === 'confirm') {
            return h(Modal, {
              title: modal.title || '请确认', small: true, testid: 'confirm-modal',
              onClose: function () { setModal(null) },
              footer: h(React.Fragment, null,
                h('button', { type: 'button', className: 'rr-btn', onClick: function () { setModal(null) } }, '取消'),
                h('button', { type: 'button', className: 'rr-btn rr-btn-danger', onClick: async function () {
                  const fn = modal.onConfirm
                  setModal(null)
                  if (fn) await fn()
                }, 'data-testid': 'confirm-action' }, modal.confirmLabel || '确认')),
            },
              h('p', { className: 'rr-muted', style: { fontSize: 13, color: 'var(--dsw-alias-label-primary)', margin: 0, lineHeight: 1.7 } }, modal.message || ''))
          }
          return null
        }

        if (loading) {
          return h('div', { className: 'rr-root', 'data-testid': 'rr-loading' },
            h('style', null, STYLES),
            h('div', { className: 'rr-inner' },
              h('div', { className: 'rr-header' }, h('h1', { className: 'rr-title' }, 'ResearchRabbit 文献发现助手'), h('p', { className: 'rr-subtitle' }, lib?.demo ? '离线示例库 · 仅演示题录与去重，未提供全文或线上推荐' : '从种子论文到关联文献发现')),
              h('div', { className: 'rr-loading' }, '正在读取本机只读研究资料（候选、RAG 注册表）与插件状态…')))
        }

        if (fatal || !lib || !app) {
          return h('div', { className: 'rr-root', 'data-testid': 'rr-fatal' },
            h('style', null, STYLES),
            h('div', { className: 'rr-fatal' },
              h('h2', { style: { margin: 0, fontSize: 18 } }, 'ResearchRabbit 文献发现助手暂时无法加载'),
              h('p', { className: 'rr-muted', style: { margin: 0 } }, fatal || '插件尚未取得研究资料库或状态。'),
              h('p', { className: 'rr-small', style: { margin: 0 } }, '请确认 dsh 是通过已加载本插件的 profile 启动，并已重启服务；本消息不包含任何密钥或账户信息。'),
              h('button', { type: 'button', className: 'rr-btn rr-btn-primary', onClick: function () { window.location.reload() } }, '重新加载页面')))
        }

        const summary = app.summary
        const ctx = app.researchContext
        const tabs = [
          { num: '01', label: '种子文献', testid: 'tab-seeds' },
          { num: '02', label: '文献发现', testid: 'tab-discovery' },
          { num: '03', label: '去重与筛选', testid: 'tab-dedup' },
          { num: '04', label: '导出结果', testid: 'tab-export' },
          { num: '05', label: '使用说明', testid: 'tab-help' },
        ]
        const stats = [
          { key: 'existing', label: '已有文献数量', value: lib.counts.existing, sub: 'RAG 知识库 ' + lib.counts.rag + ' 篇 / ' + lib.counts.ragChunks + ' 片段' },
          { key: 'seeds', label: '已选种子论文数量', value: summary.seedCount, sub: lib.counts.existing + ' 篇候选 / ' + lib.counts.rag + ' 篇 RAG / 自定义' },
          { key: 'import', label: '本次导入数量', value: summary.importCount, sub: summary.currentBatch ? '最新批次 ' + summary.currentBatch.batchId : '尚未导入' },
          { key: 'new', label: '新增文献数量', value: summary.newCount, sub: summary.currentBatch ? '当前批次新增候选' : '尚未导入' },
          { key: 'duplicate', label: '重复文献数量', value: summary.duplicateCount, sub: '文件内部重复 + 已有文献' },
          { key: 'pending', label: '待人工核验数量', value: summary.pendingReviewCount, sub: '疑似重复，待人工确认' },
        ]

        return h('div', { className: 'rr-root', 'data-testid': 'rr-root' },
          h('style', null, STYLES),
          h('div', { className: 'rr-inner' },
            h('header', { className: 'rr-header', 'data-testid': 'rr-header' },
              h('div', { className: 'rr-title-row' },
                h('div', null,
                  h('h1', { className: 'rr-title' }, 'ResearchRabbit 文献发现助手'),
                  h('p', { className: 'rr-subtitle' }, lib?.demo ? '离线示例库 · 仅演示题录与去重，未提供全文或线上推荐' : '从种子论文到关联文献发现')),
                h('div', { className: 'rr-toolbar' },
                  h(Badge, { tone: 'ok', testid: 'host-connected' }, 'Host 已连接'),
                  h(Badge, { tone: 'neutral' }, 'v1.0.0'),
                  busy ? h(Badge, { tone: 'accent', testid: 'busy-indicator' }, '正在处理…') : null)),
              h('div', { className: 'rr-topic-row' },
                h('span', null, '当前研究主题：'),
                h('span', { className: 'rr-topic-chip', 'data-testid': 'topic-chip' }, ctx.topic),
                h('span', { className: 'rr-small' }, '题目：' + ctx.researchTitle)),
              h('div', { className: 'rr-disclaimer', 'data-testid': 'disclaimer' },
                h('span', { 'aria-hidden': 'true', style: { color: 'var(--rr-accent)', fontWeight: 700, flex: 'none' } }, 'i'),
                h('span', null, h('strong', null, '工具说明：'), ctx.disclaimer, ' 不调用 ResearchRabbit 未公开 API，不读取 Cookie/账号/密钥，不绕过登录或会员限制；不伪造其真实推荐或引用网络。'))),

            h('section', { className: 'rr-stats', 'aria-label': '真实数据统计', 'data-testid': 'stats' },
              stats.map(function (s) {
                const empty = s.value === null || s.value === undefined
                return h('div', { key: s.key, className: 'rr-stat' },
                  h('span', { className: 'rr-stat-label' }, s.label),
                  h('span', { className: 'rr-stat-value' + (empty ? ' is-empty' : ''), 'data-testid': 'stat-' + s.key }, empty ? '—' : String(s.value)),
                  h('span', { className: 'rr-stat-sub' }, s.sub))
              })),

            h('nav', { className: 'rr-tabs', role: 'tablist', 'aria-label': '工作台标签页', 'data-testid': 'tabs' },
              tabs.map(function (t, i) {
                return h('button', {
                  key: t.testid, type: 'button', role: 'tab', 'aria-selected': activeTab === i,
                  className: 'rr-tab' + (activeTab === i ? ' is-active' : ''),
                  onClick: function () { setActiveTab(i) }, 'data-testid': t.testid,
                }, h('span', { className: 'rr-tab-num' }, t.num), t.label)
              })),

            activeTab === 0 ? h(SeedsTab, { lib: lib, app: app, paperMap: paperMap, runAction: runAction, busy: busy, notify: notify, setModal: setModal, onExportSeeds: onExportSeeds, copyText: copyText }) : null,
            activeTab === 1 ? h(DiscoveryTab, { app: app, paperMap: paperMap, runAction: runAction, busy: busy, notify: notify, onExportSeeds: onExportSeeds, copyText: copyText, setActiveTab: setActiveTab, setFocusImport: setFocusImport }) : null,
            activeTab === 2 ? h(ImportDedupTab, { app: app, runAction: runAction, busy: busy, notify: notify, setModal: setModal, copyText: copyText, onExport: onExport, focusImport: focusImport }) : null,
            activeTab === 3 ? h(ExportTab, { app: app, busy: busy, onExport: onExport, runAction: runAction, notify: notify, setModal: setModal }) : null,
            activeTab === 4 ? h(HelpTab, { app: app, lib: lib, busy: busy, onExport: onExport, runAction: runAction, notify: notify, setModal: setModal }) : null,

            h('div', { className: 'rr-small', style: { textAlign: 'center', paddingTop: 2 } },
              'dsh-researchrabbit-assistant · 个人开发的 ResearchRabbit 辅助工具，通过标准文献文件进行数据交换 · 数据仅保存在本机 dsh 数据目录'),
            renderModal(),
            h(Toast, { toast: toast, onClose: function () { setToast(null) } })))
      }

      function apply(ctx) {
        ctx.slots.inject('main', function () {
          return ctx.slots.register(
            { name: 'main', key: APP_ID, inject: function () { return { workbench: true } } },
            ResearchRabbitApp
          )
        })
        ctx.slots.inject('sidebar.panellist', function () {
          return ctx.slots.register(
            {
              name: 'sidebar.panellist',
              id: APP_ID,
              order: 70,
              label: function () { return '文献发现' },
            },
            function WorkbenchIcon() {
              const size = 16
              return h('span', { title: 'ResearchRabbit 文献发现助手', style: { display: 'inline-flex', alignItems: 'center', justifyContent: 'center' } },
                h('svg', {
                  viewBox: '0 0 24 24', width: size, height: size, fill: 'none', stroke: 'currentColor',
                  strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true,
                },
                  h('title', null, 'ResearchRabbit 文献发现助手'),
                  h('path', { d: 'M8 9C6.3 7.4 5.7 5.2 6.6 3.5c1.9.2 3.3 1.8 3.8 3.7' }),
                  h('path', { d: 'M16 9c1.7-1.6 2.3-3.8 1.4-5.5-1.9.2-3.3 1.8-3.8 3.7' }),
                  h('path', { d: 'M12 7.7c-3 0-5 2.3-5 5.1 0 3.5 2.2 6.1 5 6.1s5-2.6 5-6.1c0-2.8-2-5.1-5-5.1z' }),
                  h('path', { d: 'M9.4 12.7h5.2M10 15.5h4' }),
                  h('circle', { cx: 10, cy: 11.4, r: 0.6, fill: 'currentColor', stroke: 'none' }),
                  h('circle', { cx: 14, cy: 11.4, r: 0.6, fill: 'currentColor', stroke: 'none' })))
            }
          )
        })
      }

      return { inject: ['slots'], apply: apply }
    }
  })
})()
