#!/usr/bin/env python3
"""App 警示檔 v2（yq-alert-2）建置；格式依閉環契約現行最新版第 2 節。
用法：python3 build_alert_v2.py <期別設定模組> <輸出.json>；交付前另跑 alert_v2_validate.py 與 timeliness_check.py。"""
import importlib.util, json, sys
CORE = [
 {"id":"core.shelf_haud","label":"架上 HAUD 盒數","type":"number","unit":"盒","min":0,"max":999},
 {"id":"core.stock_status","label":"HAUD 庫存狀態","type":"single","options":["正常","偏低","斷貨","未確認"]},
 {"id":"core.push_sku","label":"店員現在主推哪一支","type":"single","options":["HAUD","HAMD","Complete","其他","沒特別推","未詢問"],"otherTextOption":"其他"},
 {"id":"core.main_action","label":"本店主軸動作","type":"single","options":["做了","忘了","店員不配合","不適用"]}]


def main(cfgp, out):
    s = importlib.util.spec_from_file_location('cfg', cfgp); K = importlib.util.module_from_spec(s); s.loader.exec_module(K)
    doc = {'format': 'yq-alert-2', 'salesMonth': K.LATEST, 'visitMonth': K.VISIT, 'channel': '佑全', 'coreChecks': CORE,
           'stores': [{'name': a['name'], 'storeCode': a['code'], 'channel': '佑全', 'reason': a['reason'],
                       'checkpoints': a['checkpoints'], 'checks': a['checks'], 'previousResult': a['prev']} for a in K.ALERT]}
    open(out, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
    print('alert v2', len(doc['stores']), [a['code'] for a in K.ALERT])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
