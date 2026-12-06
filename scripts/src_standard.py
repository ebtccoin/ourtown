"""공공데이터포털 표준데이터 2종 (인증키 없이 파일 다운로드).
- 전국문화축제표준데이터 (15013104)
- 전국공연행사정보표준데이터 (15013106)"""
import urllib.parse
from common import http, region, theme, s, KID, KID_AGE, today

NAME = '공공데이터 표준(축제·공연행사)'
NEEDS = []


def download(pk):
    h = http(f'https://www.data.go.kr/download/columList.json?pk={pk}&ext=JSON')
    q = [('publicDataPk', pk), ('svcTableNm', h['tableVO']['svcTableNm']), ('perPage', '20000'), ('page', '1'),
         ('totalCount', str(h['totalCount']))] + [('colNmList', c) for c in h['tableVO']['colNmList']]
    return http('https://www.data.go.kr/download/standard.json?' + urllib.parse.urlencode(q), timeout=180)


def fetch():
    out = []
    for x in download('15013104'):
        addr = s(x.get('RDNMADR')) or s(x.get('LNMADR'))
        sido, sgg = region(x.get('INSTT_NM'), addr)
        if not sido: continue
        nm, co = s(x['FSTVL_NM']), s(x.get('FSTVL_CO'))
        out.append({'n': nm, 's': x['FSTVL_START_DATE'], 'e': x['FSTVL_END_DATE'], 'p': s(x.get('OPAR')), 'c': co[:300], 'a': addr,
                    't': s(x.get('PHONE_NUMBER')), 'u': s(x.get('HOMEPAGE_URL')), 'o': s(x.get('MNNST_NM')), 'sd': sido, 'sg': sgg,
                    'k': 1 if KID.search(nm + ' ' + co) else 0, 'r': x.get('REFERENCE_DATE', ''), 'th': theme(nm, co), 'ty': 'fest'})
    cut = today(-200)
    for x in download('15013106'):
        if (x.get('EVENT_END_DATE') or x.get('EVENT_START_DATE') or '') < cut: continue
        addr = s(x.get('RDNMADR')) or s(x.get('LNMADR'))
        sido, sgg = region(None, addr)
        if not sido: sido, sgg = region(x.get('INSTT_NM'), '')
        if not sido: continue
        nm, co, age = s(x['EVENT_NM']), s(x.get('EVENT_CO')), s(x.get('ENTNC_AGE'))
        t1, t2 = s(x.get('EVENT_START_TIME')), s(x.get('EVENT_END_TIME'))
        th = theme(nm, co)
        out.append({'n': nm, 's': x['EVENT_START_DATE'], 'e': x.get('EVENT_END_DATE') or x['EVENT_START_DATE'], 'p': s(x.get('OPAR')), 'c': co[:300],
                    'a': addr, 't': s(x.get('PHONE_NUMBER')), 'u': s(x.get('HOMEPAGE_URL')), 'o': s(x.get('INSTT_NM')), 'sd': sido, 'sg': sgg,
                    'k': 1 if (KID.search(nm + ' ' + co) or KID_AGE.search(age)) else 0, 'r': x.get('REFERENCE_DATE', ''),
                    'th': th if th != 'etc' else 'music', 'ty': 'show', 'ag': age[:40],
                    'fe': (s(x.get('ADMFEE')) or s(x.get('CHRGE_INFO')))[:60], 'tm': (t1 + ('~' + t2 if t2 else '')) if t1 else ''})
    return out
