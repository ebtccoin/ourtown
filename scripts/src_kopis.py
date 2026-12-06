"""KOPIS 공연예술통합전산망 Open API (예술경영지원센터).
전국 공연장(대학 공연장 포함)에 신고된 연극·뮤지컬·콘서트·무용·국악·아동공연 등 + KOPIS 축제 목록.
kopis.or.kr 회원가입 → 오픈API 서비스키 신청 → GitHub Secret KOPIS_KEY."""
import os, re, time, datetime as dt, xml.etree.ElementTree as ET
from common import http, region, norm, clean_sgg, theme, s, KID, ymd

NAME = 'KOPIS 공연예술통합전산망'
NEEDS = ['KOPIS_KEY']
BASE = 'https://www.kopis.or.kr/openApi/restful'
ROWS = 100
PAST, AHEAD, WINDOW = 30, 240, 31  # 조회 기간(일). KOPIS 목록 조회는 한 번에 31일까지라 나눠서 부른다.


def call(path, **params):
    params['service'] = os.environ['KOPIS_KEY']
    body = http(f'{BASE}/{path}', params, raw=True, timeout=60)
    root = ET.fromstring(body)
    err = root.findtext('.//returncode') or root.findtext('.//errmsg')
    if err and root.find('.//db') is None and err not in ('00',):
        raise RuntimeError('KOPIS 오류: ' + err)
    return [{c.tag: (c.text or '') for c in db} for db in root.iter('db')]


def pages(path, **params):
    page = 1
    while True:
        rows = call(path, cpage=page, rows=ROWS, **params)
        yield from rows
        if len(rows) < ROWS or page >= 300: return
        page += 1
        time.sleep(0.2)


def windows():
    d = dt.date.today() - dt.timedelta(days=PAST)
    end = dt.date.today() + dt.timedelta(days=AHEAD)
    while d < end:
        e = min(d + dt.timedelta(days=WINDOW - 1), end)
        yield d.strftime('%Y%m%d'), e.strftime('%Y%m%d')
        d = e + dt.timedelta(days=1)


FAC = lambda n: re.sub(r'\s*[\(\[].*?[\)\]]', '', s(n)).replace(' ', '')


def facilities():
    """공연시설 목록 → (시도, 시설명) → 시군구. 목록 조회엔 시군구가 없어서 이걸로 채운다."""
    m = {}
    try:
        for f in pages('prfplc'):
            sd = norm(f.get('sidonm')) or region(None, f.get('sidonm'))[0]
            if sd: m[(sd, FAC(f.get('fcltynm')))] = clean_sgg(sd, f.get('gugunnm'))
    except Exception as e:
        print('  공연시설 목록 실패(시군구 없이 진행):', e)
    return m


def genre_theme(genre, kid):
    """KOPIS 장르로 그림 테마를 정한다(제목 단어로 정하면 '쌀롱' → 음식처럼 엉뚱해져서)."""
    if kid: return 'kids'
    if '국악' in genre: return 'tradition'
    if any(w in genre for w in ('음악', '뮤지컬', '클래식', '오페라')): return 'music'
    if any(w in genre for w in ('연극', '무용', '서커스', '마술', '복합')): return 'art'
    return None


def fetch():
    fac = facilities()
    kids = set()
    for st, ed in windows():
        for x in pages('pblprfr', stdate=st, eddate=ed, kidstate='Y'):
            kids.add(x.get('mt20id'))
    out, seen = [], set()
    for path, ty in (('pblprfr', 'show'), ('prffest', 'fest')):
        for st, ed in windows():
            for x in pages(path, stdate=st, eddate=ed):
                pid = s(x.get('mt20id'))
                if not pid or pid in seen: continue
                seen.add(pid)
                sido = norm(x.get('area')) or region(None, x.get('area'))[0]
                if not sido: continue
                nm, genre, place = s(x.get('prfnm')), s(x.get('genrenm')), s(x.get('fcltynm'))
                th = genre_theme(genre, pid in kids) or theme(nm, genre)
                out.append({'n': nm, 's': ymd(x.get('prfpdfrom')), 'e': ymd(x.get('prfpdto')) or ymd(x.get('prfpdfrom')),
                            'p': place, 'c': genre + (' · 오픈런' if s(x.get('openrun')) == 'Y' else ''), 'a': '', 't': '',
                            'u': f'https://www.kopis.or.kr/por/db/pblprfr/pblprfrView.do?menuId=MNU_00020&mt20Id={pid}',
                            'o': 'KOPIS', 'sd': sido, 'sg': fac.get((sido, FAC(place)), ''),
                            'k': 1 if (pid in kids or KID.search(nm) or '아동' in genre) else 0,
                            'im': s(x.get('poster')).replace('http://', 'https://'),
                            'th': th if th != 'etc' else 'music', 'ty': ty, 'id': 'kopis:' + pid})
    return out
