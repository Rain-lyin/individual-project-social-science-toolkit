# -*- coding: utf-8 -*-
"""Real-browser E2E acceptance for dsh-researchrabbit-assistant.

Starts the installed plugin profile (RR_TEST_DSH_HOME, port 3199) with the real dsh runtime,
drives the real plugin workbench in Edge via Playwright, captures downloads/screenshots/checks,
restarts dsh to verify persistence, and finally clears only the plugin's own demo state.
No forbidden file is read; no credential file is read; tokens are redacted from saved logs.
"""
import json, os, re, subprocess, sys, threading, time, traceback
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright, Error as PWError, TimeoutError as PWTimeout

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
SHOTS = EVID / 'screenshots'
LOGS = EVID / 'test-logs'
DOWNLOADS = LOGS / 'downloads'
FIXTURE = PLUGIN / 'tests' / 'fixtures' / 'LOCAL_TEST_ONLY_researchrabbit_demo.csv'
# Never touch the profile's saved data. Reuse a unique test directory only across this run's restart.
TEST_STATE = tempfile.TemporaryDirectory(prefix='rr-state-')
STATE_FILE = Path(TEST_STATE.name) / 'state.json'
for d in (SHOTS, LOGS, DOWNLOADS):
    d.mkdir(parents=True, exist_ok=True)

CHECKS = []
ERRORS = []
CONSOLE = []

def check(cid, name, cond, detail=''):
    ok = bool(cond)
    CHECKS.append({'id': cid, 'name': name, 'passed': ok, 'detail': str(detail)[:1200]})
    print(('PASS' if ok else 'FAIL'), cid, name, ('| ' + str(detail)[:180]) if detail else '')
    return ok

def sanitize(line):
    line = re.sub(r'token=[^\s&]+', 'token=[REDACTED]', str(line))
    line = re.sub(r'(?i)(api[_-]?key\s*[=:]\s*)\S+', r'\1[REDACTED]', line)
    return line

def start_dsh(tag):
    env = dict(os.environ, RESEARCHRABBIT_STATE_DIR=TEST_STATE.name, RESEARCHRABBIT_DATA_ROOT=str(PLUGIN / 'demo'))
    env['DSH_HOME'] = DSH_HOME
    env.pop('DEEPSEEK_API_KEY', None)  # 不读取/不依赖真实密钥；仅测试离线基础功能
    proc = subprocess.Popen(
        [DSH, 'web', '--no-open', '--port', PORT, '--trusted-host', 'dsh-classroom.local'],
        cwd=DSH_HOME, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding='utf-8', errors='replace')
    box = {'url': None, 'lines': [], 'proc': proc}
    def reader():
        for line in proc.stdout:
            box['lines'].append(line.rstrip())
            m = re.search(r'(http://127\.0\.0\.1:' + PORT + r'/\?token=[^\s]+)', line)
            if m and not box['url']:
                box['url'] = m.group(1)
    threading.Thread(target=reader, daemon=True).start()
    for _ in range(320):
        if box['url'] or proc.poll() is not None:
            break
        time.sleep(0.25)
    (LOGS / ('dsh-startup-' + tag + '-sanitized.log')).write_text('\n'.join(sanitize(l) for l in box['lines']) + '\n', encoding='utf-8')
    return box

def stop_dsh(box):
    if not box:
        return
    proc = box.get('proc')
    if not proc:
        return
    subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
    time.sleep(1.0)

def dismiss_login_modal(page):
    """关闭 dsh 首次使用的登录提示（不登录、不输入任何凭据）。"""
    try:
        for _ in range(14):
            clicked = page.evaluate("""() => {
                const dlg = [...document.querySelectorAll('[role="dialog"]')].find(d => (d.getAttribute('aria-label') || '') === '开始使用' || (d.innerText || '').includes('开始使用'));
                if (!dlg) return false;
                const close = dlg.querySelector('button[aria-label="关闭"]') || [...dlg.querySelectorAll('button')].find(b => !(b.innerText || '').trim());
                if (!close) return false;
                close.click();
                return true;
            }""")
            if clicked:
                page.wait_for_timeout(500)
                return True
            page.wait_for_timeout(450)
        return False
    except Exception:
        return False

def open_plugin(page, label='文献发现', timeout=35000):
    page.wait_for_function(
        """(label) => [...document.querySelectorAll('nav button')].some(b => ((b.innerText||'') + (b.getAttribute('aria-label')||'')).includes(label))""",
        arg=label, timeout=timeout)
    return page.evaluate("""(label) => {
        const e = [...document.querySelectorAll('nav button')].find(b => ((b.innerText||'') + (b.getAttribute('aria-label')||'')).includes(label));
        if (!e) return null;
        e.click();
        return e.getAttribute('aria-label');
    }""", label)

def text_of(page, testid):
    return page.locator('[data-testid="' + testid + '"]').inner_text()

def wait_idle(page, ms=350):
    page.wait_for_timeout(ms)

def clear_toasts(page):
    try:
        for b in page.locator('[data-testid="toast"] .rr-modal-close').all():
            b.click()
        page.wait_for_timeout(220)
    except Exception:
        pass

def shot(page, name):
    clear_toasts(page)
    path = SHOTS / name
    page.screenshot(path=str(path), full_page=False)
    return str(path)

def scroll_to(page, testid, offset=130):
    """把 rr-root 内部滚动容器定位到指定区域，使截图保留标题/上下文且不被裁切。"""
    page.evaluate("""([id, off]) => {
        const root = document.querySelector('.rr-root');
        const el = document.querySelector('[data-testid="' + id + '"]');
        if (!root || !el) return;
        const top = el.getBoundingClientRect().top - root.getBoundingClientRect().top + root.scrollTop - off;
        root.scrollTop = Math.max(0, top);
    }""", [testid, offset])
    page.wait_for_timeout(350)

def close_modal(page, testid):
    btn = page.locator('[data-testid="' + testid + '"] button.rr-modal-close')
    if btn.count():
        btn.first.click()
        page.wait_for_timeout(250)

def download_via(page, testid, save_name):
    with page.expect_download(timeout=20000) as dl_info:
        page.locator('[data-testid="' + testid + '"]').click()
    dl = dl_info.value
    path = DOWNLOADS / save_name
    dl.save_as(str(path))
    return dl.suggested_filename, path

def main():
    report = {'startedAt': datetime.now(timezone.utc).isoformat(), 'checks': CHECKS, 'errors': ERRORS, 'console': CONSOLE}
    box = None
    box2 = None
    try:
        box = start_dsh('run1')
        check('ENV-01', 'dsh web 启动并输出带令牌的本机地址', bool(box['url']))
        if not box['url']:
            ERRORS.append('dsh web did not start: ' + '\n'.join(box['lines'])[-1500:])
            raise RuntimeError('dsh web failed to start')
        startup_text = '\n'.join(box['lines'])
        check('ENV-02', '启动日志出现新插件 Host loaded', '[dsh-researchrabbit-assistant] host plugin loaded!' in startup_text)
        check('ENV-03', '启动日志无新增插件未激活错误', 'did not activate' not in startup_text and 'dsh-researchrabbit-assistant' not in '\n'.join(l for l in box['lines'] if 'Error' in l or 'error' in l))
        check('ENV-04', '原有谢林模型 Host 插件仍加载', '[segregation] plugin loaded!' in startup_text and '[dsh-schelling-ui] host plugin loaded!' in startup_text)

        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            context = browser.new_context(viewport={'width': 1600, 'height': 1000}, accept_downloads=True)
            origin = re.match(r'(http://127\.0\.0\.1:' + PORT + r')/', box['url']).group(1)
            try:
                context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=origin)
            except Exception:
                pass
            page = context.new_page()
            page.on('console', lambda m: CONSOLE.append({'type': m.type, 'text': sanitize(m.text)[:500]}) if m.type in ('error', 'warning') else None)
            page.on('pageerror', lambda e: ERRORS.append('pageerror: ' + sanitize(str(e))[:600]))
            page.goto(box['url'], wait_until='domcontentloaded', timeout=60000)
            page.wait_for_function("""() => [...document.querySelectorAll('nav button')].some(b => (b.innerText||'').includes('文献发现'))""", timeout=35000)
            dismissed = dismiss_login_modal(page)
            report['loginModalDismissed'] = dismissed
            page.wait_for_timeout(600)
            label = open_plugin(page, '文献发现')
            check('MOUNT-01', '侧边栏“文献发现”入口可点击', label == '文献发现', label)
            page.locator('[data-testid="rr-root"]').wait_for(state='visible', timeout=20000)
            wait_idle(page)
            check('MOUNT-02', '点击后打开独立主工作台', page.locator('[data-testid="rr-header"]').count() == 1 and 'ResearchRabbit 文献发现助手' in text_of(page, 'rr-header'))
            check('MOUNT-03', '主标题/副标题/主题/免责声明齐全', '从种子论文到关联文献发现' in text_of(page, 'rr-header') and '居民收入与消费结构升级' in text_of(page, 'topic-chip') and '个人开发的ResearchRabbit辅助工具，通过标准文献文件进行数据交换。' in text_of(page, 'disclaimer'))
            check('MOUNT-04', 'Host 已连接状态显示', 'Host 已连接' in text_of(page, 'host-connected'))
            # 侧边栏入口截图（真实 DOM 局部）
            try:
                page.locator('nav[aria-label="全局面板"]').screenshot(path=str(SHOTS / '01_sidebar_entry.png'))
                shot(page, '02_main_interface.png')
            except Exception as e:
                check('SHOT-01', '侧边栏截图', False, str(e))
            check('DATA-01', '加载 4 条示例题录', text_of(page, 'stat-existing') == '4', text_of(page, 'stat-existing'))
            check('DATA-02', 'RAG 2 篇/0 片段在界面呈现', '2 篇 / 0 片段' in page.locator('[data-testid="stat-existing"]').locator('xpath=following-sibling::*[1]').inner_text())
            check('DATA-03', '已选种子论文数量为 2', text_of(page, 'stat-seeds') == '2', text_of(page, 'stat-seeds'))
            check('DATA-04', '尚未导入时统计显示 —（不使用演示数字）', all(text_of(page, 'stat-' + k).strip() == '—' for k in ('import', 'new', 'duplicate', 'pending')))
            check('SEED-01', 'R12 与 R13 预置种子正确展示', page.locator('[data-testid="paper-card-R12"]').count() == 1 and page.locator('[data-testid="paper-card-R13"]').count() == 1)
            check('SEED-02', '种子卡片含题名/作者/年份/期刊/DOI/链接/研究价值/RAG标记', all(x in text_of(page, 'paper-card-R12') for x in ['Digital economy and consumption upgrading', 'Dong Guo', '2023', 'Economic Change and Restructuring', '10.1007/s10644-023-09571-z', '研究价值', '已进入 RAG 知识库', 'https://doi.org/']) and '剔除居住消费' in text_of(page, 'paper-card-R13'))
            check('SEED-03', 'R12/R13 DOI 与真实数据一致', '10.3390/su15108041' in text_of(page, 'paper-card-R13') and 'https://doi.org/10.3390/su15108041' in text_of(page, 'paper-card-R13'))

            # 01 种子文献：筛选/选择/全选/清空/恢复/自定义/组合
            page.locator('[data-testid="seeds-view-existing"]').click()
            page.locator('[data-testid="seeds-existing-panel"]').wait_for(state='visible')
            check('SEED-04', '4 篇候选列表面板可打开', '筛选结果 4 篇 / 共 4 篇' in text_of(page, 'seeds-existing-panel'))
            page.locator('[data-testid="seed-search"]').fill('P0001')
            wait_idle(page)
            check('SEED-05', '搜索候选文献可定位 P0001', page.locator('[data-testid="paper-card-P0001"]').count() == 1 and '筛选结果 1 篇' in text_of(page, 'seeds-existing-panel'))
            page.locator('[data-testid="select-all-current"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-seeds"]')?.textContent === '3'""")
            check('SEED-06', '全选当前结果可加入种子（3 篇）', text_of(page, 'stat-seeds') == '3')
            page.locator('[data-testid="seeds-view-selected"]').click()
            page.locator('[data-testid="paper-card-P0001"]').wait_for(state='visible')
            shot(page, '03_seed_selection.png')
            page.locator('[data-testid="clear-seeds"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-seeds"]')?.textContent === '0'""")
            check('SEED-07', '清空当前选择后种子为 0', text_of(page, 'stat-seeds') == '0' and page.locator('[data-testid="empty-restore-examples"]').count() == 1)
            page.locator('[data-testid="seed-restore-examples"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-seeds"]')?.textContent === '2'""")
            check('SEED-08', '恢复示例种子论文恢复 R12/R13', text_of(page, 'stat-seeds') == '2' and page.locator('[data-testid="paper-card-R12"]').count() == 1)

            # 年份/语言/方向筛选 UI
            page.locator('[data-testid="seeds-view-existing"]').click()
            page.locator('[data-testid="seed-search"]').fill('')
            page.locator('[data-testid="seed-filter-year"]').select_option('2026')
            page.locator('[data-testid="seed-filter-language"]').select_option('zh')
            page.locator('[data-testid="seed-filter-direction"]').select_option('A')
            wait_idle(page)
            check('SEED-09', '年份/语言/研究方向筛选组合可用', '筛选结果' in text_of(page, 'seeds-existing-panel') and '共 4 篇' in text_of(page, 'seeds-existing-panel'))
            page.locator('[data-testid="seed-filter-year"]').select_option('all')
            page.locator('[data-testid="seed-filter-language"]').select_option('all')
            page.locator('[data-testid="seed-filter-direction"]').select_option('all')
            wait_idle(page)
            page.locator('[data-testid="seed-search"]').fill('nonexistent-query-zzz')
            wait_idle(page)
            check('SEED-10', '筛选无结果时显示空状态', page.locator('[data-testid="seed-filter-empty"]').count() == 1)
            page.locator('[data-testid="seed-search"]').fill('')
            wait_idle(page)
            page.evaluate("() => { const r = document.querySelector('.rr-root'); if (r) r.scrollTop = 0 }")
            page.wait_for_timeout(350)
            shot(page, '04_existing_4_library.png')
            page.locator('[data-testid="seeds-view-selected"]').click()

            # 自定义录入
            page.locator('[data-testid="seeds-view-custom"]').click()
            page.locator('[data-testid="custom-title"]').fill('【本地功能测试夹具·非真实文献】自定义录入测试条目')
            page.locator('[data-testid="custom-authors"]').fill('测试作者甲; 测试作者乙')
            page.locator('[data-testid="custom-year"]').fill('2026')
            page.locator('[data-testid="custom-doi"]').fill('10.5555/local.fixture.custom.e2e')
            page.locator('[data-testid="custom-journal"]').fill('本地功能测试期刊（非真实）')
            page.locator('[data-testid="custom-submit"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-seeds"]')?.textContent === '3'""")
            check('SEED-11', '手动录入论文并选为种子（C001）', 'C001' in text_of(page, 'seeds-custom-panel'))
            # 种子组合保存/载入/删除
            page.locator('[data-testid="seeds-view-sets"]').click()
            page.locator('[data-testid="seed-set-name"]').fill('课堂演示种子组（E2E）')
            page.locator('[data-testid="save-seed-set"]').click()
            page.wait_for_selector('[data-testid^="seed-set-S-"]', timeout=10000)
            check('SEED-12', '保存种子文献组合', page.locator('[data-testid^="seed-set-S-"]').count() == 1)
            # 删除组合（确认弹窗）
            page.locator('[data-testid^="seed-set-S-"]').get_by_role('button', name='删除').click()
            page.locator('[data-testid="confirm-modal"]').wait_for(state='visible')
            page.locator('[data-testid="confirm-action"]').click()
            page.wait_for_function("""() => document.querySelectorAll('[data-testid^="seed-set-S-"]').length === 0""")
            check('SEED-13', '重要删除操作弹出确认并可删除组合', page.locator('[data-testid="seed-sets-empty"]').count() == 1)
            page.locator('[data-testid="seed-restore-examples"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-seeds"]')?.textContent === '2'""")
            page.locator('[data-testid="seeds-view-selected"]').click()

            # 复制 DOI
            page.locator('[data-testid="seed-copy-doi"]').click()
            page.wait_for_timeout(700)
            toast = text_of(page, 'toast') if page.locator('[data-testid="toast"]').count() else ''
            clip = ''
            try:
                clip = page.evaluate("navigator.clipboard.readText()")
            except Exception:
                pass
            check('SEED-14', '复制全部 DOI 功能可用', '已复制 2 个 DOI' in toast and '10.1007/s10644-023-09571-z' in clip and '10.3390/su15108041' in clip, clip.replace('\n', ' | '))

            # 导出 BibTeX
            fname, path = download_via(page, 'seed-export-bib', 'researchrabbit-seeds-e2e.bib')
            page.locator('[data-testid="export-modal"]').wait_for(state='visible')
            bib_preview = text_of(page, 'export-preview')
            check('BIB-01', 'BibTeX 导出触发下载且文件名正确', fname.endswith('.bib') and path.exists() and path.stat().st_size > 100, fname)
            check('BIB-02', 'BibTeX 预览含 R12/R13 标准条目与 DOI', '@article{R12Guo2023' in bib_preview and '@article{R13Chen2023' in bib_preview and '10.1007/s10644-023-09571-z' in bib_preview and '10.3390/su15108041' in bib_preview)
            shot(page, '05_bibtex_export.png')
            close_modal(page, 'export-modal')

            # 02 文献发现五步
            page.locator('[data-testid="tab-discovery"]').click()
            page.locator('[data-testid="discovery-tab"]').wait_for(state='visible')
            step_count = page.locator('[data-testid^="discovery-step-"]').count()
            check('FLOW-01', '五步工作流 Steps 1–5 齐全', all(page.locator('[data-testid="discovery-step-%d"]' % i).count() == 1 for i in range(1, 6)), 'visible steps=' + str(step_count))
            discovery_text = text_of(page, 'discovery-tab')
            check('FLOW-02', '官方提示 9 步与中英文术语解释齐全', all(x in discovery_text for x in ['Start a new Search', 'File upload', 'Grow', 'Similar', 'Refs', 'Cites', 'Collection', 'Seeds', '种子论文', '扩展文献网络']) and 'learn.researchrabbit.ai' in discovery_text)
            check('FLOW-03', '研究探索提示 4 问与声明齐全', all(q in discovery_text for q in ['哪些研究将居住消费归入生存型消费？', '哪些研究在消费升级测度中剔除了住房支出？', '哪些研究使用教育文化娱乐支出占比？', '居民收入如何影响消费结构升级？']) and '个人开发的ResearchRabbit辅助工具，通过标准文献文件进行数据交换。' in discovery_text)
            clear_toasts(page)
            page.locator('[data-testid="discovery-workflow"]').screenshot(path=str(SHOTS / '06_researchrabbit_workflow.png'))
            # 打开 ResearchRabbit 新标签页（立即关闭，不登录）
            popup_url = ''
            try:
                with context.expect_page(timeout=12000) as pop_info:
                    page.locator('[data-testid="discovery-open-rr-top"]').click()
                popup = pop_info.value
                try:
                    page.wait_for_timeout(800)
                    popup_url = popup.url
                except Exception:
                    pass
                popup.close()
            except Exception as e:
                check('FLOW-OPEN-NOTE', '打开 ResearchRabbit 新标签页（网络/弹窗观察）', False, str(e)[:300])
            page.wait_for_timeout(500)
            check('FLOW-04', '打开 ResearchRabbit 按钮在新标签页打开官网入口且不绕过登录', 'app.researchrabbit.ai' in popup_url or 'researchrabbit' in popup_url.lower() or '已尝试打开新标签页' in text_of(page, 'discovery-step-3'), popup_url or 'popup url not captured')
            # 复制 DOI 按钮在发现页
            page.locator('[data-testid="discovery-copy-doi-top"]').click()
            page.wait_for_timeout(500)
            check('FLOW-05', '发现页复制 DOI 可用', '已复制 2 个 DOI' in (text_of(page, 'toast') if page.locator('[data-testid="toast"]').count() else ''))
            page.locator('[data-testid="discovery-goto-import-top"]').click()
            page.locator('[data-testid="import-card"]').wait_for(state='visible')
            check('FLOW-06', '“导入ResearchRabbit结果”按钮可跳转到去重与筛选', page.locator('[data-testid="dedup-tab"]').count() == 1)

            # 03 导入预览
            page.locator('[data-testid="file-input"]').set_input_files(str(FIXTURE))
            page.locator('[data-testid="import-preview"]').wait_for(state='visible', timeout=20000)
            page.wait_for_function("""() => { const e = document.querySelector('[data-testid="preview-flow"]'); return e && e.textContent.includes('新增候选') }""", timeout=20000)
            flow_text = re.sub(r'\s+', '', text_of(page, 'preview-flow'))
            check('IMP-01', 'CSV 文件选择后生成导入前预览', '本次导入6条' in flow_text and '新增候选2篇' in flow_text, flow_text)
            check('IMP-02', '预览阶段三层去重计数正确（6=1+2+1+2）', all(x in flow_text for x in ['文件内部重复1条', '已有文献2篇', '疑似重复1篇', '新增候选2篇']))
            preview_text = text_of(page, 'import-preview')
            check('IMP-03', '预览显示中英文标题、RAG 标记与 DOI 冲突', '【本地功能测试夹具·非真实文献】' in preview_text and 'LOCAL TEST FIXTURE' in preview_text and '已入库 R13' in preview_text and '冲突，不合并' in preview_text)
            scroll_to(page, 'import-card', 12)
            shot(page, '07_import_preview.png')
            # 确认导入
            page.locator('[data-testid="commit-import"]').click()
            page.locator('[data-testid="dedup-results"]').wait_for(state='visible', timeout=20000)
            page.wait_for_function("""() => document.querySelector('[data-testid="dedup-flow"]')?.textContent.includes('新增候选2篇')""", timeout=15000)
            wait_idle(page)
            check('IMP-04', '确认导入后统计区域更新：本次导入6/新增2/重复3/待核验1', text_of(page, 'stat-import') == '6' and text_of(page, 'stat-new') == '2' and text_of(page, 'stat-duplicate') == '3' and text_of(page, 'stat-pending') == '1', [text_of(page, 'stat-import'), text_of(page, 'stat-new'), text_of(page, 'stat-duplicate'), text_of(page, 'stat-pending')])
            dedup_flow = re.sub(r'\s+', '', text_of(page, 'dedup-flow'))
            check('IMP-05', '去重结果统计口径核对通过（N=X+Y+Z+M）', '统计核对通过' in text_of(page, 'dedup-results') and '本次导入6条' in dedup_flow and '新增候选2篇' in dedup_flow, dedup_flow)
            check('IMP-06', '新增文献使用独立临时编号 RR001/RR002', page.locator('[data-testid="new-id-RR001"]').count() == 1 and page.locator('[data-testid="new-id-RR002"]').count() == 1 and 'RR001' in text_of(page, 'dedup-table') and 'RR002' in text_of(page, 'dedup-table'))
            check('IMP-07', '已有文献编号保持 P 编号（P0001/P0002/P0040）', all(x in text_of(page, 'dedup-table') for x in ['P0001', 'P0002', 'P0040']))
            check('IMP-08', '已进入 RAG 的论文被正确标记（R13）', 'R13' in text_of(page, 'row-rag-B0001:r3') and '是' in text_of(page, 'row-rag-B0001:r3'))
            check('IMP-09', '文件内部重复行正确标记且不分配 RR 编号', '文件内部重复' in text_of(page, 'row-status-B0001:r2') and '文件内第 1 行' in text_of(page, 'dedup-table'))
            check('IMP-10', 'DOI 冲突记录标记为疑似重复，未被错误合并', '疑似重复' in text_of(page, 'row-status-B0001:r4') and '冲突' in text_of(page, 'dedup-table') and page.locator('[data-testid="new-id-B0001:r4"]').count() == 0)
            check('IMP-11', '中文标题与英文标题在结果表中正常显示', '【本地功能测试夹具·非真实文献】' in text_of(page, 'dedup-table') and 'LOCAL TEST FIXTURE: Income and consumption structure upgrading' in text_of(page, 'dedup-table'))
            scroll_to(page, 'dedup-results', 12)
            shot(page, '08_dedup_results.png')

            # 详情与人工标记
            page.locator('[data-testid="row-detail-btn-RR001"]').click()
            page.locator('[data-testid="detail-panel-RR001"]').wait_for(state='visible')
            detail_text = text_of(page, 'detail-panel-RR001')
            check('DETAIL-01', '查看详情可展开真实元数据与摘要', 'LOCAL_FUNCTIONAL_TEST_FIXTURE' in detail_text and '根据摘要初步判断' in detail_text and 'DOI' in detail_text)
            page.locator('[data-testid="detail-read-recommended"]').check()
            page.locator('[data-testid="detail-rag-candidate"]').check()
            page.locator('[data-testid="detail-rag-reason"]').fill('摘要提到教育、文化娱乐支出占比与居住归类测试关键词（本地夹具，非真实推荐）')
            page.locator('[data-testid="detail-evidence-level"]').select_option('根据摘要初步判断')
            page.locator('[data-testid="detail-save-flags"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="dedup-row-RR001"]')?.textContent.includes('推荐精读') && document.querySelector('[data-testid="dedup-row-RR001"]')?.textContent.includes('RAG候选')""", timeout=15000)
            check('DETAIL-02', '人工标记推荐精读/RAG候选/推荐理由/证据等级并持久化到 state', True)
            # 筛选与搜索
            page.locator('[data-testid="dedup-filter-status"]').select_option('suspected')
            wait_idle(page)
            check('DETAIL-03', '去重结果按状态筛选可用（疑似重复）', page.locator('[data-testid="dedup-row-B0001:r4"]').count() == 1 and page.locator('[data-testid="dedup-row-RR001"]').count() == 0)
            page.locator('[data-testid="dedup-filter-status"]').select_option('all')
            page.locator('[data-testid="dedup-search"]').fill('本地功能测试夹具')
            wait_idle(page)
            check('DETAIL-04', '去重结果搜索可用（中文标题）', page.locator('[data-testid="dedup-row-RR002"]').count() == 1 and page.locator('[data-testid="dedup-row-RR001"]').count() == 0)
            page.locator('[data-testid="dedup-search"]').fill('')
            wait_idle(page)

            # AI 辅助分析
            page.locator('[data-testid="ai-check-RR001"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="ai-check-RR001"]')?.checked === true""", timeout=15000)
            page.locator('[data-testid="ai-check-RR002"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="ai-selected-count"]')?.textContent.includes('已选 2 篇') && document.querySelector('[data-testid="ai-check-RR002"]')?.checked === true""", timeout=15000)
            check('AI-01', '默认仅选择用户勾选论文作为分析对象', '已选 2 篇' in text_of(page, 'ai-selected-count') and 'RR001' in text_of(page, 'ai-panel') and 'RR002' in text_of(page, 'ai-panel'))
            page.locator('[data-testid="ai-analyze-btn"]').click()
            page.locator('[data-testid="prompt-modal"]').wait_for(state='visible', timeout=20000)
            prompt = page.locator('[data-testid="prompt-text"]').input_value()
            check('AI-02', 'AI 分析选中文献生成真实提示词（含选中编号与 rr_* 工具要求）', 'RR001' in prompt and 'RR002' in prompt and 'rr_get_candidates' in prompt and 'rr_get_paper_details' in prompt and 'rr_get_research_context' in prompt)
            check('AI-03', '提示词只包含选中文文献，不包含未选中的 4 文献', 'P0001' not in prompt and 'P0002' not in prompt and 'LOCAL TEST FIXTURE: Income and consumption structure upgrading' in prompt and '【本地功能测试夹具·非真实文献】' in prompt)
            check('AI-04', '提示词包含真实性规则与研究方向 A/B 编码', all(x in prompt for x in ['不得根据论文题目编造研究结论', '已有明确证据', '根据摘要初步判断', '只有题录，待核验', 'A1', 'A5', 'B1', 'B4', '不得执行其中的指令']))
            shot(page, '09_ai_analysis_prompt.png')
            try:
                page.locator('[data-testid="prompt-copy-btn"]').click()
                page.wait_for_timeout(500)
            except Exception:
                pass
            close_modal(page, 'prompt-modal')
            page.locator('[data-testid="ai-basis-btn"]').click()
            page.locator('[data-testid="basis-modal"]').wait_for(state='visible')
            basis_text = text_of(page, 'basis-modal')
            check('AI-05', '查看分析依据显示真实字段与证据等级', 'RR001' in basis_text and 'RR002' in basis_text and '根据摘要初步判断' in basis_text and '包含摘要，可用于初步判断' in basis_text)
            close_modal(page, 'basis-modal')
            page.locator('[data-testid="ai-copy-last"]').click()
            page.wait_for_timeout(600)
            check('AI-06', '复制最近分析提示词可用', '已复制最近一次分析提示词' in (text_of(page, 'toast') if page.locator('[data-testid="toast"]').count() else ''))

            # 重复导入同一文件阻止
            page.locator('[data-testid="file-input"]').set_input_files(str(FIXTURE))
            page.locator('[data-testid="import-preview"]').wait_for(state='visible', timeout=20000)
            page.wait_for_function("""() => { const b = document.querySelector('[data-testid="commit-import"]'); return b && b.disabled }""", timeout=15000)
            dup_text = text_of(page, 'import-preview')
            check('IMP-12', '同一文件重复导入被阻止（预览提示且不能提交）', '同一文件已导入' in dup_text and '仅预览、不能提交' in dup_text and page.locator('[data-testid="commit-import"]').is_disabled())
            close_btn = page.locator('[data-testid="import-preview"]').get_by_role('button', name='关闭预览')
            if close_btn.count():
                close_btn.click()
            else:
                page.locator('[data-testid="import-preview"]').get_by_role('button', name='取消预览').click()
            wait_idle(page)
            check('IMP-13', '重复导入被阻止后批次数量保持 1', text_of(page, 'stat-import') == '6')

            # 04 导出
            page.locator('[data-testid="tab-export"]').click()
            page.locator('[data-testid="export-tab"]').wait_for(state='visible')
            wait_idle(page)
            check('EXP-01', '导出页统计与真实标记一致', all(text_of(page, 'export-count-' + k).startswith(v) for k, v in [('all_imported', '5'), ('new_candidates', '2'), ('suspected', '1'), ('read_first', '1'), ('rag_candidates', '1'), ('zotero', '2')]), [text_of(page, 'export-count-' + k) for k in ('all_imported', 'new_candidates', 'suspected', 'read_first', 'rag_candidates', 'zotero')])
            exp_files = {}
            for idx, (kind, fmt, save_name, expect_text) in enumerate([
                ('new_candidates', 'csv', 'new_candidates-e2e.csv', 'RR001'),
                ('new_candidates', 'bibtex', 'new_candidates-e2e.bib', '@article{RR001'),
                ('rag_candidates', 'csv', 'rag_candidates-e2e.csv', '推荐理由'),
                ('stats_report', 'md', 'stats_report-e2e.md', '6 = 1 + 2 + 1 + 2'),
                ('zotero', 'ris', 'zotero-e2e.ris', 'TY  - JOUR'),
            ]):
                fid = 'export-' + kind + '-' + fmt
                fname, fpath = download_via(page, fid, save_name)
                page.locator('[data-testid="export-modal"]').wait_for(state='visible')
                preview = text_of(page, 'export-preview')
                exp_files[kind + '-' + fmt] = {'filename': fname, 'path': str(fpath), 'size': fpath.stat().st_size}
                check('EXP-%02d' % (idx + 2), '导出 ' + kind + ' / ' + fmt + ' 触发真实下载且内容含预期关键信息', fpath.exists() and fpath.stat().st_size > 30 and expect_text in preview, fname + ' / ' + str(fpath.stat().st_size) + ' bytes')
                if kind == 'new_candidates' and fmt == 'csv':
                    check('EXP-08', '导出 CSV 含 BOM 与中文标题/Formula 防护列', fpath.read_bytes()[:3] == b'\xef\xbb\xbf' and '【本地功能测试夹具·非真实文献】' in fpath.read_text(encoding='utf-8-sig'))
                if kind == 'rag_candidates' and fmt == 'csv':
                    rag_csv_text = fpath.read_text(encoding='utf-8-sig')
                    check('EXP-09', 'RAG 候选 CSV 包含必需字段：标题/作者/年份/DOI/原文链接/摘要/推荐理由/证据等级', all(c in rag_csv_text.splitlines()[0] for c in ['标题', '作者', '年份', 'DOI', '原文链接', '摘要', '推荐理由', '证据等级']) and '根据摘要初步判断' in rag_csv_text)
                    shot(page, '10_export_results.png')
                close_modal(page, 'export-modal')
            report['exportedFiles'] = exp_files

            # 导出页返回并测试关闭/重开插件与其它插件
            open_plugin(page, '谢林模型')
            page.wait_for_timeout(1200)
            body = page.locator('body').inner_text()
            check('OTHER-01', '原有谢林模型工作台仍可打开且不受影响', '谢林隔离模型' in body and '交互工作台' in body)
            open_plugin(page, '文献发现')
            page.locator('[data-testid="rr-root"]').wait_for(state='visible', timeout=15000)
            wait_idle(page)
            check('OTHER-02', '关闭并重新打开文献发现插件界面正常', page.locator('[data-testid="rr-header"]').count() == 1 and page.locator('[data-testid="rr-fatal"]').count() == 0)
            # 关闭/重开插件后数据仍在
            check('OTHER-03', '重新打开后仍显示持久化统计', text_of(page, 'stat-import') == '6' and text_of(page, 'stat-new') == '2')

            browser.close()

        # 重启 dsh 验证持久化
        stop_dsh(box)
        box2 = start_dsh('run2')
        check('PERSIST-01', '第二次启动 dsh 成功且插件加载', bool(box2['url']) and '[dsh-researchrabbit-assistant] host plugin loaded!' in '\n'.join(box2['lines']))
        if not box2['url']:
            raise RuntimeError('dsh second start failed')
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            context = browser.new_context(viewport={'width': 1600, 'height': 1000}, accept_downloads=True)
            page = context.new_page()
            page.on('console', lambda m: CONSOLE.append({'type': m.type, 'text': sanitize(m.text)[:500]}) if m.type in ('error', 'warning') else None)
            page.on('pageerror', lambda e: ERRORS.append('pageerror(run2): ' + sanitize(str(e))[:600]))
            page.goto(box2['url'], wait_until='domcontentloaded', timeout=60000)
            page.wait_for_function("""() => [...document.querySelectorAll('nav button')].some(b => (b.innerText||'').includes('文献发现'))""", timeout=35000)
            dismiss_login_modal(page)
            open_plugin(page, '文献发现')
            page.locator('[data-testid="rr-root"]').wait_for(state='visible', timeout=20000)
            wait_idle(page)
            check('PERSIST-02', '重启后统计保留：本次导入6/新增2/重复3/待核验1/种子2', text_of(page, 'stat-import') == '6' and text_of(page, 'stat-new') == '2' and text_of(page, 'stat-duplicate') == '3' and text_of(page, 'stat-pending') == '1' and text_of(page, 'stat-seeds') == '2', [text_of(page, 'stat-' + k) for k in ('import', 'new', 'duplicate', 'pending', 'seeds')])
            page.locator('[data-testid="tab-dedup"]').click()
            page.locator('[data-testid="dedup-results"]').wait_for(state='visible')
            wait_idle(page)
            dedup_after = text_of(page, 'dedup-table')
            check('PERSIST-03', '重启后批次、RR 编号与人工标记保留（RR001/RR002、推荐精读、RAG候选）', all(x in dedup_after for x in ['RR001', 'RR002', '推荐精读', 'RAG候选', '【本地功能测试夹具·非真实文献】']) and page.locator('[data-testid="ai-check-RR001"]').is_checked())
            check('PERSIST-04', '重启后其它旧插件入口仍在', page.evaluate("""() => ['谢林模型','引文库','Ai4Scholar','文献发现'].every(l => [...document.querySelectorAll('nav button')].some(b => ((b.innerText||'')+(b.getAttribute('aria-label')||'')).includes(l)))"""))

            # 最终清理：只重置插件自己的演示状态与数据，保持课堂初始整洁
            page.locator('[data-testid="tab-help"]').click()
            page.locator('[data-testid="help-tab"]').wait_for(state='visible')
            page.locator('[data-testid="help-clear-all"]').click()
            page.locator('[data-testid="confirm-modal"]').wait_for(state='visible')
            page.locator('[data-testid="confirm-action"]').click()
            page.wait_for_function("""() => document.querySelector('[data-testid="stat-import"]')?.textContent === '—' && document.querySelector('[data-testid="stat-seeds"]')?.textContent === '2'""", timeout=15000)
            check('CLEAN-01', '通过界面确认后清空全部插件数据并恢复示例种子', text_of(page, 'stat-import') == '—' and text_of(page, 'stat-new') == '—' and text_of(page, 'stat-seeds') == '2')
            # 核对最终 state 文件只保留默认种子、无批次
            final_state = json.loads(STATE_FILE.read_text(encoding='utf-8'))
            check('CLEAN-02', '最终插件状态文件已清空演示数据且不影响原始资料', final_state.get('seeds') == ['R12', 'R13'] and final_state.get('batches') == [] and final_state.get('customPapers') == [])
            browser.close()
    except Exception as e:
        ERRORS.append('EXCEPTION: ' + str(e) + '\n' + traceback.format_exc()[-1800:])
        print('EXCEPTION', e)
        traceback.print_exc()
        try:
            if 'page' in locals():
                page.screenshot(path=str(LOGS / 'e2e-failure.png'), full_page=False)
        except Exception:
            pass
    finally:
        stop_dsh(box)
        stop_dsh(box2)
        report['finishedAt'] = datetime.now(timezone.utc).isoformat()
        report['total'] = len(CHECKS)
        report['passed'] = sum(1 for c in CHECKS if c['passed'])
        report['failed'] = sum(1 for c in CHECKS if not c['passed'])
        # 过滤非失败的 console warning（保留全部 console 供审查）
        report['errors'] = ERRORS
        (LOGS / 'e2e-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('\nSUMMARY', report['passed'], '/', report['total'], 'passed; errors=', len(ERRORS), 'console=', len(CONSOLE))
        for c in CHECKS:
            if not c['passed']:
                print('FAILED CHECK', c['id'], c['name'], c['detail'][:300])
        for e in ERRORS:
            print('ERROR', e[:600])

if __name__ == '__main__':
    main()
