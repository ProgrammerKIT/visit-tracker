#!/usr/bin/env python3
"""交付前總檢查（規則主檔〈本期交付物檢查表〉一）。任一失敗 exit 1，必須停止交付。
用法：python3 gate.py --latest 2026-11 --json <App檔> [--json <第二份>] --index index.html \
        --ledger 佑全_期別帳本.md [--facts 佑全_事實表.md] [--rules 規則主檔.md] [--doc SOP.md ...] \
        [--contract-version 2.1] [--haud-total 205] [--excel <本期Excel>]
"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROSTER = re.compile(r'^\| ([^|]+?) \| ([A-Z]\d{4}|\d{4}) \|')  # 事實表名冊之店碼欄
CODE = re.compile(r'(?<![0-9A-Za-z.\-/`_#])([A-Z]\d{4}|1\d{3})(?![0-9\-年月日盒家%．.])')  # 店碼型態；排除年份、日期與數量
CJK = re.compile(r'[一-鿿]')


def run(args):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=HERE)
    return r.returncode, (r.stdout + r.stderr).strip()


def bare_codes(text):
    """回傳未與中文名稱相連之店碼（店碼後 1 字內無中文、且前方括號外無中文名稱）。"""
    hits = []
    for m in CODE.finditer(text):
        after = text[m.end():m.end() + 1]
        before = text[max(0, m.start() - 1):m.start()]
        if CJK.match(after or ' ') or before in '（(':
            continue
        hits.append(text[max(0, m.start() - 12):m.end() + 6].replace('\n', ' '))
    return hits


KNOWN = {}  # 店碼→名稱； 由 --facts 名冊載入；有名冊時只掃已知店碼，避免把尺寸、數量誤判為店碼


def strip_trace(t):
    """移除追溯區（版本沿革、版本紀錄、附錄原文），這些是歷史紀錄不檢查。"""
    t = t.split('# 附錄：', 1)[0].split('# 完整版本沿革', 1)[0].split('## 版本紀錄', 1)[0]
    if '## 版本沿革' in t and '## 檔案架構' in t:
        t = t.split('## 版本沿革', 1)[0] + t.split('## 檔案架構', 1)[1]
    return t


def md_codes(text):
    """主檔群內文掃描：獨立店碼與「店碼在前」寫法（如 1322佑全淡水新市一）皆列出。
    略過：「」內之原文引用、JSON `name` 欄範例與「格式如」反例說明、名冊表之店碼欄。"""
    hits = []
    for line in text.split('\n'):
        if '`name`' in line or '格式如' in line or ROSTER.match(line):
            continue
        for m in CODE.finditer(line):
            if KNOWN and m.group(1) not in KNOWN:
                continue
            if line.rfind('「', 0, m.start()) > line.rfind('」', 0, m.start()):
                continue
            if line[max(0, m.start() - 1):m.start()] in '（(':
                pre = line[:m.start() - 1].rstrip('*')
                nm = KNOWN.get(m.group(1), '')
                if not KNOWN or (nm and (pre.endswith(nm) or pre.endswith(nm.replace('佑全', '')) or pre.endswith(nm + '藥局'))):
                    continue  # 名稱（店碼）合規
            hits.append(line[max(0, m.start() - 12):m.end() + 6])
    return hits


def html_text(html, rank=False):
    """HTML 轉純文字供門市稱呼掃描：去 <head>、<script>，移除版式許可之店碼小字
    （深查 SOP 4-3／4-7 之 <small class="cd">店碼</small> 前綴；三榜 SOP 名下之 <small>店碼</small>），其餘標籤換成空白。"""
    t = re.sub(r'<head>.*?</head>|<script>.*?</script>', ' ', html, flags=re.S)
    t = re.sub(r'<small class="cd">[A-Z]?\d{4}</small>', '', t)
    if rank:
        t = re.sub(r'<small>[A-Z]?\d{4}</small>', '', t)
    t = re.sub(r'<[^>]+>', '\n', t)
    return '\n'.join(x.strip() for x in t.split('\n') if x.strip())


def html_naming(html, rank=False):
    """回傳違規清單：①店碼未置於中文名稱之後 ②深查頁佑全門市漏「佑全」前綴 ③三榜頁門市名仍帶「佑全」。"""
    t = html_text(html, rank)
    bad = [f'店碼：{h}' for h in md_codes(t)]
    for code, nm in KNOWN.items():
        if not nm.startswith('佑全'):
            continue
        short = nm[2:]
        for m in re.finditer(re.escape(short), t):
            has = t[max(0, m.start() - 2):m.start()] == '佑全'
            if t.rfind('「', 0, m.start()) > t.rfind('」', 0, m.start()):
                continue  # 「」內為原文引用（如原始檔異名），不檢查
            if rank and has:
                bad.append(f'三榜頁門市名帶「佑全」：{t[max(0, m.start()-4):m.end()+4]}')
            elif not rank and not has:
                bad.append(f'漏「佑全」前綴：{t[max(0, m.start()-6):m.end()+4]}')
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--latest', required=True); ap.add_argument('--json', action='append', default=[])
    ap.add_argument('--index'); ap.add_argument('--ledger'); ap.add_argument('--facts'); ap.add_argument('--rules'); ap.add_argument('--doc', action='append', default=[])  # 其他 md（兩份 SOP 等）
    ap.add_argument('--rank'); ap.add_argument('--png-dir')
    ap.add_argument('--contract-version'); ap.add_argument('--haud-total'); ap.add_argument('--excel')
    a = ap.parse_args(); fails, notes = [], []
    if a.facts:
        KNOWN.update((m.group(2), m.group(1).strip('* ')) for m in map(ROSTER.match, open(a.facts, encoding='utf-8')) if m)

    for j in a.json:
        d = json.load(open(j, encoding='utf-8'))
        if 'format' in d:
            rc, out = run(['alert_v2_validate.py', j]); (fails if rc else notes).append(f'[v2 自檢] {os.path.basename(j)}：{out}')
        else:
            bad = [s.get('name') for s in d.get('stores', []) if set(s) != {'name', 'channel', 'reason', 'checkpoints'}]
            (fails if bad or set(d) != {'stores'} else notes).append(f'[v1 格式] {os.path.basename(j)}：' + ('鍵不符 ' + str(bad) if bad or set(d) != {'stores'} else '通過'))
        rc, out = run(['timeliness_check.py', a.latest, j] + ([a.index] if a.index else []) + ([a.ledger] if a.ledger and a.index else []))
        (fails if rc else notes).append(f'[時效] {os.path.basename(j)}：{out}')
        for s in d.get('stores', []):
            txt = s.get('reason', '') + '\n'.join(s.get('checkpoints', [])) + '\n'.join(c.get('label', '') for c in s.get('checks', [])) + (s.get('previousResult') or '')
            h = bare_codes(txt)
            if h: fails.append(f'[門市稱呼] {s.get("name")} 內文獨立店碼：{h[:5]}')
        if a.index:
            idx = open(a.index, encoding='utf-8').read()
            miss = [s.get('storeCode') or re.match(r'^[A-Z]?\d+', s['name']).group(0) for s in d.get('stores', [])]
            miss = [c for c in miss if c not in idx]
            (fails if miss else notes).append(f'[跨檔] App 名單店碼皆見於 index.html：' + ('缺 ' + str(miss) if miss else '通過'))
            mm = re.search(r'<table class="pk app" data-codes="([^"]*)"', idx)
            codes = [s_['storeCode'] for s_ in d['stores']] if 'storeCode' in d['stores'][0] else None
            if not mm:
                fails.append('[跨檔] index.html 缺〈本期 App 警示店〉表（深查 SOP 4-3b）')
            elif codes is not None and mm.group(1).split(',') != codes:
                fails.append(f'[跨檔] index.html〈本期 App 警示店〉{mm.group(1)} ≠ App 檔名單與順序 {codes}')
            elif codes is not None:
                notes.append('[跨檔] App 檔名單與順序＝index.html〈本期 App 警示店〉表：通過')

    for f in [a.ledger, a.facts, a.rules] + a.doc:
        if not f: continue
        t = open(f, encoding='utf-8').read()
        body = strip_trace(t)
        h = md_codes(body)
        if h: fails.append(f'[門市稱呼] {os.path.basename(f)} 店碼未置於中文名稱之後 {len(h)} 處：{h[:5]}')
        if a.contract_version:
            old = sorted({v for v in re.findall(r'閉環資料契約[〉》]?[（(]v?(\d+\.\d+)', body) if v != a.contract_version})
            if old: fails.append(f'[版號引用] {os.path.basename(f)} 引用過期契約版號 {old}（現行 {a.contract_version}）')
        if a.haud_total and f == a.ledger and a.haud_total not in body:
            fails.append(f'[跨檔] 期別帳本未見本期 HAUD 月總量 {a.haud_total}')
    if a.haud_total and a.index and a.haud_total not in open(a.index, encoding='utf-8').read():
        fails.append(f'[跨檔] index.html 未見本期 HAUD 月總量 {a.haud_total}')
    if a.excel:
        rc, out = run(['regress.py', a.excel]); (fails if rc else notes).append(f'[回歸] {out}')

    # ---- HTML 門市稱呼與三榜 PNG（2026-12-03 起強制；原為人工確認項）
    mon = f'{int(a.latest[5:7])}月'
    for f, isrank in ((a.index, False), (a.rank, True)):
        if not f: continue
        if not KNOWN: fails.append(f'[門市稱呼] {os.path.basename(f)}：須帶 --facts 才能掃描'); continue
        h = html_naming(open(f, encoding='utf-8').read(), isrank)
        (fails if h else notes).append(f'[門市稱呼] {os.path.basename(f)}：' + (f'{len(h)} 處違規 {h[:6]}' if h else '通過'))
    if a.index and not a.rank:
        fails.append('[同期] 未帶 --rank：index.html 與 rank.html 必須同期檢查')
    if a.rank:
        r = open(a.rank, encoding='utf-8').read()
        if f'》{mon}銷售' not in r:
            fails.append(f'[同期] rank.html 標題月份不是 {mon}')
        if not a.png_dir:
            fails.append('[三榜 PNG] 未帶 --png-dir（三榜 SOP：每張榜須附 430px、3 倍 PNG）')
        else:
            need = [f'rank_{a.latest}_{p}_{i}.png' for p in ('HAUD', 'Complete') for i in (1, 2, 3)]
            miss = [n for n in need if not os.path.exists(os.path.join(a.png_dir, n))]
            stale = [n for n in need if n not in miss and os.path.getmtime(os.path.join(a.png_dir, n)) < os.path.getmtime(a.rank)]
            if miss or stale:
                fails.append(f'[三榜 PNG] 缺 {miss} 舊於 rank.html {stale}（請跑 export_rank_png.py）')
            else:
                try:
                    import struct
                    bad = [n for n in need if struct.unpack('>I', open(os.path.join(a.png_dir, n), 'rb').read()[16:20])[0] != 1290]
                except Exception as e:
                    bad = [str(e)]
                (fails if bad else notes).append('[三榜 PNG] 6 張 430px×3 ' + (f'寬度不符 {bad}' if bad else '通過'))

    for n in notes: print('✅', n)
    for f in fails: print('❌', f)
    print('總檢查：' + ('失敗，停止交付' if fails else '通過'))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
