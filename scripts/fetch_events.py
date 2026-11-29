"""공공데이터포털 표준데이터 2종을 인증키 없이 받아 events.json을 만든다.
- 전국문화축제표준데이터 (15013104)
- 전국공연행사정보표준데이터 (15013106)
사용: python3 scripts/fetch_events.py events.json"""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from theme import theme

UA = {'User-Agent': 'Mozilla/5.0'}
def get(url):
    for i in range(8):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180))
        except Exception as e:
            print('retry', i, e); time.sleep(6)
    raise SystemExit('download failed: ' + url[:80])

def download(pk):
    h = get(f'https://www.data.go.kr/download/columList.json?pk={pk}&ext=JSON')
    q = [('publicDataPk', pk), ('svcTableNm', h['tableVO']['svcTableNm']), ('perPage', '20000'), ('page', '1'),
         ('totalCount', str(h['totalCount']))] + [('colNmList', c) for c in h['tableVO']['colNmList']]
    return get('https://www.data.go.kr/download/standard.json?' + urllib.parse.urlencode(q))

SIDO = ['서울특별시','부산광역시','대구광역시','인천광역시','광주광역시','대전광역시','울산광역시','세종특별자치시','경기도','강원특별자치도','충청북도','충청남도','전북특별자치도','전라남도','전남광주통합특별시','경상북도','경상남도','제주특별자치도']
ALIAS = {'서울':'서울특별시','부산':'부산광역시','대구':'대구광역시','인천':'인천광역시','광주':'광주광역시','대전':'대전광역시','울산':'울산광역시','세종':'세종특별자치시','경기':'경기도','강원':'강원특별자치도','강원도':'강원특별자치도','충북':'충청북도','충남':'충청남도','전북':'전북특별자치도','전라북도':'전북특별자치도','전남':'전라남도','경북':'경상북도','경남':'경상남도','제주':'제주특별자치도','제주도':'제주특별자치도'}
norm = lambda t: t if t in SIDO else ALIAS.get(t)
SGG = re.compile('(시|군|구)$')

def region(inst_nm, addr_str):
    inst = (inst_nm or '').split(); addr = (addr_str or '').split()
    sido = sgg = None
    if inst and norm(inst[0]):
        sido = norm(inst[0]); sgg = inst[1] if len(inst) > 1 and SGG.search(inst[1]) else None
    if not sgg and addr and norm(addr[0]):
        sido = sido or norm(addr[0])
        if norm(addr[0]) == sido and len(addr) > 1 and SGG.search(addr[1]): sgg = addr[1]
    if not sido:
        for i, t in enumerate(inst):
            if norm(t):
                sido = norm(t); sgg = inst[i+1] if len(inst) > i+1 and SGG.search(inst[i+1]) else None; break
    if sido == '세종특별자치시': sgg = None
    return sido, sgg or ''

KID_FEST = re.compile('어린이|아이|키즈|가족|유아|아동|동화|놀이|썰매|자녀|육아|패밀리|키드')
KID_SHOW = re.compile('어린이|키즈|가족|유아|아동|동화|인형극|그림책|자녀|패밀리|키드|산타|체험|놀이|아기|베이비|방학')
KID_AGE = re.compile('개월|유아|미취학|[3-6]세|36|48')
s = lambda v: (v or '').strip()

def main(out_path):
    out, seen = [], set()
    for x in download('15013104'):
        addr = s(x.get('RDNMADR')) or s(x.get('LNMADR'))
        sido, sgg = region(x.get('INSTT_NM'), addr)
        key = (s(x['FSTVL_NM']), x['FSTVL_START_DATE'])
        if not sido or key in seen: continue
        seen.add(key)
        nm, co = s(x['FSTVL_NM']), s(x.get('FSTVL_CO'))
        out.append({'n': nm, 's': x['FSTVL_START_DATE'], 'e': x['FSTVL_END_DATE'], 'p': s(x.get('OPAR')), 'c': co[:300], 'a': addr,
                    't': s(x.get('PHONE_NUMBER')), 'u': s(x.get('HOMEPAGE_URL')), 'o': s(x.get('MNNST_NM')), 'sd': sido, 'sg': sgg,
                    'k': 1 if KID_FEST.search(nm + ' ' + co) else 0, 'r': x.get('REFERENCE_DATE', ''), 'th': theme(nm, co), 'ty': 'fest'})
    cut = time.strftime('%Y-%m-%d', time.localtime(time.time() - 200 * 86400))
    for x in download('15013106'):
        if (x.get('EVENT_END_DATE') or x.get('EVENT_START_DATE') or '') < cut: continue
        addr = s(x.get('RDNMADR')) or s(x.get('LNMADR'))
        sido, sgg = region(None, addr)
        if not sido: sido, sgg = region(x.get('INSTT_NM'), '')
        key = (s(x['EVENT_NM']), x['EVENT_START_DATE'], s(x.get('OPAR')))
        if not sido or key in seen: continue
        seen.add(key)
        nm, co, age = s(x['EVENT_NM']), s(x.get('EVENT_CO')), s(x.get('ENTNC_AGE'))
        t1, t2 = s(x.get('EVENT_START_TIME')), s(x.get('EVENT_END_TIME'))
        th = theme(nm, co)
        out.append({'n': nm, 's': x['EVENT_START_DATE'], 'e': x.get('EVENT_END_DATE') or x['EVENT_START_DATE'], 'p': s(x.get('OPAR')), 'c': co[:300],
                    'a': addr, 't': s(x.get('PHONE_NUMBER')), 'u': s(x.get('HOMEPAGE_URL')), 'o': s(x.get('INSTT_NM')), 'sd': sido, 'sg': sgg,
                    'k': 1 if (KID_SHOW.search(nm + ' ' + co) or KID_AGE.search(age)) else 0, 'r': x.get('REFERENCE_DATE', ''),
                    'th': th if th != 'etc' else 'music', 'ty': 'show', 'ag': age[:40],
                    'fe': (s(x.get('ADMFEE')) or s(x.get('CHRGE_INFO')))[:60], 'tm': (t1 + ('~' + t2 if t2 else '')) if t1 else ''})
    out.sort(key=lambda o: o['s'] or '')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('[\n' + ',\n'.join(json.dumps(o, ensure_ascii=False) for o in out) + '\n]\n')
    print(len(out), 'events')

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'events.json')
