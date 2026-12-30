# -*- coding: utf-8 -*-
"""Additional real-browser test: BibTeX / RIS import through the real UI (local functional fixtures)."""
import json, os, re, subprocess, sys, threading, time, traceback
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

import shutil
import tempfile

PLUGIN = Path(__file__).resolve().parents[2]
DSH = os.environ.get('RR_TEST_DSH_BIN') or shutil.which('dsh')
DSH_HOME = os.environ.get('RR_TEST_DSH_HOME')
if not DSH or not DSH_HOME or not Path(DSH_HOME).is_dir():
    raise SystemExit('请先安装 dsh 并设置 RR_TEST_DSH_HOME 指向已安装此插件的独立测试 profile。')
DSH_HOME = str(Path(DSH_HOME).resolve())
PORT = '3199'
EVID = PLUGIN / 'tests' / 'e2e-output'
LOGS = EVID / 'test-logs'
SHOTS = EVID / 'screenshots'
FIX = PLUGIN / 'tests' / 'fixtures'
for directory in (LOGS, SHOTS):
    directory.mkdir(parents=True, exist_ok=True)
# Never touch the profile's saved data. Reuse a unique test directory only across this run's restart.
TEST_STATE = tempfile.TemporaryDirectory(prefix='rr-state-')
STATE_FILE = Path(TEST_STATE.name) / 'state.json'
CHECKS = []
ERRORS = []
CONSOLE = []

def check(cid, name, cond, detail=''):
    ok = bool(cond)
    CHECKS.append({'id': cid, 'name': name, 'passed': ok, 'detail': str(detail)[:1000]})
    print(('PASS' if ok else 'FAIL'), cid, name, detail)

def sanitize(s):
    return re.sub(r'token=[^\s&]+', 'token=[REDACTED]', str(s))

def read_of(page, testid):
    return page.locator('[data-testid="' + testid + '"]').inner_text()

def clear_toasts(page):
    try:
        for b in page.locator('[data-testid="toast"] .rr-modal-close').all():
            b.click()
        page.wait_for_timeout(200)
    except Exception:
        pass

def dismiss_login(page):
    for _ in range(14):
        ok = page.evaluate("""() => {
            const d = [...document.querySelectorAll('[role="dialog"]')].find(x => (x.getAttribute('aria-label')||'') === '开始使用' || (x.innerText||'').includes('开始使用'));
            if (!d) return false;
            const b = d.querySelector('button[aria-label="关闭"]'); if (!b) return false; b.click(); return true;
        }""")
        if ok:
            page.wait_for_timeout(450)
            return True
        page.wait_for_timeout(450)
    return False

def open_plugin(page):
    page.wait_for_function("""() => [...document.querySelectorAll('nav button')].some(b => (b.innerText||'').includes('文献发现'))""", timeout=35000)
    page.evaluate("""() => { const e=[...document.querySelectorAll('nav button')].find(b => (b.innerText||'').includes('文献发现')); e.click() }""")
    page.locator('[data-testid="rr-root"]').wait_for(state='visible', timeout=20000)
    page.wait_for_timeout(700)

def do_import(page, path, expect_id=''):
    page.locator('[data-testid="file-input"]').set_input_files(str(path))
    page.locator('[data-testid="import-preview"]').wait_for(state='visible', timeout=20000)
    page.wait_for_function("""() => { const e=document.querySelector('[data-testid="preview-flow"]'); return e && e.textContent.includes('新增候选') }""", timeout=20000)
    flow = re.sub(r'\s+', '', read_of(page, 'preview-flow'))
    page.locator('[data-testid="commit-import"]').click()
    page.locator('[data-testid="dedup-results"]').wait_for(state='visible', timeout=20000)
    page.wait_for_timeout(900)
    return flow

def main():
    report = {'startedAt': datetime.now(timezone.utc).isoformat(), 'checks': CHECKS, 'errors': ERRORS}
    proc = None
    try:
        env = dict(os.environ, RESEARCHRABBIT_STATE_DIR=TEST_STATE.name, RESEARCHRABBIT_DATA_ROOT=str(PLUGIN / 'demo')); env['DSH_HOME'] = DSH_HOME; env.pop('DEEPSEEK_API_KEY', None)
        proc = subprocess.Popen([DSH, 'web', '--no-open', '--port', PORT, '--trusted-host', 'dsh-classroom.local'], cwd=DSH_HOME, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        box = {'url': None, 'lines': []}
        def rd():
            for line in proc.stdout:
                box['lines'].append(line.rstrip())
                m = re.search(r'(http://127\.0\.0\.1:' + PORT + r'/\?token=[^\s]+)', line)
                if m and not box['url']:
                    box['url'] = m.group(1)
        threading.Thread(target=rd, daemon=True).start()
        for _ in range(320):
            if box['url'] or proc.poll() is not None:
                break
            time.sleep(0.25)
        (LOGS / 'dsh-startup-formats-sanitized.log').write_text('\n'.join(sanitize(l) for l in box['lines']) + '\n', encoding='utf-8')
        if not box['url']:
            raise RuntimeError('dsh did not start')
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width': 1600, 'height': 1000})
            page.on('console', lambda m: CONSOLE.append(m.text[:300]) if m.type == 'error' else None)
            page.on('pageerror', lambda e: ERRORS.append(str(e)[:400]))
            page.goto(box['url'], wait_until='domcontentloaded', timeout=60000)
            dismiss_login(page)
            open_plugin(page)
            page.locator('[data-testid="tab-dedup"]').click()
            page.locator('[data-testid="import-card"]').wait_for(state='visible')

            # 1) 真实 R12/R13 BibTeX：已有文献 + RAG 标记，不新增
            flow = do_import(page, PLUGIN / 'demo' / 'seeds.bib')
            table = read_of(page, 'dedup-table')
            check('FMT-BIB-REAL-01', '真实 ResearchRabbit-R12-R13.bib 通过 UI 导入并识别为已有文献 + RAG', '已有文献2篇' in flow and '新增候选0篇' in flow and 'R12' in table and 'R13' in table and read_of(page, 'stat-import') == '2' and read_of(page, 'stat-new') == '0', flow)
            check('FMT-BIB-REAL-02', 'R12/R13 导入结果表含匹配编号 P0202/P0040 与 RAG 信息', 'P0202' in table and 'P0040' in table and 'R13' in table)

            # 2) BibTeX 测试夹具（中文/英文、特殊字符、多行摘要）→ RR001/RR002
            bib_flow = do_import(page, FIX / 'LOCAL_TEST_ONLY_rr_import.bib')
            table2 = read_of(page, 'dedup-table')
            check('FMT-BIB-01', 'BibTeX 测试夹具通过 UI 导入：2 条全新候选 RR001/RR002', '新增候选2篇' in bib_flow and 'RR001' in table2 and 'RR002' in table2, bib_flow)
            check('FMT-BIB-02', 'BibTeX 中文标题正确显示、英文特殊字符题名正常', '【本地功能测试夹具】居民收入、消费结构升级与 Aging 研究' in table2 and 'LOCAL TEST FIXTURE: Income & Consumption Upgrading Test Record' in table2)
            check('FMT-BIB-03', 'BibTeX 多行摘要被完整读取', '多行摘要拼合' not in table2)
            page.locator('[data-testid="row-detail-btn-RR001"]').click()
            page.locator('[data-testid="detail-panel-RR001"]').wait_for(state='visible')
            dtext = read_of(page, 'detail-panel-RR001')
            check('FMT-BIB-04', 'BibTeX 摘要与引号/&/% 转义还原正确', '双引号 "quote"' in dtext and '& 符号' in dtext and '100% 测试' in dtext)
            page.locator('[data-testid="row-detail-btn-RR001"]').click()

            # 3) RIS 测试夹具 → RR003/RR004
            ris_flow = do_import(page, FIX / 'LOCAL_TEST_ONLY_rr_import.ris')
            table3 = read_of(page, 'dedup-table')
            check('FMT-RIS-01', 'RIS 测试夹具通过 UI 导入：2 条全新候选 RR003/RR004', '新增候选2篇' in ris_flow and 'RR003' in table3 and 'RR004' in table3, ris_flow)
            check('FMT-RIS-02', 'RIS 中文标题与多行摘要正常显示', '【本地功能测试夹具】居民收入与消费结构升级 RIS 记录' in table3)
            page.locator('[data-testid="row-detail-btn-RR003"]').click()
            page.locator('[data-testid="detail-panel-RR003"]').wait_for(state='visible')
            dtext3 = read_of(page, 'detail-panel-RR003')
            check('FMT-RIS-03', 'RIS 多行摘要拼合正常', '多行摘要拼合。' in dtext3 and '第二行仍然只是测试数据' in dtext3)
            check('FMT-BIB-05', '多批次切换器出现且当前为第 3 批次', page.locator('[data-testid="batch-select"]').count() == 1 and 'B0003' in read_of(page, 'batch-select'), read_of(page, 'batch-select'))
            clear_toasts(page)
            page.evaluate("""() => { const r=document.querySelector('.rr-root'); const e=document.querySelector('[data-testid="dedup-results"]'); if(r&&e) r.scrollTop = e.getBoundingClientRect().top - r.getBoundingClientRect().top + r.scrollTop - 12 }""")
            page.wait_for_timeout(350)
            page.screenshot(path=str(SHOTS / '11_bibtex_ris_import_evidence.png'), full_page=False)

            # 清理插件自己的数据
            page.locator('[data-testid="tab-help"]').click()
            page.locator('[data-testid="help-clear-all"]').click()
            page.locator('[data-testid="confirm-action"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-import"]')?.textContent === '—' && document.querySelector('[data-testid="stat-seeds"]')?.textContent === '2'""", timeout=15000)
            check('FMT-CLEAN-01', '格式验收后清空插件自身演示数据', read_of(page, 'stat-import') == '—')
            browser.close()
    except Exception as e:
        ERRORS.append('EXCEPTION: ' + str(e) + '\n' + traceback.format_exc()[-1500:])
        print('EXCEPTION', e); traceback.print_exc()
    finally:
        if proc:
            subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
            time.sleep(1.0)
        report['finishedAt'] = datetime.now(timezone.utc).isoformat()
        report['total'] = len(CHECKS); report['passed'] = sum(1 for c in CHECKS if c['passed']); report['failed'] = report['total'] - report['passed']
        report['consoleErrors'] = CONSOLE
        (LOGS / 'formats-e2e-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('SUMMARY', report['passed'], '/', report['total'], 'errors', len(ERRORS), 'console', len(CONSOLE))
        for e in ERRORS:
            print('ERROR', e[:500])

if __name__ == '__main__':
    main()
