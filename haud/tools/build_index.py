#!/usr/bin/env python3
"""每店深查報告 index.html 建置（深查版式 SOP 現行最新版；M1 單一來源：HTML 只能由本腳本產生）。
用法：python3 build_index.py <本期Excel> <期別設定模組，如 periods/p2026_11.py> <輸出 index.html>
版面基準：templates/index_head.html（含佑全 logo 之 <head>，取自 2026-11-04 起之線上版）、templates/index_tail.html（搜尋與回到頂端）。
數字一律由原始檔計算；期別文字與裁定取自期別設定模組。"""
import importlib.util, os, sys
import numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from hauddata import load_raw, clean, names, short, SKUS, BASE, CLOSED, JOINED
from engine import analyze, grids

SKUC = {'HAUD': '#1F3864', 'HAMD': '#7B3F9D', 'Ultra UD': '#3B9FD1', 'Ultra MD': '#C0392B',
        'Complete': '#2E8B7A', 'TN': '#6B7280', 'TNF': '#A8AEB6'}
STC = {'A': '#B93030', 'Q': '#7B3F9D', 'B': '#2B8577', 'C': '#D68910', 'D': '#2E7D3A', 'E': '#5B6C7F'}
STN = {'A': '止跌救量', 'B': '乘Complete勢', 'C': 'TN/TNF升級', 'D': '守成長', 'E': '穩節奏', 'Q': '覆核佇列未定案'}
EVENTS = {'E1': ['2026-07', '2026-08', '2026-09'], 'E2': ['2026-10', '2026-11', '2026-12']}
lab = lambda ym: ym[2:]
slab = lambda ym: ym[2:].replace('-', '/')
mon = lambda ym: f'{int(ym[5:7])} 月'


def fmt(v, nd=2): return f'{v:.{nd}f}'.replace('-', '−')
def sgn(v, nd=0, pct=False): return (f'{v:+.{nd}f}').replace('-', '−') + ('%' if pct else '')
def cell(v): return '·' if (pd.isna(v) or v == 0) else str(int(v))
def win(ms): return f'{slab(ms[0])}–{ms[-1][5:7]}'


def load_cfg(path):
    spec = importlib.util.spec_from_file_location('cfg', path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def svg(vals, labels, hgt, gid):
    base = hgt - 40; top = 40; span = base - top
    mx = max([v for v in vals if v is not None] + [1])
    n = len(vals); xs = [40 + i * (1090 / (n - 1)) for i in range(n)]
    pts = [(x, base - (v / mx) * span) for x, v in zip(xs, vals) if v is not None]
    o = [f'<svg viewBox="0 0 1160 {hgt}" style="width:100%;height:auto"><defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1F3864" stop-opacity="0.20"/><stop offset="1" stop-color="#1F3864" stop-opacity="0.02"/></linearGradient></defs>']
    if pts:
        d = f'M{pts[0][0]:.1f},{base} ' + ' '.join(f'L{x:.1f},{y:.1f}' for x, y in pts) + f' L{pts[-1][0]:.1f},{base} Z'
        o.append(f'<path d="{d}" fill="url(#{gid})"/>')
        o.append('<polyline points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts) + '" fill="none" stroke="#1F3864" stroke-width="2.4"/>')
    for x, v, lb in zip(xs, vals, labels):
        if v is not None:
            y = base - (v / mx) * span
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#1F3864"/><text x="{x:.1f}" y="{y-10:.1f}" text-anchor="middle" font-size="15" font-weight="800" fill="#1F3864">{int(v)}</text>')
        o.append(f'<text x="{x:.1f}" y="{hgt-12}" text-anchor="middle" font-size="13" fill="#94A0AC">{lb}</text>')
    o.append('</svg>')
    return ''.join(o)


def skutable(rows, months):
    o = ['<table class="sku"><tr><th>SKU</th>' + ''.join(f'<th>{lab(m)}</th>' for m in months) + '<th>合計</th></tr>']
    tot = [0] * len(months)
    for s in SKUS:
        vals = rows[s]; cls = ' class="haud"' if s == 'HAUD' else ''
        o.append(f'<tr{cls}><td style="color:{SKUC[s]};text-align:left;font-weight:700">{s}</td>' + ''.join(f'<td>{cell(v)}</td>' for v in vals) + f'<td>{int(np.nansum(vals))}</td></tr>')
        tot = [a + (0 if pd.isna(b) else b) for a, b in zip(tot, vals)]
    o.append('<tr class="tot"><td style="text-align:left">每月合計</td>' + ''.join(f'<td>{int(v)}</td>' for v in tot) + f'<td>{int(sum(tot))}</td></tr></table>')
    return ''.join(o)


def build(xlsx, cfgpath):
    K = load_cfg(cfgpath)
    raw = load_raw(xlsx); m = clean(raw)
    NAME = names(raw); NM = {c: short(v) for c, v in NAME.items()}
    L, P = K.LATEST, K.PREV
    R, S = analyze(m, L); R0, _ = analyze(m, P)
    G, CODES, MS = grids(m, L)
    H, C = G['HAUD'], G['Complete']
    rec, pri = S['rec'], S['pri']
    FS = {c: K.LOCK.get(c) or (R[c]['M'] if R[c]['M'] == R[c]['N'] else 'Q') for c in CODES}
    ORDER = sorted(CODES, key=lambda c: -R[c]['move']); RANK = {c: i + 1 for i, c in enumerate(ORDER)}
    GAPORDER = sorted(CODES, key=lambda c: -R[c]['recgap']); GRANK = {c: i + 1 for i, c in enumerate(GAPORDER)}
    full = lambda c: c + NAME[c]
    haud = H.sum(); hL, hP = int(haud[L]), int(haud[P])
    d = H[L] - H[P]; up = d[d > 0]; dn = d[d < 0]
    nxt = f'{int(L[5:7]) % 12 + 1} 月'
    last = int(L[5:7])

    o = [open(os.path.join(HERE, 'templates', 'index_head.html'), encoding='utf-8').read()
         .replace(f'（資料至 {P}）', f'（資料至 {L}）'), '<body><div class="wrap">\n']
    o.append(f'<div class="link"><a href="rank.html">查看《視舒坦玻尿酸30單支》{mon(L)}三榜排名 →</a></div>\n')
    o.append(f'<h1>佑全連鎖體系｜HAUD 每店獨立深查（資料至 {L}）</h1>\n')
    nlock = len(K.LOCK)
    o.append(f'<div class="meta">資料區間 {MS[0]}～{L}（{len(MS)} 個月）｜現役 {S["n_active"]} 家（佑全基隆麥金 2026-06 歇業；佑全中城 2025-12 加入；佑全三重正義異名已合併）｜基期 25/09–11 固定／前期 {win(pri)}／近期 {win(rec)}｜鎖定表 {K.LOCK_VER}（{nlock} 家，{K.LOCK_DATE} 裁定）｜{mon(L)}實績 {hL} vs 目標 {K.TARGET}（{hL/K.TARGET*100:.1f}%）｜依據規則主檔 {K.RULES_VER}、深查版式 SOP {K.DEEP_SOP}、三榜 SOP {K.RANK_SOP}｜點門市名展開</div>\n')
    o.append(f'<div class="w5" style="background:#EEF2F7;border-color:#C9D5E3">{K.BANNER}</div>\n')
    o.append('<div class="searchbar"><input type="search" id="q" enterkeyhint="search" placeholder="輸入門市名後按 Enter 或「搜尋」" autocomplete="off" aria-label="搜尋門市"><button type="button" id="qg" aria-label="搜尋">搜尋</button><button type="button" id="qc" aria-label="清除">✕</button><div id="qr"></div></div>\n')

    # ---- 通路總覽
    tot = {s: G[s].sum() for s in SKUS}
    rec3 = haud[rec].mean(); sd = haud[MS[-6:]].std()
    o.append('<div class="card"><h2>通路總覽</h2><div class="kpi">')
    o.append(f'<div><small>{mon(L)}實績</small><b>{hL}</b></div><div><small>目標達成率</small><b>{hL/K.TARGET*100:.1f}%</b></div><div><small>淨增長 vs {mon(P)}</small><b>{sgn(hL-hP)}</b></div>')
    o.append(f'<div class="up"><small>上升腿（{len(up)} 家）</small><b>{sgn(up.sum())}</b></div><div class="dn"><small>下滑腿（{len(dn)} 家）</small><b>{sgn(dn.sum())}</b></div><div><small>{nxt}目標</small><b>{K.NEXT_TARGET}</b></div></div>')
    o.append(f'<div style="font-size:13px;color:#636E7A;margin-top:6px">影子揭露 S10：{nxt}預測區間 180～230（近 3 月均 {rec3:.1f}、近 6 月標準差 {sd:.1f}，並計去年同期回落；與期別帳本 M2 預測登記同源）。落在區間內之偏差不視為異常。</div>')
    o.append(svg([int(haud[x]) for x in MS], [lab(x) for x in MS], 300, 'g0'))
    o.append(f'<div class="note">{K.TARGET_NOTE}</div>')
    o.append('<div class="tw">' + skutable({s: [tot[s][x] for x in MS] for s in SKUS}, MS) + '</div>')
    same = [c for c in CODES if c not in JOINED]
    ly = f'{int(L[:4])-1}{L[4:]}'
    o.append(f'<h4>YoY（同口徑 {len(same)} 家：排除佑全中城與已歇業佑全基隆麥金）</h4><div class="tw"><table class="pk"><tr><th>SKU</th><th>{ly}</th><th>{L}</th><th>YoY</th></tr>')
    for s in SKUS:
        a_, b_ = int(G[s].loc[same, ly].sum()), int(G[s].loc[same, L].sum())
        o.append(f'<tr><td style="color:{SKUC[s]};font-weight:700">{s}</td><td>{a_}</td><td>{b_}</td><td>{sgn((b_-a_)/a_*100,1,True)}</td></tr>')
    o.append(f'</table></div><div class="note">{K.YOY_NOTE}</div>')
    pk = []
    for c in CODES:
        hist = H.loc[c, :P].dropna(); cur = int(H.loc[c, L]); mx = hist.max(); mm = hist[hist == mx].index[-1]
        pk.append((c, cur, int(mx), mm, cur - int(mx)))
    pk.sort(key=lambda x: (-x[4], -x[1]))
    o.append(f'<details class="pkd"><summary><span class="nm">各店本月 vs 自身歷史高峰（HAUD）</span></summary><div class="tw"><table class="pk"><tr><th>門市</th><th>{mon(L)}</th><th>前高（月份）</th><th>差距</th><th>結果</th></tr>')
    for c, cur, mx, mm, g in pk:
        cls, t = ('pk-new', '新高') if g > 0 else (('pk-eq', '持平') if g == 0 else ('pk-no', '未破'))
        o.append(f'<tr><td>{NM[c]}（{c}）</td><td>{cur}</td><td>{mx}（{lab(mm)}）</td><td>{sgn(g) if g else "0"}</td><td class="{cls}">{t}</td></tr>')
    core5 = ['HAUD', 'HAMD', 'Ultra UD', 'Ultra MD', 'Complete']
    p1 = sum(tot[s] for s in core5); p1L = int(p1[L]); p1h = p1[:P]; p1pk = int(p1h.max()); p1m = p1h.idxmax()
    newl = '、'.join(NM[c] + ('（含重複列）' if c in K.DUP_UNVERIFIED else '') for c, _, _, _, g in pk if g > 0)
    o.append(f'</table></div><div class="note">口徑：前高＝該店 {mon(L)}以前之全期單月最高 HAUD（與恢復缺口所用全期最高同一數字來源）。本月 {sum(g>0 for *_, g in pk)} 家創新高（{newl}），{sum(g==0 for *_, g in pk)} 家持平，{sum(g<0 for *_, g in pk)} 家未破。<b>P1 五支合計版（HAUD＋HAMD＋Ultra UD＋Ultra MD＋Complete）：{mon(L)} {p1L} 盒 vs 前高 {p1pk}（{lab(p1m)}），通路層級{"創新高 " + sgn(p1L-p1pk) if p1L>p1pk else "未破（" + sgn(p1L-p1pk) + "）"}</b>。</div></details>')
    r = S['r_complete_haud']
    o.append(f'<div style="margin-top:14px"><small style="color:#636E7A">Complete–HAUD 相關係數（近 3 月均／現役 26 家）</small><div class="big">r = {r:.3f}</div><div class="note">{K.CORR_NOTE.format(r=f"{r:.3f}")}</div></div></div>\n')

    # ---- 拜訪優先序 前 5
    o.append('<div class="card"><h2>拜訪優先序 前 5</h2>')
    for i, c in enumerate(ORDER[:5]):
        dd = R[c]; t5 = dd['move']; rg = dd['recgap']; cg = 0.4 * dd['cgap']; tn = dd['tnterm']; st = FS[c]
        pc = lambda v: f'{v/t5*100:.0f}%'
        ax, txt = K.PRIO[c]
        txt = txt.format(rg=f'{rg:.2f}', rgp=pc(rg), tn=f'{tn:.2f}', tnp=pc(tn), mult=f'{dd["mult"]:.2f}')
        s7 = f'<small class="s7" style="display:block;font-size:11px;color:#636E7A">影子揭露 S7：僅用恢復缺口排第 {GRANK[c]}</small>' if GRANK[c] != i + 1 else ''
        o.append(f'<details class="prio"><summary><span class="circ" style="background:{STC[st]}">{i+1}</span><span class="nm"><small class="cd">{c}</small>{NAME[c]}</span><span class="axis">{ax}{s7}</span><span class="sc">{t5:.2f}</span></summary><div class="body">\n')
        o.append(f'<div class="comp"><div><small>恢復缺口</small><b>{rg:.2f}</b><small>{pc(rg)}</small></div><div><small>Complete 缺口</small><b>{cg:.2f}</b><small>{pc(cg)}</small></div><div><small>TN 項（折減後）</small><b>{tn:.2f}</b><small>{pc(tn)}</small></div><div><small>TN 倍數</small><b>{dd["mult"]:.2f}</b><small>{st}｜{STN[st]}</small></div></div>\n<p>{txt}</p></div></details>')
    low = sorted([c for c in CODES if R[c]['mult'] < 1], key=lambda c: R[c]['mult'])
    o.append('<div class="note">' + K.PRIO_NOTE.format(low='、'.join(f'{NM[c]} {R[c]["mult"]:.2f}' for c in low)) + '</div></div>\n')

    # ---- 本期 App 警示店對照表（深查 SOP v1.0m 4-3b；名單取自期別設定 APP，gate 比對 App 檔）
    o.append(f'<div class="card"><h2>本期 App 警示店（{len(K.APP)} 家）</h2>')
    o.append('<div class="note" style="margin-top:0">App 名單＝<b>五條緊急店判準</b>（①A 階段止血 ②覆核佇列未定案 ③HAUD ⚠️ 未驗證 ④單店警語未結案 ⑤主軸修正之裁定）＋<b>拜訪優先序前 2 名</b>，上限 6 家、依可搬動量排序（規則主檔第七步）。<b>所以只有優先序前 2 名一定在 App 內</b>；第 3 名以後要符合緊急店判準才會入選。</div>')
    o.append(f'<div class="tw"><table class="pk app" data-codes="{",".join(K.APP)}"><tr><th>#</th><th style="text-align:left">門市／入選判準</th><th>可搬動量</th></tr>')
    for i, c in enumerate(K.APP, 1):
        o.append(f'<tr><td>{i}</td><td style="text-align:left"><b>{NM[c]}（{c}）</b><br><small style="color:#636E7A">{K.APP_CRIT[c]}</small></td><td>{R[c]["move"]:.2f}<br><small style="color:#636E7A">優先序第 {RANK[c]}</small></td></tr>')
    o.append('</table></div>')
    skip = [c for c in ORDER[:5] if c not in K.APP]
    if skip:
        o.append('<div class="note"><b>優先序前 5 名但未入 App：</b>' + '；'.join(f'第 {RANK[c]} 名{NM[c]}——{K.APP_SKIP[c]}' for c in skip) + '。</div>')
    if K.APP_DROP:
        o.append('<div class="note"><b>符合判準但因上限落選：</b>' + '；'.join(f'{NM[c]}（可搬動量 {R[c]["move"]:.2f}）——{K.APP_DROP[c]}' for c in sorted(K.APP_DROP, key=lambda c: -R[c]['move'])) + '。</div>')
    o.append('</div>\n')

    # ---- 下滑 TOP5／Complete 逆勢關注
    o.append('<div class="card"><details><summary><span class="nm">下滑 TOP5／Complete 逆勢關注（點開）</span><span class="st">HAUD 下滑 TOP5／Complete 逆勢關注｜切換</span></summary><div class="body">\n')
    o.append('<input type="radio" name="dn" id="dn-h" class="dnr" checked><input type="radio" name="dn" id="dn-c" class="dnr">\n<div class="dntabs"><label for="dn-h">HAUD</label><label for="dn-c">Complete</label></div>\n')
    p3 = MS[-4:-1]; dl = []
    for c in CODES:
        if c in JOINED: continue
        a_ = H.loc[c, p3].mean(); cur = H.loc[c, L]; prv = H.loc[c, P]
        dl.append((c, a_, cur, round(cur - a_, 2), (cur - a_) / a_ if a_ else 0, prv))
    dl.sort(key=lambda x: (x[3], x[4], x[2], NM[x[0]]))
    m3 = '、'.join(mon(x) for x in p3)
    o.append(f'<div class="dnp" id="dnp-h"><div class="note">以「本月 − 前 3 月均」排序之減量前 5 家（差值取小數 2 位；同分依減幅 % 大者、本月低者、門市名稱）。<b>「前 3 月均」</b>為最新月之前連續 3 個月（{m3}）之均值，每月滾動，與深查之前期（{win(pri)}）／近期（{win(rec)}）視窗不同；<b>「MoM」</b>為上月→本月，僅供參考、不參與排序；<b>「期間高峰」</b>為該店入體系以來 HAUD 單月最高；新加入門市（佑全中城）不列入。<b>此表只揭露、不進三榜、不進 App、不作為緊急店判準。</b>判讀欄之「真實下滑」依主檔第三步框架：近期低於基期（25/09–11 均）≥20%，且均值與中位數雙確認。</div>\n')
    o.append('<div style="font-size:12px;color:#636E7A;margin:4px 0">手機請左右滑動檢視完整欄位</div><div class="tw"><table class="dn"><tr><th>#</th><th class="l">門市</th><th>前 3 月均→本月</th><th>差值</th><th>MoM（上月→本月）</th><th>期間高峰</th><th class="l">規則判讀</th></tr>')
    for i, (c, a_, cur, df_, pct, prv) in enumerate(dl[:5]):
        hs = H.loc[c].dropna(); pkv = int(hs.max()); pkm = hs[hs == pkv].index[-1]
        o.append(f'<tr><td class="c">{i+1}</td><td class="l nmc">{NM[c]}<span class="chip" style="background:{STC[FS[c]]}">{FS[c]}</span></td><td>{fmt(a_)}→{int(cur)}</td><td class="neg">{fmt(df_)}</td><td>{int(prv)}→{int(cur)}（{sgn(cur-prv) if cur!=prv else "0"}）</td><td>{pkv}<small>（{slab(pkm)}）</small></td><td class="l why">{K.DECLINE_WHY[c]}</td></tr>')
    o.append(f'</table></div>\n<div class="note">{K.DECLINE_NOTE}</div>\n</div>\n')
    act = [c for c in CODES if c not in JOINED]
    mult = C.loc[act, rec].sum().sum() / C.loc[act, pri].sum().sum()
    multi = C.loc[:, rec].sum().sum() / C.loc[:, pri].sum().sum()
    zl = []
    for c in act:
        pm = C.loc[c, pri].mean(); rm = C.loc[c, rec].mean(); pmd = C.loc[c, pri].median(); rmd = C.loc[c, rec].median()
        if pm >= 3 and rm <= pm * mult * 0.7 and rmd <= pmd * mult * 0.7:
            o6p = sum(G[s].loc[c, pri].sum() for s in SKUS if s != 'Complete'); o6r = sum(G[s].loc[c, rec].sum() for s in SKUS if s != 'Complete')
            zl.append((c, pm, rm, pm * mult, pm * mult - rm, pmd, rmd, (o6r - o6p) / o6p))
    zl.sort(key=lambda x: -x[4])
    o.append(f'<div class="dnp" id="dnp-c"><div class="note"><b>Complete 逆勢關注名單</b>：每月找出「量夠大、且一季下來明顯跑輸通路」的店，名單寧可短、每家都值得跑。三道門檻：<b>① 量體</b>：前期（{win(pri)}）月均 ≥3 盒；<b>② 逆勢缺口</b>：近期（{win(rec)}）均 ≤ 前期均 × 通路成長倍數 × 0.7，且中位數同樣落後 30% 以上；<b>③ 排序</b>：缺口盒數＝前期均 × 通路成長倍數 − 近期均，由大到小。本期通路成長倍數 = <b>{mult:.3f}</b>（Complete 現役店排除新加入門市，前期月均 {C.loc[act,pri].sum().sum()/3:.1f} → 近期月均 {C.loc[act,rec].sum().sum()/3:.1f}；Kit 2026-11-03 裁定倍數口徑排除佑全中城）。「預期月均」= 若該店跟上通路成長應有的月均；「同店其他 SKU」= 同店 Complete 以外 6 支 SKU 合計，近期 vs 前期。新加入門市（佑全中城）不列入。<b>此表只揭露，不進三榜、不進 App、不作為緊急店判準。</b></div><div style="font-size:12px;color:#636E7A;margin:4px 0">手機請左右滑動檢視完整欄位</div><div class="tw"><table class="dn"><tr><th>#</th><th class="l">門市</th><th>前期</th><th>近期</th><th>預期月均</th><th>缺口（盒／月）</th><th>中位數 前→近</th><th>{mon(L)}方向</th><th>同店其他 SKU</th><th class="l">判讀</th></tr>')
    for i, (c, pm, rm, ex, gap, pmd, rmd, o6) in enumerate(zl):
        pv = [int(C.loc[c, x]) for x in pri]; rv = [int(C.loc[c, x]) for x in rec]; a9, a10 = rv[1], rv[2]
        dirt = f'{a9}→{a10} 回升' if a10 > a9 else (f'{a9}→{a10} 下滑' if a10 < a9 else f'{a9}→{a10} 持平')
        dcol = '#2E7D3A' if a10 > a9 else ('#B93030' if a10 < a9 else '#636E7A')
        os_ = f'{o6*100:+.0f}%'.replace('-', '−'); wd = '來客正常' if o6 > 0.03 else ('整店略弱' if o6 < -0.03 else '整店持平')
        o.append(f'<tr><td class="c">{i+1}</td><td class="l nmc">{NM[c]}<span class="chip" style="background:{STC[FS[c]]}">{FS[c]}</span></td><td>{"、".join(map(str,pv))}<small>（均 {pm:.2f}）</small></td><td>{"、".join(map(str,rv))}<small>（均 {rm:.2f}）</small></td><td>{ex:.2f}</td><td class="neg">−{gap:.2f}</td><td>{pmd:g}→{rmd:g}</td><td style="color:{dcol};font-weight:800">{dirt}</td><td>{os_}</td><td class="l why">{K.COMP_WHY[c].format(o=os_, w=wd)}</td></tr>')
    o.append('</table></div><div class="note">' + K.COMP_NOTE.format(n=len(zl), g=f'{sum(x[4] for x in zl):.0f}', m=f'{mult:.3f}', mi=f'{multi:.3f}') + '</div>\n</div>\n</div></details></div>\n')

    # ---- 四大量池
    A = [c for c in CODES if FS[c] == 'A']
    p1v = sum(max(0, R[c]['pri_m'] - R[c]['rec_m']) for c in A)
    pB = [c for c in CODES if R[c]['Bcond']]; pC = [c for c in CODES if R[c]['Ccond']]
    tnp = sum(R[c]['t_m'] for c in pC); gtot = S['recgap_total']
    o.append('<div class="card"><details><summary><span class="nm">四大量池與計算定義（點開查看公式與數值）</span></summary><div class="body">\n')
    o.append(f'<table class="ind"><tr><td class="l">①止血潛力</td><td>{p1v:.2f}</td><td class="l">Σ max(0, 前期均−近期均)，僅 A 階段</td><td>' + '；'.join(f'{NM[c]} {R[c]["pri_m"]:.2f}−{R[c]["rec_m"]:.2f}＝{R[c]["pri_m"]-R[c]["rec_m"]:.2f}' for c in A) + '</td></tr>\n')
    o.append(f'<tr><td class="l">②恢復缺口</td><td>{gtot:.2f}</td><td class="l">Σ max(0, 全期單月最高×0.85−近期均)，全部現役（含 A；佑全中城依裁定第 7 條不計）</td><td>上期 64.77</td></tr>\n')
    o.append(f'<tr><td class="l">③微量店＋1盒</td><td>{len(S["micro"])} 家 / {len(S["micro"]):.1f}</td><td class="l">全期 HAUD 月均 &lt;3</td><td>{"、".join(NM[c] for c in S["micro"])}</td></tr>\n')
    o.append(f'<tr><td class="l">④-a Complete 順風池</td><td>{S["pool_B"]:.2f}（{len(pB)} 家）</td><td class="l">Σ(Complete 近3月均−HAUD 近3月均)，B 條件店</td><td>{"、".join(f"{NM[c]} {R[c]["c_m"]-R[c]["rec_m"]:.2f}" for c in pB)}</td></tr>\n')
    o.append(f'<tr><td class="l">④-b TN 轉單池</td><td>{tnp:.2f}（{len(pC)} 家）</td><td class="l">Σ(TN+TNF) 近3月均，C 條件店</td><td>5%／10% 假設轉換＝{tnp*0.05:.1f}／{tnp*0.1:.1f} 盒（假設值）</td></tr></table>\n')
    o.append('<div class="note">' + K.POOL_NOTE.format(g=f'{gtot:.2f}', dg=f'{gtot-64.77:.2f}') + '</div></div></details></div>\n')

    # ---- 每店
    ALL = sum(G[s] for s in SKUS)
    o.append('<div class="card"><h2>每店獨立深查</h2>')
    for g in ['A', 'Q', 'B', 'C', 'D', 'E']:
        mem = sorted([c for c in CODES if FS[c] == g], key=lambda c: -R[c]['move'])
        if not mem: continue
        o.append(f'<h2 class="grp" style="color:{STC[g]};border-left-color:{STC[g]}">{g}｜{STN[g]} （{len(mem)} 家）</h2>')
        for c in mem:
            o.append(store_card(c, g, K, R, G, H, ALL, MS, rec, pri, L, P, NAME, RANK))
    o.append('</div>\n')
    o.append(f'<div class="foot">{K.FOOT}</div>\n')
    o.append(open(os.path.join(HERE, 'templates', 'index_tail.html'), encoding='utf-8').read())
    return ''.join(o)


def store_card(c, g, K, R, G, H, ALL, MS, rec, pri, L, P, NAME, RANK):
    d = R[c]; t = K.T[c]; col = STC[g]
    s = H.loc[c].dropna()
    title = f'<small class="cd">{c}</small>{NAME[c]}' + ('（微量店）' if d['micro'] else '')
    o = [f'<details class="store" style="border-left-color:{col}"><summary><span class="nm">{title}</span><span class="st">HAUD 全期 {int(s.sum())} 盒｜近3月均 {d["rec_m"]:.1f}</span></summary><div class="body">']
    rows = {sk: [G[sk].loc[c, x] for x in MS] for sk in SKUS}
    o.append('<h4>① 7-SKU 逐月銷量表</h4><div class="tw">' + skutable(rows, MS) + '</div><h4>② HAUD 透徹分析</h4>')
    o.append(svg([None if pd.isna(H.loc[c, x]) else H.loc[c, x] for x in MS], [lab(x) for x in MS], 250, 'g'))
    pkv = int(s.max()); pkm = s[s == pkv].index[-1]
    hist = H.loc[c, :P].dropna(); hm = int(hist.max()); hmm = hist[hist == hm].index[-1]
    cur = int(H.loc[c, L]); gap = cur - hm
    res = ('pk-new', '新高') if gap > 0 else (('pk-eq', '持平') if gap == 0 else ('pk-no', '未破'))
    growth = '不適用' if d['new'] else (sgn((d['rec_m'] / d['base_m'] - 1) * 100, 1, True) if d['base_m'] > 0 else '不適用（基期 0）')
    bm = '不適用' if d['new'] else f'{d["base_m"]:.2f}'
    core = sum(G[sk].loc[c, rec].sum() for sk in ['HAUD', 'HAMD', 'Ultra UD', 'Ultra MD', 'Complete'])
    share = G['HAUD'].loc[c, rec].sum() / core * 100 if core else 0
    mult = '—' if np.isinf(d['mult']) else f'{d["mult"]:.2f}'
    o.append(f'<table class="ind"><tr><td class="l">基期月均(25/09–11)</td><td>{bm}</td><td class="l">前期月均({win(pri)})</td><td>{d["pri_m"]:.2f}</td><td class="l">近期月均({win(rec)})</td><td>{d["rec_m"]:.2f}</td></tr>\n')
    o.append(f'<tr><td class="l">基期→近期成長</td><td>{growth}</td><td class="l">CV</td><td>{d["cv"]:.2f}</td><td class="l">期間高峰</td><td>{pkv}（{slab(pkm)}）</td></tr>\n')
    o.append(f'<tr><td class="l">恢復缺口</td><td>{"不計" if d["new"] else format(d["recgap"], ".2f")}</td><td class="l">Complete 缺口</td><td>{d["cgap"]:.2f}</td><td class="l">TN 池 / 倍數</td><td>{d["t_m"]:.2f} / {mult}</td></tr>\n')
    o.append(f'<tr><td class="l">佔核心 5 品項</td><td>{share:.1f}%</td><td class="l">可搬動量</td><td>{d["move"]:.2f}</td><td class="l">拜訪優先序名次</td><td>{RANK[c]}</td></tr>\n')
    o.append(f'<tr><td class="l">全期最高月（{mon(L)}前）</td><td>{hm}（{slab(hmm)}）</td><td class="l">本月 vs 最高峰</td><td>{cur}（{sgn(gap) if gap else "0"}）</td><td class="l">結果</td><td class="{res[0]}">{res[1]}</td></tr></table>')
    k, head, body = t['vd']
    vcol = {'ok': '#2E7D3A', 'no': '#B93030', 'un': '#D68910'}[k]; icon = {'ok': '✅', 'no': '❌', 'un': '⚠️'}[k]
    o.append(f'<div class="vd" style="border-left-color:{vcol}"><b>{icon} 真偽判定</b>　{head}：{body}</div>')
    # 獎勵視角（4–6 月獎勵前 → 7–9 月 E1 → E2 各月）
    pre = H.loc[c, ['2026-04', '2026-05', '2026-06']]; e1 = H.loc[c, EVENTS['E1']]
    e2m = [x for x in EVENTS['E2'] if x <= L]
    if not pre.isna().any():
        pm, em = pre.mean(), e1.mean()
        cmp = '高於獎勵前' if cur > pm + 0.5 else ('低於獎勵前' if cur < pm - 0.5 else '與獎勵前持平')
        hm_ = '、'.join(str(int(H.loc[c, x])) for x in e2m)
        cm = '→'.join(str(int(G['Complete'].loc[c, x])) for x in e2m); mm = '→'.join(str(int(G['HAMD'].loc[c, x])) for x in e2m)
        o.append(f'<div style="font-size:13px;color:#636E7A;margin-top:6px"><b>獎勵視角</b>：HAUD 4–6 月均 {pm:.2f}（獎勵前）→ 7–9 月均 {em:.2f}（E1，HAUD 有獎勵）→ E2 各月 {hm_}（HAUD 無獎勵）｜<b>{mon(L)}{cmp}</b>｜同期 E2 獎勵品項 HAMD {mm}、Complete {cm}</div>')
    # S9
    ap_, ar_ = ALL.loc[c, pri].mean(), ALL.loc[c, rec].mean()
    hp_, hr_ = H.loc[c, pri].mean(), H.loc[c, rec].mean()
    if ap_ > 0:
        ch = (ar_ / ap_ - 1) * 100
        sync = '；<b>全店同步下滑，不單獨歸因 HAUD</b>' if ch <= -10 and hr_ < hp_ else ''
        o.append(f'<div style="font-size:12px;color:#636E7A;margin-top:4px">影子揭露 S9：7 品項合計 前期 {ap_:.1f} → 近期 {ar_:.1f}（{sgn(ch,0,True)}）{sync}</div>')
    else:
        o.append('<div style="font-size:12px;color:#636E7A;margin-top:4px">影子揭露 S9：不可計算（前期無銷售）</div>')
    if c in K.DUP_UNVERIFIED:
        a_, b_ = K.DUP_UNVERIFIED[c]
        o.append(f'<div style="font-size:12px;color:#B4500A;margin-top:4px">影子揭露 S5：{mon(L)} HAUD {a_+b_} 盒為兩列（{a_}＋{b_}）加總，含重複列，未驗證</div>')
    M, N = d['M'], d['N']
    src = (f'鎖定表 {K.LOCK_VER}' if c in K.LOCK else '自動（雙規則一致）' if M == N else '覆核佇列') + (f'（{K.RULED[c]}）' if c in K.RULED else '')
    o.append(f'<h4>③ 階段判定</h4><div><b>{g}｜{STN[g]}{K.SUBC.get(c, "")}</b>　定案來源：{src}　｜　規則 M＝{M}／規則 N＝{N}</div>')
    if c in K.LOCK and not (M == N == g):
        o.append(f'<div style="color:#B93030;font-weight:700">鎖定與雙規則不符：鎖定 {g}／M={M}／N={N}，照鎖定執行</div>')
    # S1 / S4
    if d['new']:
        s1 = '不可計算（新加入門市）'
    else:
        lam = d['pri_m'] * 3; lo, hi = stats.poisson.ppf(0.025, lam) / 3, stats.poisson.ppf(0.975, lam) / 3
        s1 = f'近期 vs 前期 {sgn(d["rec_m"]-d["pri_m"],2)}；依前期月均之泊松 95% 範圍 {lo:.2f}～{hi:.2f}，' + ('<b>可能為雜訊</b>' if lo <= d['rec_m'] <= hi else '<b>超出自然波動</b>')
    tag = lambda ws: '、'.join(sorted({e for e, mm in EVENTS.items() for x in ws if x in mm})) or '無'
    o.append(f'<div style="font-size:12px;color:#636E7A;margin-top:4px">影子揭露 S1：{s1}｜S4 獎勵窗口：近期含 {tag(rec)}、前期含 {tag(pri)}、基期 無</div>')
    o.append(f'<h4>④ 拜訪策略</h4><div>{t["strat"]}</div>')
    if K.R1.get(c) == 'real':
        o.append('<div style="font-size:13px;color:#636E7A">法則 R1 觸發（單月 ≥ 基期 3 倍）：依 R1，先查架上庫存是否被打空。</div>')
    elif K.R1.get(c) == 'low':
        o.append('<div style="font-size:13px;color:#636E7A">法則 R1 觸發（單月 ≥ 基期 3 倍）：屬低基期形式觸發，例行查庫存即可。</div>')
    o.append(f'<div class="one"><b>這次最該優先談的一件事：</b>{t["one"]}</div><h4>⑤ 誠實提醒</h4><div>{t["rem"]}</div></div></details>')
    return ''.join(o)


if __name__ == '__main__':
    out = build(sys.argv[1], sys.argv[2])
    open(sys.argv[3], 'w', encoding='utf-8').write(out)
    print('index.html', len(out))
