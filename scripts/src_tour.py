"""한국관광공사 국문 관광정보 서비스(TourAPI 4.0) 행사정보조회 searchFestival2.
공공데이터포털 15101578 활용신청 → 일반 인증키(Decoding)를 GitHub Secret DATA_GO_KR_KEY 로 넣는다.
행사 대표사진(firstimage)이 들어 있어 카드에 실제 사진을 보여 줄 수 있다."""
import os
from common import http, region, theme, s, KID, ymd, today

NAME = '한국관광공사 TourAPI 행사정보'
NEEDS = ['DATA_GO_KR_KEY']
BASE = 'https://apis.data.go.kr/B551011/KorService2'


def fetch():
    key = os.environ['DATA_GO_KR_KEY']
    out, page = [], 1
    while True:
        j = http(f'{BASE}/searchFestival2', {'serviceKey': key, 'MobileOS': 'ETC', 'MobileApp': 'ourtown', '_type': 'json',
                                              'numOfRows': 1000, 'pageNo': page, 'arrange': 'C',
                                              'eventStartDate': today(-120).replace('-', '')})
        body = j['response']['body']
        items = body['items']['item'] if body.get('items') else []
        if isinstance(items, dict): items = [items]
        for x in items:
            addr = (s(x.get('addr1')) + ' ' + s(x.get('addr2'))).strip()
            sido, sgg = region(None, addr)
            if not sido: continue
            nm = s(x.get('title'))
            out.append({'n': nm, 's': ymd(x.get('eventstartdate')), 'e': ymd(x.get('eventenddate')) or ymd(x.get('eventstartdate')),
                        'p': '', 'c': '', 'a': addr, 't': s(x.get('tel')),
                        'u': '',  # '대한민국 구석구석' 상세 주소는 contentid 와 다른 ID를 써서 비워 둔다(화면에서 검색 링크로 대체)
                        'o': '한국관광공사', 'sd': sido, 'sg': sgg, 'k': 1 if KID.search(nm) else 0,
                        'im': (s(x.get('firstimage')) or s(x.get('firstimage2'))).replace('http://', 'https://'), 'th': theme(nm, ''), 'ty': 'fest',
                        'r': ymd(x.get('modifiedtime')), 'id': 'tour:' + s(x.get('contentid'))})
        total = int(body.get('totalCount') or 0)
        if page * 1000 >= total or not items: break
        page += 1
    return out
