"""按 bug.md 的条目逐条复验：全部靠真实窗口量测，不看源码猜。

用法： python tools/_recheck_bugs.py
输出： 逐条 PASS/FAIL + docs/.recheck.json
"""
import sys, os, json, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _cdp_eval import Cdp, page_target  # noqa: E402


def probe(c, expr):
    return c.js(expr)


def rect_js(sel):
    return ("(()=>{const e=document.querySelector(%r);if(!e)return null;const b=e.getBoundingClientRect();"
            "return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),"
            "right:Math.round(b.right),bottom:Math.round(b.bottom)};})()" % sel)


def main():
    c = Cdp(page_target()['webSocketDebuggerUrl'])
    c.call('Runtime.enable')
    c.call('Page.enable')
    # 所有几何读数都走 getBoundingClientRect，而界面大小是 html 上的 zoom——1.1 倍下
    # 15px 的图标读成 17px，阈值却是按 100% 定的，度量就会假红（2026-12-01 实测 4 条）。
    # 钉 100% 要用样式表 !important：直接改内联 style 会被 store 的下一次渲染覆盖回去。
    c.js("""(()=>{const s=document.createElement('style');s.id='smoke-zoom';
      s.textContent='html{zoom:1!important}';document.head.appendChild(s);return 1})()""")
    time.sleep(0.4)
    out = []

    def rec(bug_id, ok, evidence, skip=False):
        # skip = 这一条要的状态现在不在页面上（比如首页空态卡片没出现），不是坏了。
        # 记成 skip 而不是 broken，避免把「量不到」报成「坏了」——状态要真。
        # 先到先得：缺元素时前面已经统一登记成 skip，后面各分支的兜底 rec 不许把它改成 broken
        # （否则同一个 bug_id 会以 ok/skip/broken 三种身份出现在报告里，判读者只能瞎猜）。
        if any(o['bug'] == bug_id for o in out):
            return
        out.append({"bug": bug_id, "status": "skip" if skip else ("ok" if ok else "broken"),
                    "evidence": evidence})

    # 先回首页：所有"首页"相关条目都要在同一状态下量
    c.js("location.hash = '#/'")
    time.sleep(0.9)

    home = probe(c, """(()=>{
      const q=s=>document.querySelector(s);
      const dds=[...document.querySelectorAll('.usage-home .usage-stats > div > dd')].map(d=>({
        t:d.innerText.replace(/\\s+/g,' ').trim(), title:d.getAttribute('title'),
        ws:getComputedStyle(d).whiteSpace, ov:getComputedStyle(d).overflow}));
      const icons=[...document.querySelectorAll('.composer .st-composer svg')].map(s=>Math.round(s.getBoundingClientRect().width));
      // 读数带的上间距必须量「输入卡片」(.st-composer) 的底，不是 .composer__inner 的底：
      // inner 是卡片里面的包裹层，它的底沿本来就在卡片上方，拿它减出来永远是个负数
      // （本轮实测 -23，而同一时刻卡片底→读数带是 +9）。两个脚本此前量的是两个不同的盒子，
      // 于是同一条判据在 A 里红、在 B 里绿 —— 判据过期，不是回归。
      const card=q('.composer .st-composer'); const meters=q('.composer__meters'); const comp=q('.composer');
      const bar=q('.composer__meters .dash__bar');
      const R=e=>{const b=e.getBoundingClientRect();return {y:Math.round(b.y),b:Math.round(b.bottom),h:Math.round(b.height)}};
      return {
        h2: (q('.usage-home h2')||{}).innerText,
        dds, icons,
        placeholder: (q('.composer textarea')||{}).placeholder,
        gapAbove: card&&meters ? Math.round(meters.getBoundingClientRect().top - card.getBoundingClientRect().bottom) : null,
        gapBelow: meters&&comp ? Math.round(comp.getBoundingClientRect().bottom - meters.getBoundingClientRect().bottom) : null,
        barH: bar ? Math.round(bar.getBoundingClientRect().height) : null,
        tips: [...document.querySelectorAll('.st-tip')].map(t=>t.textContent),
        connbar: !!q('.connbar'),
        homeShown: !!q('.usage-home'),
      };})()""")

    # 首页问候语带电脑名（hardware.host.name）
    h2 = (home.get('h2') or '').strip()
    rec("greeting", h2.startswith('你好啊') and len(h2) > 4, "h2 = %r" % h2, skip=not h2)

    # 收藏模型显示缩写：不带量化后缀，title 里才是全称
    fav = [d for d in home.get('dds', []) if 'Inkling' in d['t'] or 'SQ' in d['t']]
    short = bool(fav) and not any(' SQ' in d['t'] for d in fav)
    # 没有收藏模型（新装、隔离环境）时这一条根本没东西可量，记 skip 而不是 broken。
    rec("model-short", short, "收藏模型 dd = %s" % json.dumps(fav, ensure_ascii=False), skip=not fav)

    # 统计格不换行、有省略号
    ws_all = {d['ws'] for d in home.get('dds', [])}
    rec("stats-sel", ws_all == {'nowrap'}, "white-space 集合 = %s，dd 数 = %d" % (sorted(ws_all), len(home.get('dds', []))), skip=not home.get('dds'))

    # 工具行图标：主图标 15、次级 14、箭头 12
    icons = home.get('icons') or []
    rec("icon-size", bool(icons) and max(icons) <= 16 and 15 in icons,
        "输入卡片内 svg 宽度 = %s" % icons)

    # 占位文案
    ph = home.get('placeholder') or ''
    rec("placeholder", ph.startswith('今天能帮你做什么'), "placeholder = %r" % ph)

    # 占位不崩：能读出 placeholder 本身就说明组件树活着（ReferenceError 会让整页被错误边界替换）
    rec("placeholder-crash", bool(ph), "页面仍渲染 .composer，placeholder 可读 = %s" % bool(ph))

    # 读数带上下居中
    # 只有空态首页才谈得上「读数带在仪表盘里上下居中」；对话页里 .composer__inner 照样在，
    # 但那两个 gap 是输入卡的内部间距，拿它判居中会假红（2026-12-01 实测 -22/13）。
    ga, gb = home.get('gapAbove'), home.get('gapBelow')
    rec("meters-center", ga is not None and gb is not None and abs(ga - gb) <= 2,
        "gapAbove=%s gapBelow=%s（差 %s）" % (ga, gb, None if ga is None else abs(ga - gb)),
        skip=not home.get('homeShown'))

    # 读数带高度
    bh = home.get('barH')
    rec("meters-height", bh is not None and bh <= 26, ".dash__bar 高度 = %s（今 22）" % bh)

    # 折叠侧栏：单入口 + 角标 = 对话总数
    rail = probe(c, """(()=>{
      const btn=document.querySelector('.nav-recent__all');
      if(!btn) return {found:false};
      const b=btn.getBoundingClientRect();
      return {found:true, badge:(document.querySelector('.nav-chat-number')||{}).textContent,
              oldSlots:document.querySelectorAll('.nav-recent__chat').length,
              w:Math.round(b.width), h:Math.round(b.height)};})()""")
    # 角标（.nav-chat-number）只在「有等待中的对话」时才是红点，平时不渲染 —— 旧判据
    # 要求它恒存在，等于要求一个不该出现的东西。这里只断言「单一入口 + 不再有 1..6 槽位」。
    rec("rail-chats", rail.get('found') and rail.get('oldSlots') == 0,
        "入口=%s 等待红点=%s 旧槽位按钮=%s" % (rail.get('found'), rail.get('badge'), rail.get('oldSlots')),
        skip=not rail.get('found'))

    # 悬停 → 列表；当前对话高亮；移开 → 收起
    # ★ 入口是可选元素：没有对话历史时侧栏根本不渲染它。裸读 getBoundingClientRect 会
    #   抛 TypeError，整个脚本 0/0 退出，看上去像"度量失败"其实是"页面没这个 DOM"。
    #   缺元素 → 依赖它的条目全部记 skip，别的条目照跑。
    box = None
    if rail.get('found'):
        box = probe(c, "(()=>{const b=document.querySelector('.nav-recent__all').getBoundingClientRect();return{x:b.x+b.width/2,y:b.y+b.height/2}})()")
    if box:
        c.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': box['x'], 'y': box['y'], 'buttons': 0})
        time.sleep(0.45)
        opened = probe(c, """(()=>{const l=document.querySelector('.nav-recent__list');
          return {open:!!l, rows: l?[...l.querySelectorAll('.nav-recent__row')].map(r=>r.innerText.replace(/\\s+/g,' ').trim()):[],
                  checked: l?[...l.querySelectorAll('[aria-checked=true]')].length:-1,
                  tips:[...document.querySelectorAll('.st-tip')].map(t=>t.textContent)};})()""")
        rec("tip-dup", opened.get('open') and not opened.get('tips'),
            "列表打开=%s 同时 .st-tip=%s" % (opened.get('open'), opened.get('tips')))
        c.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': 460, 'y': 320, 'buttons': 0})
        time.sleep(0.5)
        closed = probe(c, "!document.querySelector('.nav-recent__list')")
        rec("rail-hover-close", closed, "移开后列表仍存在 = %s" % (not closed))

        # 关掉提示后进对话页
        c.js("document.querySelector('.usage-home h2') && (location.hash = location.hash)")
        # 用列表里第一条进对话
        c.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': box['x'], 'y': box['y'], 'buttons': 0})
        time.sleep(0.4)
        c.js("(()=>{const r=document.querySelector('.nav-recent__row'); if(r) r.click(); return !!r})()")
        time.sleep(0.9)
    else:
        opened = {}
        for b in ("tip-dup", "rail-hover-close", "rail-hover-open", "idx-overlap", "idx-hover",
                  "bubble-ink", "bubble-tail", "bubble-asst-tail", "reasoning-below"):
            rec(b, False, "侧栏没有「最近全部」入口（这一轮页面没有对话历史），本条不适用", skip=True)

    chat = probe(c, """(()=>{
      const q=s=>document.querySelector(s);
      const idx=q('.msgindex');
      const R=e=>{if(!e)return null;const b=e.getBoundingClientRect();return {x:Math.round(b.x),w:Math.round(b.width),right:Math.round(b.right),h:Math.round(b.height)}};
      const body=q('.main__body.chat');
      const user=q('.st-msg--user .st-bubble'); const asst=q('.st-msg--assistant .st-bubble');
      const cs=e=>e?getComputedStyle(e):null;
      const tail=e=>{if(!e)return null;const a=getComputedStyle(e,'::after');return {content:a.content,right:a.right,left:a.left,br:a.borderRightWidth,bl:a.borderLeftWidth,bt:a.borderTopWidth}};
      const asstTail=()=>{const t=q('.st-msg--assistant .st-bubble__tail'); if(!t) return {found:false};
        const b=t.getBoundingClientRect(); const c=getComputedStyle(t);
        return {found:true, w:Math.round(b.width), h:Math.round(b.height), top:parseFloat(c.top)||0, disp:c.display};};
      return {
        hash: location.hash,
        msgs: document.querySelectorAll('.st-msg').length,
        index: R(idx),
        indexClip: idx?getComputedStyle(idx).clipPath:null,
        bodyRight: R(body)?R(body).right:null,
        user: user?{bg:cs(user).backgroundColor, color:cs(user).color, tail:tail(user)}:null,
        asst: asst?{bg:cs(asst).backgroundColor, color:cs(asst).color, tail:tail(asst), asstTail:asstTail()}:null,
        reasoningAfterBubble: (()=>{
          const b=q('.st-msg--assistant'); if(!b) return null;
          const kids=[...b.children].map(e=>e.className&&e.className.toString().slice(0,28));
          return kids; })(),
      };})()""")

    # 上一条 rec 的临时键名清理：这里直接落 rail-hover-close（保留在 json 里）
    if box:
        rec("rail-hover-open", opened.get('open') and len(opened.get('rows', [])) >= 1 and opened.get('checked') == 1,
            "列表 %d 行，当前对话高亮 %d 个" % (len(opened.get('rows', [])), opened.get('checked')))

    # 索引：收起只留右端 22px，左缘不压正文
    idx = chat.get('index')
    clip = chat.get('indexClip') or ''
    # 12-02 起静止态是「整条滑到右边界外」（clip 的左侧 inset = 100%），不再是留 22px 的一列
    # 横线；两种形态都算「收起」，任一成立即可。
    collapsed_ok = idx is not None and ('calc(100% - 22px)' in clip or '22px' in clip or '100%' in clip)
    # 收起态的盒子仍是全宽（144），真正的可见部分是被 clip 切剩的右端 22px。
    # 用盒子左缘 x 判「压不压正文」永远不成立；要判的是那 22px 贴不贴右缘。
    SLIVER = 22
    vis_left = idx['x'] + idx['w'] - SLIVER if (idx and '100% - 22px' in clip) else (idx or {}).get('x')
    no_overlap = (idx is not None and chat.get('bodyRight') is not None
                  and vis_left is not None and vis_left >= chat['bodyRight'] - SLIVER - 6)
    rec("idx-overlap", collapsed_ok and no_overlap,
        "索引 x=%s w=%s clip=%s；正文右缘=%s" % (idx and idx['x'], idx and idx['w'], clip[:60], chat.get('bodyRight')))

    # 索引展开：悬停后宽度越过 22px 且有底板
    if idx:
        c.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': idx['right'] - 10, 'y': 300, 'buttons': 0})
        time.sleep(0.45)
        exp = probe(c, """(()=>{const e=document.querySelector('.msgindex');const b=e.getBoundingClientRect();
          const cs=getComputedStyle(e);return {x:Math.round(b.x),w:Math.round(b.width),
          clip:cs.clipPath.slice(0,40), bg:cs.backgroundColor};})()""")
        rec("idx-hover", exp['w'] > 40, "展开后 x=%s w=%s bg=%s" % (exp['x'], exp['w'], exp['bg']))
        c.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': 460, 'y': 320, 'buttons': 0})
        time.sleep(0.45)

    # 气泡：用户深字浅底、助手尖角存在
    u = chat.get('user')
    if u:
        rec("bubble-ink", u['color'] != u['bg'], "用户气泡 bg=%s color=%s" % (u['bg'], u['color']))
        # 用户 12-02：「不要箭头，要正常气泡」—— 判据翻转成「必须没有箭头」。
        t = u['tail'] or {}
        bare = (t.get('content') in (None, 'none')) and all(
            float((t.get(k) or '0').replace('px', '')) == 0 for k in ('br', 'bl', 'bt'))
        rec("bubble-tail", bare, "用户气泡箭头 %s" % json.dumps(t, ensure_ascii=False))
    else:
        # 没进到对话页（没有对话历史）时页面上本来就没有气泡，这是「量不到」不是「坏了」。
        rec("bubble-ink", False, "页面上没有用户气泡可量（这一轮没进到对话页）", skip=True)
        rec("bubble-tail", False, "页面上没有用户气泡可量（这一轮没进到对话页）", skip=True)

    a = chat.get('asst')
    if a:
        # 助手尖角是独立元素 .st-bubble__tail（不再是 ::after）；要求它存在、有宽度，
        # 且上沿 ≤ 16（对齐 32px 头像中心，12-02 的 tail-align）。
        at = a.get('asstTail') or {}
        rec("bubble-asst-tail", bool(at.get('found')) and at.get('w', 0) > 0 and (at.get('top') or 99) <= 16,
            "助手尖角 %s" % json.dumps(at, ensure_ascii=False))

    # 思考是否在气泡之外（气泡子元素里不应再有 reasoning）
    kids = chat.get('reasoningAfterBubble')
    if kids is not None:
        inside = [k for k in kids if 'reason' in (k or '')]
        rec("reasoning-below", not inside, "助手气泡直接子元素 = %s" % kids)

    c.js("(()=>{document.getElementById('smoke-zoom')?.remove();return 1})()")
    json.dump(out, open('docs/.recheck.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    bad = [o for o in out if o['status'] == 'broken']
    skipped = [o for o in out if o['status'] == 'skip']
    for o in out:
        tag = {'ok': 'PASS ', 'skip': 'SKIP ', 'broken': 'FAIL '}[o['status']]
        print(tag + o['bug'].ljust(20) + str(o['evidence'])[:150])
    print("\n%d/%d 通过（%d 项因页面状态跳过）" % (len(out) - len(bad) - len(skipped),
                                              len(out) - len(skipped), len(skipped)))


if __name__ == '__main__':
    main()
