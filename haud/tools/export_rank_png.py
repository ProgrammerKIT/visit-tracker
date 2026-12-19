#!/usr/bin/env python3
"""三榜 PNG 匯出（三榜 SOP：每張榜單獨一張，430px 寬、3 倍解析，供傳 LINE）。
用法：python3 export_rank_png.py <rank.html> <最新月 YYYY-MM> <輸出資料夾>
產出 rank_<YYYY-MM>_HAUD_1..3.png、rank_<YYYY-MM>_Complete_1..3.png（1＝成長率、2＝成長、3＝銷量）。
需 playwright（chromium）。gate.py --png-dir 會檢查 6 張皆存在、寬 1290px、且不舊於 rank.html。"""
import asyncio, os, sys
from playwright.async_api import async_playwright


async def main(html, ym, out):
    os.makedirs(out, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 430, 'height': 900}, device_scale_factor=3)
        await pg.goto('file://' + os.path.abspath(html)); await pg.wait_for_timeout(200)
        # 截圖專用樣式：卡片固定 430px（頁面本身不改）
        await pg.add_style_tag(content='body{margin:0!important;padding:0!important} .blk{width:430px!important;max-width:430px!important;margin:0!important;padding:18px 14px 20px!important;box-sizing:border-box!important;background:#FCF1E6}')
        n = 0
        for prod, sec, lab in (('HAUD', '#sec-haud', 'p-haud'), ('Complete', '#sec-comp', 'p-comp')):
            await pg.click(f'label[for="{lab}"]'); await pg.wait_for_timeout(150)
            cards = await pg.query_selector_all(f'{sec} > section.blk:has(> .card)')
            if len(cards) != 3:
                raise SystemExit(f'{prod}：找到 {len(cards)} 張榜（應為 3）')
            for i, c in enumerate(cards, 1):
                await c.screenshot(path=os.path.join(out, f'rank_{ym}_{prod}_{i}.png')); n += 1
        await b.close()
    print(f'三榜 PNG {n} 張 → {out}')


if __name__ == '__main__':
    asyncio.run(main(*sys.argv[1:4]))
