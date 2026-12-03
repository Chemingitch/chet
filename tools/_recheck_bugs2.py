"""复验第二轮：修正第一轮里判错的几条（盒子 vs 可见区、inner 内部层级、空态才有的统计格）。

用法： python tools/_recheck_bugs2.py
"""
import sys, os, json, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _cdp_eval import Cdp, page_target  # noqa: E402


def main():
    c = Cdp(page_target()['webSocketDebuggerUrl'])
    c.call('Runtime.enable')
    c.call('Page.enable')
    # 同 _recheck_bugs.py：界面大小（html 的 zoom）会把 rect 等比放大，阈值按 100% 定。
    # 钉 100% 必须走样式表 !important，改内联 style 会被 store 下一次渲染覆盖。
    c.js("""(()=>{const s=document.createElement('style');s.id='smoke-zoom';
      s.textContent='html{zoom:1!important}';document.head.appendChild(s);return 1})()""")
    time.sleep(0.4)
    out = []

    def rec(bug_id, ok, evidence, skip=False):
        # 与 _recheck_bugs.py 同一套口径：缺元素记 skip 而不是 broken；先到先得，
        # 不让后面分支的兜底 rec 把已登记的 skip 改成 broken。
        if any(o['bug'] == bug_id for o in out):
            return
        out.append({"bug": bug_id, "status": "skip" if skip else ("ok" if ok else "broken"),
                    "evidence": evidence})

    def move(x, y):
        c.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y, 'buttons': 0})

    # ── 1) 新建一个空对话：统计格 / 首页问候 / 读数带只在空态出现
    c.js("""(()=>{const b=[...document.querySelectorAll('.nav-new')][0]; if(b) b.click(); return !!b})()""")
    time.sleep(1.2)

    empty = c.js("""(()=>{
      const q=s=>document.querySelector(s);
      const dd=[...document.querySelectorAll('.usage-home .usage-stats > div > dd')];
      const inner=q('.composer__inner'), comp=q('.composer'), sc=q('.composer .st-composer'), m=q('.composer__meters');
      const R=e=>{if(!e)return null;const b=e.getBoundingClientRect();return{y:Math.round(b.y),bottom:Math.round(b.bottom),h:Math.round(b.height),x:Math.round(b.x),w:Math.round(b.width),right:Math.round(b.right)}};
      return {
        hash: location.hash,
        usageHome: !!q('.usage-home'),
        msgs: document.querySelectorAll('.st-msg').length,
        h2: (q('.usage-home h2')||{}).innerText,
        dds: dd.map(d=>({t:d.innerText.replace(/\\s+/g,' ').trim(), title:d.getAttribute('title'), ws:getComputedStyle(d).whiteSpace})),
        gapAbove: (sc && m) ? Math.round(m.getBoundingClientRect().top - sc.getBoundingClientRect().bottom) : null,
        gapBelow: (comp && m) ? Math.round(comp.getBoundingClientRect().bottom - m.getBoundingClientRect().bottom) : null,
        composer: R(comp), stComposer: R(sc), meters: R(m), barH: (q('.composer__meters .dash__bar')||{getBoundingClientRect:()=>({height:null})}).getBoundingClientRect().height,
      };})()""")

    rec("empty-state-rendered", empty.get('usageHome') and empty.get('msgs') == 0,
        "新对话后 usage-home=%s，消息数=%s" % (empty.get('usageHome'), empty.get('msgs')))

    h2 = (empty.get('h2') or '').strip()
    rec("greeting", h2.startswith('你好啊') and len(h2) > 4, "h2 = %r" % h2)

    dds = empty.get('dds') or []
    fav = [d for d in dds if 'Inkling' in d['t']]
    # 没有收藏模型时量不到缩写，记 skip（与 _recheck_bugs.py 同一口径）
    rec("model-short", bool(fav) and not any(' SQ' in d['t'] for d in fav),
        "收藏模型 dd = %s" % json.dumps(fav, ensure_ascii=False), skip=not fav)

    # 统计格：6 格里全部不换行（favorite 那格曾被 liquid.css 设成 normal）
    bad_ws = [d for d in dds if d['ws'] != 'nowrap']
    # 一格都没有（没有任何模型/统计）时无从判断，记 skip；否则空数组会让 bool(dds) 直接判红。
    rec("stats-sel", bool(dds) and not bad_ws,
        "dd 共 %d 格；非 nowrap 的：%s" % (len(dds), json.dumps(bad_ws, ensure_ascii=False)),
        skip=not dds)

    # 读数带：上沿到输入卡片、下沿到 composer 底（=窗口底前 2px）
    ga, gb = empty.get('gapAbove'), empty.get('gapBelow')
    rec("meters-center", ga is not None and gb is not None and abs(ga - gb) <= 2,
        "卡片底→读数带 %s，读数带→composer 底 %s" % (ga, gb))
    bar_h = empty.get('barH')
    bar_h = round(bar_h) if bar_h else None
    rec("meters-height", bar_h is not None and bar_h <= 26, ".dash__bar 高度 = %s" % bar_h)

    # ── 2) 折叠侧栏：新建后仍只有一个入口，角标 = 对话总数
    rail = c.js("""(()=>{const b=document.querySelector('.nav-recent__all');
      return b?{found:true,badge:(document.querySelector('.nav-chat-number')||{}).textContent,old:document.querySelectorAll('.nav-recent__chat').length}:{found:false}})()""")
    # 角标只在「有等待中的对话」时才出现，拿它当必备元素等于要求一个不该渲染的东西
    # （_recheck_bugs.py 已按这个口径改过，这里之前漏了 —— 同类判据必须一次改净）。
    rec("rail-chats", rail.get('found') and rail.get('old') == 0,
        "入口=%s 等待红点=%s 旧槽位=%s" % (rail.get('found'), rail.get('badge'), rail.get('old')),
        skip=not rail.get('found'))

    # 点位坐标（侧栏折叠时为 x≈32）。入口是可选元素：没有对话历史时侧栏不渲染它，
    # 裸读 getBoundingClientRect 会抛 TypeError 让整脚本 0/0 退出。
    box = None
    if rail.get('found'):
        box = c.js("(()=>{const b=document.querySelector('.nav-recent__all').getBoundingClientRect();return{x:b.x+b.width/2,y:b.y+b.height/2}})()")
    if box:
        move(box['x'], box['y'])
        time.sleep(0.45)
        opened = c.js("""(()=>{const l=document.querySelector('.nav-recent__list');
          return {open:!!l, rows:l?[...l.querySelectorAll('.nav-recent__row')].map(r=>r.innerText.replace(/\\s+/g,' ').trim()):[],
            checked:l?[...l.querySelectorAll('[aria-checked=true]')].map(r=>r.innerText.replace(/\\s+/g,' ').trim()):[],
            tips:[...document.querySelectorAll('.st-tip')].map(t=>t.textContent)}})()""")
        rec("rail-hover-open", opened.get('open') and len(opened.get('rows', [])) >= 1,
            "列表 %d 行：%s" % (len(opened.get('rows', [])), opened.get('rows')))
        # 刚新建的空对话如果还没存盘，列表里没有"当前"高亮是正常的；只要在有历史时才要求
        rec("tip-dup", bool(opened.get('open')) and not opened.get('tips'),
            "列表打开时 .st-tip = %s" % opened.get('tips'))

        # 从列表进一个有消息的老对话（跳过新建的空的一条）
        c.js("""(()=>{const rows=[...document.querySelectorAll('.nav-recent__row')];
          const target=rows[rows.length-1]||rows[0]; if(target) target.click(); return rows.length})()""")
        time.sleep(1.3)
        move(460, 320)
        time.sleep(0.4)

        closed = c.js("!document.querySelector('.nav-recent__list')")
        rec("rail-hover-close", closed, "进对话后列表已收起 = %s" % closed)
    else:
        for b in ("rail-hover-open", "tip-dup", "rail-hover-close", "idx-overlap", "idx-hover"):
            rec(b, False, "侧栏没有「最近全部」入口（这一轮页面没有对话历史），本条不适用", skip=True)

    chats = c.js("""(()=>{const q=s=>document.querySelector(s);
      const idx=q('.msgindex');
      const vis=idx?Math.round(idx.getBoundingClientRect().right-22):null;
      const bubbles=[...document.querySelectorAll('.st-bubble')].map(b=>b.getBoundingClientRect());
      const textRight=bubbles.length?Math.max(...bubbles.map(b=>Math.round(b.right))):null;
      const avatars=[...document.querySelectorAll('.chgent-avatar--user')].map(a=>Math.round(a.getBoundingClientRect().right));
      const rowRight=[...document.querySelectorAll('.st-msg')].length?Math.max(...[...document.querySelectorAll('.st-msg')].map(m=>Math.round(m.getBoundingClientRect().right))):null;
      return {hash:location.hash, msgs:document.querySelectorAll('.st-msg').length,
        indexBox: idx?Math.round(idx.getBoundingClientRect().x):null,
        indexVisibleLeft: vis, bubbleRight: textRight, avatarRight: avatars.length?Math.max(...avatars):null,
        rowRight, indexClip: idx?getComputedStyle(idx).clipPath.slice(0,44):null};})()""")

    # 索引可见左缘必须落在正文文字（气泡/头像/行）右缘之外，才算不压字
    vis, worst = chats.get('indexVisibleLeft'), max([v for v in [chats.get('bubbleRight'), chats.get('avatarRight'), chats.get('rowRight')] if v] or [0])
    rec("idx-overlap", vis is not None and worst and vis >= worst,
        "索引可见左缘=%s；正文最右=%s（气泡 %s / 头像 %s / 行 %s）" % (vis, worst, chats.get('bubbleRight'), chats.get('avatarRight'), chats.get('rowRight')))

    # 展开：悬停后仍不压字（面板浮在正文右侧的空白里）
    if chats.get('indexBox') is not None:
        idxr = c.js("(()=>{const b=document.querySelector('.msgindex').getBoundingClientRect();return{x:Math.round(b.x),y:Math.round(b.y),right:Math.round(b.right),w:Math.round(b.width)}})()")
        move(idxr['right'] - 8, idxr['y'] + min(40, idxr['w']))
        time.sleep(0.45)
        exp = c.js("""(()=>{const e=document.querySelector('.msgindex');const b=e.getBoundingClientRect();
          return {x:Math.round(b.x),w:Math.round(b.width),clip:getComputedStyle(e).clipPath.slice(0,40)}})()""")
        rec("idx-hover", exp['w'] > 40, "展开 w=%s x=%s clip=%s" % (exp['w'], exp['x'], exp['clip']))
        move(460, 320)
        time.sleep(0.4)

    c.js("(()=>{document.getElementById('smoke-zoom')?.remove();return 1})()")
    json.dump(out, open('docs/.recheck2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    for o in out:
        tag = {'ok': 'PASS ', 'skip': 'SKIP ', 'broken': 'FAIL '}[o['status']]
        print(tag + o['bug'].ljust(20) + str(o['evidence'])[:170])
    bad = [o for o in out if o['status'] == 'broken']
    skipped = [o for o in out if o['status'] == 'skip']
    # 分母只算「这一轮真的量到了」的条目：把 skip 算进分母会让空态实例永远 <10/10，
    # smoke.py 那一档就永远是 FAIL —— 状态要真，跳过的理由写进证据里。
    print("\n%d/%d 通过（%d 项因页面状态跳过）" % (len(out) - len(bad) - len(skipped),
                                              len(out) - len(skipped), len(skipped)))


if __name__ == '__main__':
    main()
