"""아이랑 '갈 수 있는 곳'(늘 열려 있는 장소)을 모아 places/<시도>.json 으로 나눠 저장한다.
행사(events.json)와 달리 장소는 자주 바뀌지 않아서 7일에 한 번만 새로 받는다(--force 로 강제).

출처
- 한국관광공사 TourAPI 지역기반 관광정보(areaBasedList2): 관광지·문화시설·레포츠 (DATA_GO_KR_KEY, 사진 포함)
- 공공데이터 표준데이터(인증키 없음): 박물관·미술관, 도시공원(주제·근린), 도서관, 자연휴양림, 농어촌체험휴양마을, 관광지, 야영장
  python3 scripts/fetch_places.py            # 7일 지났으면 새로 받기
  python3 scripts/fetch_places.py --force
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import http, region, clean_sgg, s, save, load, today, ROOT
from src_standard import download

OUT = os.path.join(ROOT, 'places')
TOUR = 'https://apis.data.go.kr/B551011/KorService2'

# TourAPI 분류(cat3) 중 아이랑 갈 만한 것 → 화면에 보여줄 종류
CAT = {
    'A01010500': '자연·생태', 'A01010600': '휴양림', 'A01010700': '수목원', 'A01011200': '바다', 'A01011700': '호수',
    'A01011900': '동굴', 'A01011400': '바다', 'A01011100': '바다', 'A01010900': '계곡', 'A01020100': '자연·생태',
    'A02010600': '민속마을', 'A02010700': '역사 유적', 'A02010100': '역사 유적', 'A02010200': '역사 유적', 'A02010300': '역사 유적',
    'A02020200': '테마파크', 'A02020600': '테마파크', 'A02020700': '공원', 'A02020800': '유람선',
    'A02030100': '농어촌 체험', 'A02030200': '전통 체험', 'A02030400': '체험', 'A02030600': '거리 구경',
    'A02040400': '견학', 'A02040600': '견학', 'A02040800': '견학', 'A02040900': '견학', 'A02041000': '견학',
    'A02050200': '전망대', 'A02050600': '랜드마크',
    'A02060100': '박물관', 'A02060200': '기념관', 'A02060300': '전시관', 'A02060500': '미술관', 'A02060600': '공연장',
    'A02060900': '도서관', 'A02061100': '전통 체험', 'A02061000': '서점',
}
# 새 TourAPI(KorService2)는 cat3 가 비어 있는 경우가 많아서, 이름으로 종류를 짐작한다(위에서부터 먼저 맞는 것).
NAME_KIND = [(k, re.compile(p)) for k, p in [
    ('어린이도서관', '어린이.*(도서관|독서)'), ('도서관', '도서관'), ('과학관', '과학관|천문|우주|수학문화관|과학'), ('박물관', '박물관|뮤지엄|역사관|기념관|전시관|문학관|홍보관'),
    ('미술관', '미술관|갤러리|아트'), ('체험', '체험|키즈|놀이|공방|만들기|카페|공장'), ('공연장', '예술회관|문화의전당|아트홀|공연장|극장|문화회관|홀$'),
    ('동물·농장', '동물원|목장|농장|아쿠아|수족관|생태관|곤충|버드|새'), ('테마파크', '테마|랜드|월드|파크|유원지|어드벤처'),
    ('수목원', '수목원|식물원|정원'), ('공원', '공원'), ('자연·생태', '숲|휴양림|생태|습지|갈대|자연'),
    ('바다', '해수욕장|해변|바다|등대|해안|포구|항$|섬$|몽돌'), ('계곡', '계곡|폭포|호수|저수지|강$|천$'),
    ('전망·케이블카', '전망|타워|케이블카|출렁다리|스카이|모노레일|레일바이크|루지'), ('민속마을', '민속|옹기|한옥|마을'),
    ('역사 유적', '성$|읍성|궁|향교|유적|서원|고분|암각화|왕릉'), ('문화시설', '문화원|문화센터|문화공간|복합문화|문화창고|센터'),
]]
SKIP_NAME = re.compile('(사|암|묘|비|재|정|각|당|단|총|탑|굴)$|주식회사|㈜|\\(주\\)|식당|맛집|펜션|모텔')


def kind_by_name(nm):
    for k, rx in NAME_KIND:
        if rx.search(nm): return k
    return ''


LEPORTS = re.compile('썰매|스케이트|빙상|키즈|카트|승마|짚|체험|레일바이크|루지|케이블카|아쿠아|워터|수영|캠핑|낚시|트램폴린|클라이밍|볼링|놀이|모노레일|요트|카약|패러|번지')
NOT_KID = re.compile('카지노|골프|성인|나이트|클럽|사격|경마|경륜|경정|사우나|찜질|모텔|호텔|리조트$|성당|교회|묘|납골|추모')


def tour(key):
    out = []
    for ct in ('12', '14', '28'):
        page = 1
        while True:
            j = http(f'{TOUR}/areaBasedList2', {'serviceKey': key, 'MobileOS': 'ETC', 'MobileApp': 'ourtown', '_type': 'json',
                                                 'numOfRows': 1000, 'pageNo': page, 'arrange': 'Q', 'contentTypeId': ct})
            body = j['response']['body']
            items = body['items']['item'] if body.get('items') else []
            if isinstance(items, dict): items = [items]
            for x in items:
                nm, c3 = s(x.get('title')), s(x.get('cat3'))
                if NOT_KID.search(nm): continue
                kind = CAT.get(c3)
                if ct == '28':
                    if not LEPORTS.search(nm): continue
                    kind = '레저·놀이'
                if not kind and not c3:  # 분류가 비어 있으면 이름으로
                    if SKIP_NAME.search(nm): continue
                    kind = kind_by_name(nm) or ('관광지' if ct == '12' else '')
                if not kind: continue
                addr = (s(x.get('addr1')) + ' ' + s(x.get('addr2'))).strip()
                sido, sgg = region(None, addr)
                if not sido: continue
                out.append({'n': nm, 'k': kind, 'sd': sido, 'sg': clean_sgg(sido, sgg), 'a': addr, 't': s(x.get('tel')),
                            'im': (s(x.get('firstimage')) or s(x.get('firstimage2'))).replace('http://', 'https://'),
                            'id': 'tour:' + s(x.get('contentid')), 'sr': 'tour', 'cat': c3 or s(x.get('lclsSystm3'))})
            total = int(body.get('totalCount') or 0)
            print(f'  TourAPI 종류 {ct}: {page * 1000 if page * 1000 < total else total}/{total}')
            if page * 1000 >= total or not items: break
            page += 1
    return out


def fee(v):
    v = s(v)
    return '무료' if v in ('0', '0원') else (f'{int(v):,}원' if v.isdigit() else v[:30])


def hours(o, c):
    o, c = s(o), s(c)
    return f'{o}~{c}' if o and c and o != '00:00' else ''


def standard():
    out = []
    def add(**r):
        sido, sgg = region(r.pop('inst', None), r.get('a'))
        if not sido or not r.get('n'): return
        r.update(sd=sido, sg=clean_sgg(sido, r.get('sg') or sgg), sr='standard')
        out.append({k: v for k, v in r.items() if v})
    for x in download('15017323'):  # 박물관·미술관
        tp = s(x.get('FCLTY_TYPE'))
        add(n=s(x.get('FCLTY_NM')), k='미술관' if '미술' in s(x.get('FCLTY_NM')) else '박물관', a=s(x.get('RDNMADR')) or s(x.get('LNMADR')),
            inst=x.get('INSTT_NM'), t=s(x.get('OPER_PHONE_NUMBER')), u=s(x.get('HOMEPAGE_URL')), c=s(x.get('FCLTY_INTRCN'))[:160],
            fe=fee(x.get('CHILD_CHRGE')), hr=hours(x.get('WEEKDAY_OPER_OPEN_HHMM'), x.get('WEEKDAY_OPER_COLSE_HHMM')), cl=s(x.get('RSTDE_INFO'))[:40],
            ow='대학' if tp == '대학' else '')
    for x in download('15012890'):  # 도시공원: 주제공원 + 넓은 근린공원(3만㎡ 이상)
        se, ar = s(x.get('PARK_SE')), float(s(x.get('PARK_AR')) or 0)
        if se in ('어린이공원', '소공원', '묘지공원'): continue
        if se in ('근린공원', '기타', '') and ar < 30000: continue
        fac = '+'.join(v for v in [s(x.get('AMSMT_FCLTY')), s(x.get('CLTR_FCLTY'))] if v)
        add(n=s(x.get('PARK_NM')), k='공원', a=s(x.get('RDNMADR')) or s(x.get('LNMADR')), inst=x.get('INSTT_NM'), t=s(x.get('PHONE_NUMBER')),
            c=(se + (' · ' + fac.replace('+', ', ') if fac else ''))[:160], fe='무료')
    for x in download('15013109'):  # 도서관 (작은도서관 제외)
        se = s(x.get('LBRRY_SE'))
        if se not in ('공공도서관', '어린이도서관'): continue
        add(n=s(x.get('LBRRY_NM')), k='어린이도서관' if se == '어린이도서관' or '어린이' in s(x.get('LBRRY_NM')) else '도서관',
            a=s(x.get('RDNMADR')), inst=x.get('INSTT_NM'), sg=s(x.get('SIGNGU_NM')), t=s(x.get('PHONE_NUMBER')), u=s(x.get('HOMEPAGE_URL')),
            hr=hours(x.get('SAT_OPER_OPER_OPEN_HHMM'), x.get('SAT_OPER_CLOSE_HHMM')) and '토 ' + hours(x.get('SAT_OPER_OPER_OPEN_HHMM'), x.get('SAT_OPER_CLOSE_HHMM')),
            cl=s(x.get('CLOSE_DAY'))[:40], fe='무료')
    for x in download('15013111'):  # 자연휴양림
        if '미운영' in s(x.get('RCRFRST_NM')): continue
        add(n=s(x.get('RCRFRST_NM')), k='휴양림', a=s(x.get('RDNMADR')), inst=x.get('INSTT_NM'), t=s(x.get('TELEPHONE_NUMBER')),
            u=s(x.get('HOMEPAGE_URL')), c=s(x.get('MAIN_FCLTY_NM')).replace('+', ', ')[:160], fe=fee(x.get('ADMFEE')))
    for x in download('15013113'):  # 농어촌 체험휴양마을
        add(n=s(x.get('EXPRN_VILAGE_NM')), k='농어촌 체험', a=s(x.get('RDNMADR')) or s(x.get('LNMADR')), inst=x.get('INSTT_NM'),
            sg=s(x.get('SIGNGU_NM')), t=s(x.get('PHONE_NUMBER')), u=s(x.get('HOMEPAGE_URL')), im=s(x.get('EXPRN_PIC_URL')),
            c=s(x.get('EXPRN_CN')).replace('+', ', ')[:160])
    for x in download('15021141'):  # 관광지
        add(n=s(x.get('TRRSRT_NM')), k='관광지', a=s(x.get('RDNMADR')) or s(x.get('LNMADR')), inst=x.get('INSTT_NM'), t=s(x.get('PHONE_NUMBER')),
            c=s(x.get('TRRSRT_INTRCN'))[:160])
    for x in download('15021139'):  # 야영장
        if s(x.get('CLOSED_DATE')): continue
        add(n=s(x.get('CAMPG_NM')), k='캠핑장', a=s(x.get('RDNMADR')), inst=x.get('INSTT_NM'), t=s(x.get('OFFICE_PHONE_NUMBER')),
            fe=s(x.get('USE_CHARGE'))[:30])
    return [r for r in out if not NOT_KID.search(r['n'])]


nk = lambda t: re.sub(r'[^0-9a-z가-힣]', '', (t or '').lower())


def merge(rows):
    by = {}
    for r in rows:
        k = (r['sd'], nk(r['n']))
        if k in by:
            g = by[k]
            for f, v in r.items():
                if v and not g.get(f): g[f] = v
            if r['sr'] not in g['sr']: g['sr'] += ',' + r['sr']
        else:
            by[k] = dict(r)
    return list(by.values())


def main(force=False):
    stamp = load('places_stamp.json', {})
    if not force and stamp.get('day', '') > today(-7):
        print('장소는', stamp.get('day'), '에 받았음 → 건너뜀'); return
    report = {}
    rows = []
    for name, fn, need in (('tour', tour, 'DATA_GO_KR_KEY'), ('standard', standard, None)):
        cache = f'places_{name}.json'
        if need and not os.environ.get(need):
            report[name] = '키 없음 → 지난 결과 사용'; got = load(cache)
        else:
            t = time.time()
            try:
                got = fn(os.environ[need]) if need else fn(); save(cache, got)
                report[name] = f'{len(got)}곳 ({time.time() - t:.0f}초)'
            except Exception as e:
                report[name] = f'실패 → 지난 결과 사용: {str(e)[:160]}'; got = load(cache)
        print(' ', name, report[name])
        rows += got
    out = merge(rows)
    os.makedirs(OUT, exist_ok=True)
    per = {}
    for r in out:
        r.pop('id', None); r.pop('cat', None)
        per.setdefault(r['sd'], []).append(r)
    for sd, rs in per.items():
        rs.sort(key=lambda r: (not r.get('im'), r['k'], r['n']))
        with open(os.path.join(OUT, sd + '.json'), 'w', encoding='utf-8') as f:
            f.write('[\n' + ',\n'.join(json.dumps(o, ensure_ascii=False) for o in rs) + '\n]\n')
    with open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump({'updated': time.strftime('%Y-%m-%d %H:%M'), 'total': len(out), 'count': {k: len(v) for k, v in per.items()}, 'sources': report},
                  f, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, 'data', 'places_stamp.json'), 'w') as f: json.dump({'day': today()}, f)
    print(f'장소 {len(out)}곳 →', ', '.join(f'{k} {len(v)}' for k, v in sorted(per.items(), key=lambda kv: -len(kv[1]))[:6]), '…')


if __name__ == '__main__':
    main('--force' in sys.argv)
