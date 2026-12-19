#!/usr/bin/env python3
"""三榜排名 rank.html 建置（三榜 SOP 現行最新版；M1 單一來源）。
用法：python3 build_rank.py <本期Excel> <期別設定模組> <輸出 rank.html>
門市名稱一律去「佑全」前綴（規則主檔〈門市稱呼硬規則〉例外④）；排名、並列、🔥 創新高皆由原始檔計算。"""
import importlib.util, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from hauddata import load_raw, clean, names, CLOSED, JOINED

TITLE = {'HAUD': '《玻尿酸30入》', 'Complete': '《全效型．康復力》'}
FOOT = {'HAUD': '佑全連鎖｜HAUD Offtake', 'Complete': '佑全連鎖｜Complete Offtake'}
BD = {'ok': ('ok', '✅ 真實'), 'no': ('no', '❌ 虛假'), 'un': ('un', '⚠️ 未驗證')}


def load_cfg(p):
    s = importlib.util.spec_from_file_location('cfg', p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def table(sku, d, kind, L, P, nm):
    ml, mp = int(L[5:7]), int(P[5:7])
    if kind == 1:
        r = d[d.prev > 0].sort_values(['pct', 'inc', 'code'], ascending=[False, False, True]).head(5)
        h2, sub, col = f'{TITLE[sku]}{ml}月銷售成長率TOP5', f'{L[:4]}年{ml}月 vs {mp}月（盒）', '成長率'
    elif kind == 2:
        r = d.sort_values(['inc', 'pct', 'code'], ascending=[False, False, True]).head(5)
        h2, sub, col = f'{TITLE[sku]}{ml}月銷售成長TOP5', f'{L[:4]}年{ml}月 vs {mp}月（盒）', '成長'
    else:
        r = d.sort_values(['cur', 'inc', 'code'], ascending=[False, False, True]).head(5)
        h2, sub, col = f'{TITLE[sku]}{ml}月銷售量TOP5', f'{L[:4]}年{ml}月（盒）', '銷量'
    o = [f'<section class="blk"><div class="hd"><h2>{h2}</h2><div class="sub">{sub}</div></div>\n<div class="card"><table><tr><th>排名</th><th>門市</th>']
    o.append('<th class="r">上月 → 本月</th>' if kind != 3 else '')
    o.append(f'<th class="r">{col}</th></tr>\n')
    for i, (c, x) in enumerate(r.iterrows(), 1):
        nh = '<span class="nh">🔥 創新高</span>' if x.newhigh else ''
        v = f'{x.pct*100:+.1f}%' if kind == 1 else (f'{x.inc:+.0f}' if kind == 2 else f'{int(x.cur)}')
        v = v.replace('-', '−')
        tr = f'<td class="tr r">{int(x.prev)} → {int(x.cur)}</td>' if kind != 3 else ''
        o.append(f'<tr><td class="rk">{i}</td><td class="nm">{nm[c]}<small>{c}</small></td>{tr}<td class="v r">{nh}{v}</td></tr>\n')
    o.append(f'</table><div class="ft">{FOOT[sku]}</div></div></section>\n')
    return ''.join(o), list(r.index)


def build(xlsx, cfgp):
    K = load_cfg(cfgp); L, P = K.LATEST, K.PREV
    raw = load_raw(xlsx); m = clean(raw); m = m[~m.code.isin(CLOSED)]
    nm = {c: v.replace('佑全', '') for c, v in names(raw).items()}
    head = open(os.path.join(HERE, 'templates', 'rank_head.html'), encoding='utf-8').read()
    head = head.replace(f'佑全 {int(P[5:7])}月三榜', f'佑全 {int(L[5:7])}月三榜')
    o = [head, '<body>\n<div class="back"><a href="index.html">← 回 HAUD 每店深查報告</a></div>\n\n',
         '<input type="radio" name="p" id="p-haud" class="pt" checked><input type="radio" name="p" id="p-comp" class="pt">\n',
         '<div class="tabs"><label for="p-haud">視舒坦玻尿酸30單支</label><label for="p-comp">Complete</label></div>\n']
    tops = {}
    for sku, sid in (('HAUD', 'sec-haud'), ('Complete', 'sec-comp')):
        p = m[m.sku == sku].pivot_table(index='code', columns='ym', values='qty', aggfunc='sum').fillna(0)
        for c, st in JOINED.items():
            if c in p.index: p.loc[c, [x for x in p.columns if x < st]] = np.nan
        d = pd.DataFrame({'prev': p[P], 'cur': p[L]}); d.index.name = None
        d['inc'] = d.cur - d.prev; d['pct'] = np.where(d.prev > 0, d.inc / d.prev, np.nan)
        d['newhigh'] = d.cur > p[[x for x in p.columns if x < L]].max(axis=1); d['code'] = d.index
        o.append(f'\n<div id="{sid}">\n')
        u = []
        for k in (1, 2, 3):
            t, idx = table(sku, d, k, L, P, nm); o.append(t)
            if k < 3: u += [c for c in idx if c not in u]
        tops[sku] = u
        vd = {c: (k, txt) for k, c, txt in K.RANK_VD[sku]}
        miss = [c for c in u if c not in vd]
        if miss: raise SystemExit(f'{sku} 上榜店缺真偽判定：{miss}')
        o.append('<section class="blk"><div class="hd"><h2>上榜門市真偽判定</h2><div class="sub">榜一＋榜二上榜店，依主檔第三步框架逐家判定（表格內只放數字，判定另列於此）</div></div>\n<div class="jd">')
        for c in u:
            k, txt = vd[c]; cls, lb = BD[k]
            o.append(f'<div class="row"><span class="bd {cls}">{lb}</span><div class="tx"><b>{nm[c]}</b><small>{c}</small><br>{txt}</div></div>\n')
        o.append(f'<div class="lg">{K.RANK_LG[sku]}</div>\n<div class="ft">{FOOT[sku]}</div></div></section>\n</div>\n')
    o.append('</body></html>\n')
    return ''.join(o), tops


if __name__ == '__main__':
    out, tops = build(sys.argv[1], sys.argv[2])
    open(sys.argv[3], 'w', encoding='utf-8').write(out)
    print('rank.html', len(out), tops)
