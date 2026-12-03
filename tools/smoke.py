# -*- coding: utf-8 -*-
"""项目的统一冒烟入口：源码守卫 → 单元测试 → 真实窗口度量，一条命令跑完。

为什么要有这一层：CSS 守卫只能证明「规则还在源码里」，证明不了「它赢下了层叠」。
stats-nowrap 就是活例——守卫 PASS，computed 仍是 `white-space: normal`，真因是与
liquid.css 的规则特异性相等、靠加载顺序取胜。所以界面结论一律走真实窗口度量，
而度量必须能被一条命令跑起来（CI、下次接手、改完自查都走这里），不能靠人记得。

用法：
  python tools/smoke.py            # 守卫 + 单元测试；应用没在跑就跳过 UI 度量
  python tools/smoke.py --ui       # 强制跑 UI 度量（应用须开着 STRATA_DEVTOOLS=1）
  python tools/smoke.py --no-ui    # 只跑守卫 + 单元测试
  python tools/smoke.py --guards   # 只跑源码守卫（最便宜的一档）

退出码：0 全绿；1 有失败；2 参数/环境问题。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = os.path.join(ROOT, 'src', 'app', 'host')
# 仓库里放根目录（公开仓库不想要 .workbuddy 这种私有目录名）；本机老布局仍然认。
GUARDS = next((p for p in (os.path.join(ROOT, 'bug-guards.json'),
                           os.path.join(ROOT, '.workbuddy', 'bug-guards.json'))
               if os.path.isfile(p)), os.path.join(ROOT, 'bug-guards.json'))


def say(tag, text):
    print(('%-5s ' % tag) + text, flush=True)


# ------------------------------------------------------------------ 1. guards
def run_guards():
    """每条守卫 = 一个「这条 bug 的修法还写在源码里」的断言。"""
    if not os.path.isfile(GUARDS):
        say('SKIP', '没有 %s' % os.path.relpath(GUARDS, ROOT))
        return []
    try:
        with open(GUARDS, encoding='utf-8') as f:
            guards = json.load(f).get('guards', [])
    except Exception as e:  # 文件被写成 BOM 或半截 JSON 时，这里必须喊出来
        say('FAIL', '守卫文件读不了：%s' % e)
        return [{'desc': 'guards.json', 'ok': False, 'why': str(e)}]

    out = []
    for g in guards:
        path = os.path.join(ROOT, g.get('file', ''))
        needle = g.get('needle', '')
        ok, why = True, ''
        try:
            with open(path, encoding='utf-8', errors='replace') as f:
                text = f.read()
            if needle not in text:
                ok, why = False, '源码里找不到 needle'
        except Exception as e:
            ok, why = False, '读不了 %s（%s）' % (g.get('file'), e)
        out.append({'desc': g.get('desc'), 'file': g.get('file'), 'ok': ok, 'why': why})

    bad = [o for o in out if not o['ok']]
    for o in bad:
        say('FAIL', '守卫 %s — %s %s' % (o['desc'], o['file'], o['why']))
    say('PASS' if not bad else 'FAIL', '源码守卫 %d/%d' % (len(out) - len(bad), len(out)))
    return out


# ------------------------------------------------------------- 2. unit tests
TEST_COUNT = re.compile(r'tests?\s+(\d+).*?pass\s+(\d+).*?fail\s+(\d+)', re.I | re.S)


def run_unit():
    """跑 host 自己的测试套件。Windows 下 npm 是 npm.cmd，CreateProcess 不能直接
    执行 .cmd，得借 cmd /c；也不能写 `cd x && y`（没有 shell）。"""
    npm = shutil.which('npm')
    if not npm:
        say('FAIL', '找不到 npm（PATH 里没有 npm.cmd）')
        return {'ok': False, 'raw': 'npm not found'}
    cmd = [os.environ.get('COMSPEC', 'cmd.exe'), '/c', npm, '--prefix', HOST, 'test'] \
        if npm.lower().endswith(('.cmd', '.bat')) else [npm, '--prefix', HOST, 'test']
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=3600)
    except Exception as e:
        say('FAIL', '测试命令起不来：%s' % e)
        return {'ok': False, 'raw': str(e)}
    out = (p.stdout or '') + (p.stderr or '')
    m = TEST_COUNT.search(out)
    stats = {'tests': int(m.group(1)), 'pass': int(m.group(2)), 'fail': int(m.group(3))} if m else {}
    # 退出码是唯一的硬判据：测试命令 rc=0 才算绿（只有既有失败时才为 1）
    say('PASS' if p.returncode == 0 else 'FAIL',
        '单元测试 %s（rc=%d，%.0fs）' % (
            'tests %(tests)d / pass %(pass)d / fail %(fail)d' % stats if stats else '未解析到汇总',
            p.returncode, time.time() - t0))
    if p.returncode != 0:
        # rc≠0 而 fail=0 是 node --test 的一个特殊形态：某个用例挂住 10 分钟，
        # 父级把它取消（failureType: cancelledByParent），后面所有用例跟着不算数。
        # 只报「fail 0」看不出是谁，把 not ok 的行抓出来，并留一份完整输出。
        bad = [l.strip() for l in out.splitlines() if l.strip().startswith('not ok ')]
        for line in bad[:8]:
            say('FAIL', '  ' + line[:200])
        if not bad:
            say('NOTE', 'rc≠0 但没有 not ok 行，输出尾部：')
            for line in [l for l in out.splitlines() if l.strip()][-8:]:
                say('     ', line.strip()[:200])
        try:
            os.makedirs(os.path.join(ROOT, 'docs'), exist_ok=True)
            with open(os.path.join(ROOT, 'docs', '.unit-out.txt'), 'w', encoding='utf-8') as f:
                f.write(out)
            say('     ', '完整输出：docs/.unit-out.txt')
        except Exception:
            pass
    return {'ok': p.returncode == 0, 'stats': stats, 'rc': p.returncode}


# --------------------------------------------------------------- 3. UI probes
UI_SCRIPTS = ['_recheck_bugs.py', '_recheck_bugs2.py']
UI_TOTAL = re.compile(r'(\d+)/(\d+)\s*通过')


def cdp_alive():
    import urllib.request
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        d = json.loads(op.open('http://127.0.0.1:9339/json/list', timeout=1.5).read())
        return any(t.get('type') == 'page' and '127.0.0.1' in (t.get('url') or '') for t in d)
    except Exception:
        return False


def run_ui():
    """真实窗口度量。两个脚本都要占着应用窗口操作（会新建一个空对话），
    所以只在应用开着 STRATA_DEVTOOLS=1 时跑；没有就明确 SKIP，不算失败。"""
    if not cdp_alive():
        say('SKIP', 'UI 度量：应用没开（或没开 STRATA_DEVTOOLS=1），本档跳过')
        say('     ', '要走这一档又不想动自己的窗口：python tools/smoke_ui.py（临时宿主 + 临时浏览器）')
        return {'ok': None, 'skipped': True}

    results = []
    for name in UI_SCRIPTS:
        path = os.path.join(ROOT, 'tools', name)
        if not os.path.isfile(path):
            continue
        p = subprocess.run([sys.executable, path], cwd=ROOT, capture_output=True,
                           text=True, encoding='utf-8', errors='replace', timeout=300)
        out = (p.stdout or '') + (p.stderr or '')
        m = UI_TOTAL.search(out)
        passed, total = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        ok = bool(m) and passed == total
        for line in out.splitlines():
            if line.startswith('FAIL '):
                say('FAIL', '%s: %s' % (name, line[5:]))
        if not m:
            # 0/0 是个哑谜：以前这里只打「0/0 项度量」，看不出脚本是崩了还是没跑到。
            # 把退出码和输出尾部一起打出来，下一次不用再手工复现一遍才知道原因。
            say('NOTE', '%s 没产出汇总行（rc=%s），输出尾部：' % (name, p.returncode))
            for line in [l for l in out.strip().splitlines() if l.strip()][-6:]:
                say('     ', line.strip()[:200])
        results.append({'script': name, 'pass': passed, 'total': total, 'ok': ok})
        say('PASS' if ok else 'FAIL', '%s %d/%d 项度量' % (name, passed, total))

    bad = [r for r in results if not r['ok']]
    return {'ok': not bad, 'results': results}


def main():
    ap = argparse.ArgumentParser(description='Chet 统一冒烟入口')
    ap.add_argument('--ui', action='store_true', help='强制跑真实窗口度量（应用必须开着）')
    ap.add_argument('--no-ui', action='store_true', help='跳过真实窗口度量')
    ap.add_argument('--ui-only', action='store_true',
                    help='只跑守卫和窗口度量，跳过单元测试（给 smoke_ui.py 用：浏览器别和测试抢 CPU）')
    ap.add_argument('--guards', action='store_true', help='只跑源码守卫')
    a = ap.parse_args()

    t0 = time.time()
    print('== Chet smoke == %s' % ROOT)
    guards = run_guards()
    if a.guards:
        return 0 if all(g['ok'] for g in guards) else 1

    # 单元测试与浏览器不能在同一个进程里同时跑：实测 196s 的套件在 chromium 常驻时
    # 拖到 682s，并让一个用例撞上内部的 10 分钟阈值（rc=1 而 fail=0，看不出是谁）。
    unit = None if a.ui_only else run_unit()
    ui = None
    if not a.no_ui:
        if a.ui and not cdp_alive():
            say('FAIL', '--ui 要求应用开着 STRATA_DEVTOOLS=1，但 9339 没有页面')
            return 2
        ui = run_ui()

    print('\n== 汇总（%.0fs）==' % (time.time() - t0))
    print('  源码守卫   %s' % ('PASS' if all(g['ok'] for g in guards) else 'FAIL'))
    print('  单元测试   %s' % ('未运行（--ui-only）' if unit is None else 'PASS' if unit['ok'] else 'FAIL'))
    print('  窗口度量   %s' % ('未运行（--no-ui）' if a.no_ui else
                               'PASS' if ui and ui.get('ok') else
                               'SKIP（应用没开）' if ui and ui.get('skipped') else 'FAIL'))
    # A skipped UI pass is not a failure: `ok` is None there, and `not None` is True, which used to
    # turn every run without the app open into rc=1 (green output, red exit code).
    ui_bad = bool(ui) and ui.get('ok') is False
    bad = (not all(g['ok'] for g in guards)) or (unit is not None and not unit['ok']) or ui_bad
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
