"""AI 없이(무료) 블로그·카페·뉴스 글에서 행사 이름·날짜·지역을 규칙으로 뽑는다.

- 날짜: '12월 20일', '12.20', '2026.12.20', '12.20~1.31', '12월 20일~31일' 같은 표현
- 지역: 시도 이름 + 지금까지 모은 행사 데이터에 나온 시군구 이름 사전(수원시 → '수원'도 인식)
- 이름: 제목에서 '…축제/페스티벌/마켓/박람회/공연/전시…'로 끝나는 말
날짜·지역·이름이 모두 확인될 때만 행사로 넣는다(틀린 정보보다 빠뜨리는 게 낫다)."""
import re, datetime as dt
from common import load, norm, theme, KID, SIDO, ALIAS, today

EVENT_WORD = r'(?:축제|페스티벌|페스타|마켓|장터|박람회|한마당|문화제|대축제|빛축제|불꽃축제|콘서트|공연|전시회|전시|체험전|체험|행사|개막식|퍼레이드|축전|대회)'
NAME = re.compile(r'((?:20\d\d\s*)?(?:제\s*\d+\s*회\s*)?[0-9A-Za-z가-힣·&\'\s]{1,24}?' + EVENT_WORD + r')')
BAD_NAME = re.compile(r'^(?:\s*(?:이번|주말|추천|가볼만한|근교|국내|전국|겨울|12월|1월|2월|무료|아이와|아이랑|가족|후기|일정|정보|총정리|모음|베스트|top\s*\d+|\d+곳)\s*)+' + EVENT_WORD + r'$', re.I)

# 날짜 표현: (년)?월 일 [~ (년)?(월)? 일]
D1 = r'(?:(20\d\d)\s*[.년/-]\s*)?(\d{1,2})\s*(?:월|[./])\s*(\d{1,2})\s*일?'
RANGE = re.compile(D1 + r'(?:\s*\([^)]{1,3}\))?\s*(?:~|-|–|부터|∼)\s*(?:(20\d\d)\s*[.년/-]\s*)?(?:(\d{1,2})\s*(?:월|[./])\s*)?(\d{1,2})\s*일?')
SINGLE = re.compile(D1)

_sgg = None


def sgg_dict():
    """지금까지 모은 공식 데이터에서 (시군구 → 시도) 사전을 만든다. 여러 시도에 있는 이름(중구 등)은 시도와 같이 나올 때만 쓴다."""
    global _sgg
    if _sgg is not None: return _sgg
    m = {}
    for f in ('src_standard.json', 'src_tour.json', 'src_culture.json', 'src_kopis.json'):
        for e in load(f):
            if e.get('sg') and e.get('sd'): m.setdefault(e['sg'], set()).add(e['sd'])
    out = {}
    for sg, sds in m.items():
        out[sg] = sds
        base = re.sub('(시|군)$', '', sg)
        if len(base) >= 2 and base != sg and not norm(base): out.setdefault(base, set()).update(sds)
    _sgg = out
    return out


def find_region(text):
    sido = None
    for name in sorted(list(ALIAS) + SIDO, key=len, reverse=True):
        if name in text and not (name in ('광주', '광주시') and '경기 광주' in text):
            sido = norm(name); break
    sg_found = None
    for sg, sds in sorted(sgg_dict().items(), key=lambda x: -len(x[0])):
        if len(sg) < 2 or sg not in text: continue
        if sido and sido not in sds: continue
        if not sido and len(sds) > 1: continue
        sg_found = sg; sido = sido or next(iter(sds)); break
    if sg_found and not re.search('(시|군|구)$', sg_found):  # '수원' → '수원시'
        full = [k for k in sgg_dict() if re.sub('(시|군)$', '', k) == sg_found and sido in sgg_dict()[k] and k != sg_found]
        sg_found = full[0] if full else ''
    return sido, sg_found or ''


def _date(y, m, d, ref):
    m, d = int(m), int(d)
    if not (1 <= m <= 12 and 1 <= d <= 31): return None
    if y: y = int(y)
    else:  # 연도가 없으면 글 작성일 기준으로 가장 가까운 날짜(작성 월보다 3달 이상 앞이면 다음 해)
        y = ref.year + (1 if m < ref.month - 2 else 0)
    try: return dt.date(y, m, d)
    except ValueError: return None


def find_dates(text, ref_str):
    ref = dt.date.fromisoformat(ref_str) if ref_str else dt.date.today()
    r = RANGE.search(text)
    if r:
        s = _date(r.group(1), r.group(2), r.group(3), ref)
        em = r.group(5) or r.group(2)
        e = _date(r.group(4) or (s.year if s else None), em, r.group(6), ref) if s else None
        if s and e and e < s: e = _date(s.year + 1, em, r.group(6), ref)
        if s and e and (e - s).days <= 200: return s.isoformat(), e.isoformat()
    m = SINGLE.search(text)
    if m:
        s = _date(m.group(1), m.group(2), m.group(3), ref)
        if s: return s.isoformat(), s.isoformat()
    return None, None


def find_name(title):
    t = re.sub(r'\[[^\]]*\]|\([^)]*\)|<[^>]*>|[#|"“”‘’!?…~]', ' ', title)
    best = None
    for m in NAME.finditer(t):
        n = re.sub(r'\s+', ' ', m.group(1)).strip(' ·&\'')
        n = re.sub(r'^(?:\d{1,2}월|이번 ?주말?|주말|오늘|내일|드디어|올해|무료|아이와|아이랑|가족과|추천|가볼만한 ?곳)\s+', '', n)
        if len(n) < 4 or BAD_NAME.match(n): continue
        if not best or len(n) > len(best): best = n
    return best


def extract(doc):
    """doc: {'title','text','date'} → 행사 dict 또는 None (ai_extract.to_row 와 같은 형식의 입력)"""
    title, text = doc['title'], doc['text']
    name = find_name(title)
    if not name: return None
    s, e = find_dates(title + ' ' + text, doc.get('date'))
    if not s or e < today() or s > today(300): return None
    sido, sgg = find_region(title + ' ' + text)
    if not sido: return None
    show = re.search(r'공연|콘서트|전시|체험', name) and not re.search(r'축제|페스티벌|마켓', name)
    return {'name': name, 'start': s, 'end': e, 'place': '', 'address': '', 'sido': sido, 'sigungu': sgg,
            'type': 'show' if show else 'fest', 'kids': bool(KID.search(title + text)), 'summary': text[:200], 'fee': ''}
