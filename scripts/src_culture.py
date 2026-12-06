"""한국문화정보원 한눈에보는문화정보조회서비스 (문화포털 culture.go.kr 통합 DB).
공연·전시 / 행사·축제 / 교육·체험을 전국 기관(지자체·박물관·도서관·문화재단 등)에서 모은 데이터.
공공데이터포털 15138937 활용신청 → 같은 DATA_GO_KR_KEY 로 동작."""
import os, re, xml.etree.ElementTree as ET
from common import http, region, norm, clean_sgg, theme, s, KID, ymd, today

NAME = '문화포털 한눈에보는문화정보'
NEEDS = ['DATA_GO_KR_KEY']
BASE = 'https://apis.data.go.kr/B553457/cultureinfo'
ROWS = 500
SVC = {'A': 'show', 'B': 'fest', 'C': 'show'}  # A 공연/전시, B 행사/축제, C 교육/체험


def items(xml_bytes):
    root = ET.fromstring(xml_bytes)
    code = root.findtext('.//resultCode') or root.findtext('.//returnReasonCode')
    if code and code not in ('00', '0000'):
        raise RuntimeError('문화정보 API 오류 ' + code + ' ' + (root.findtext('.//resultMsg') or root.findtext('.//returnAuthMsg') or ''))
    total = int(root.findtext('.//totalCount') or 0)
    return total, [{c.tag: (c.text or '') for c in it} for it in root.iter('item')]


def fetch():
    key = os.environ['DATA_GO_KR_KEY']
    out = []
    for tp, ty in SVC.items():
        page = 1
        while True:
            total, rows = items(http(f'{BASE}/period2', {'serviceKey': key, 'PageNo': page, 'numOfrows': ROWS, 'serviceTp': tp,
                                                         'from': today(-60).replace('-', ''), 'to': today(365).replace('-', '')}, raw=True))
            for x in rows:
                sido = norm(s(x.get('area'))) or region(None, s(x.get('area')))[0]
                if not sido: continue
                nm, realm = s(x.get('title')), s(x.get('realmName'))
                th = theme(nm, realm)
                out.append({'n': nm, 's': ymd(x.get('startDate')), 'e': ymd(x.get('endDate')) or ymd(x.get('startDate')),
                            'p': s(x.get('place')), 'c': realm, 'a': '', 't': '',
                            'u': '',  # 상세 페이지 주소 규칙이 공개돼 있지 않아 비워 둔다(화면에서 검색 링크로 대체)
                            'o': s(x.get('serviceName')) or '문화포털', 'sd': sido, 'sg': clean_sgg(sido, x.get('sigungu')),
                            'k': 1 if (KID.search(nm) or re.search('아동|가족', realm)) else 0, 'im': s(x.get('thumbnail')),
                            'th': th if th != 'etc' or ty == 'fest' else 'art', 'ty': ty, 'id': 'culture:' + s(x.get('seq'))})
            if page * ROWS >= total or not rows: break
            page += 1
    return out
