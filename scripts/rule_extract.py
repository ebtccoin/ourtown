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
        n = re.sub(r'^(?:(?:\d{1,2}월\s*\d{0,2}일?|\d{1,2}일|개막|이번 ?주말?|주말|오늘|내일|드디어|올해|무료|아이와|아이랑|가족과|추천|가볼만한 ?곳)\s*)+', '', n).strip()
        if len(n) < 4 or BAD_NAME.match(n): continue
        if not best or len(n) > len(best): best = n
    return best


ABROAD = re.compile(r'라오스|비엔티안|나트랑|세부|괌|발리|사이판|삿포로|홋카이도|일본|도쿄|오사카|후쿠오카|교토|대만|타이베이|홍콩|마카오|태국|방콕|베트남|다낭|싱가포르|유럽|독일|프랑스|파리|런던|뉴욕|미국|해외|중국|상하이')
ROUNDUP = re.compile(r'총정리|모음|BEST|베스트|추천|TOP ?\d|가볼 ?만한 ?곳|리스트|\d+ ?곳|\d+ ?선|전국|이번 ?주 ?(?:행사|축제)|주말 ?(?:행사|축제)', re.I)
GENERIC = re.compile(r'20\d\d년?|제?\d+회|\d+월|\d+일|전국|크리스마스|성탄|겨울|연말|빛|불빛|축제|페스티벌|페스타|마켓|장터|공연|체험|전시회?|행사|무료|주말|거리|가족|어린이|아이|특별한|올해|개막|대회|콘서트|박람회|한마당|\s')
JUNK = re.compile(r'^(?:에|을|를|이|가|은|는|와|과|도|의|로|으로)\s|사진|데이트|현장|찾아서|다녀|후기|소식|정보|안내|모집|일정|나온다|함께하실|만나는|부터|까지|끝난|규탄|집회|감사 ?행사|가전|세일|할인|이벤트|쿠폰|웨딩|분양|채용|학술|설명회|정시|입시|골프')


STOPWORD = re.compile(r'(?:은|는|인|한|된|던|을|를|에|에서|의|와|과|로|까지|부터|고|며|면|요|다|던|할|갈|볼|걷는|밝히는|휩싸인|이라면)$')


def tidy_name(n):
    """'광화문까지 걷는 서울빛초롱축제' → '서울빛초롱축제': 뒤에서부터 수식어(…는/…까지 등)가 나오기 전까지만 이름으로 본다."""
    words = n.split()
    keep = []
    for w in reversed(words):
        if keep and (STOPWORD.search(w) or JUNK.search(w) or len(keep) >= 4): break
        keep.insert(0, w)
    while len(keep) > 1 and (len(keep[0]) == 1 or re.fullmatch(r'[\d.·]+|끝|및|등|\d+월|\d+일', keep[0])): keep.pop(0)  # '끝 12월 11일 서울빛초롱축제'
    while len(keep) > 1 and (re.fullmatch(r'\d{1,2}월|\d{1,2}일|\d+선|심신|아쉬운', keep[0]) or ROUNDUP.search(keep[0])): keep.pop(0)
    return ' '.join(keep)


REGION_WORDS = re.compile('|'.join(sorted(set(list(ALIAS) + SIDO + ['경상도', '전라도', '충청도', '충청', '경상', '전라', '수도권', '영남', '호남']), key=len, reverse=True)))
MORE_GENERIC = re.compile(r'문화|다음|이번|첫째|둘째|셋째|넷째|주|들|해|끝|할로윈|핼러윈|새해|해맞이|야외|문화행사|나들이')


def good_name(n):
    """'서울빛초롱축제'처럼 고유한 이름만. '서울 겨울축제', '다음 주 축제', '에 체험' 같은 막연한 말은 버린다."""
    if JUNK.search(n) or ABROAD.search(n) or len(n.split()) > 4: return False
    core = MORE_GENERIC.sub('', REGION_WORDS.sub('', GENERIC.sub('', n)))
    return len(core) >= 2


def extract(doc):
    """doc: {'title','text','date'} → 행사 dict 또는 None (ai_extract.to_row 와 같은 형식의 입력)"""
    title, text = doc['title'], doc['text']
    if ROUNDUP.search(title) or ABROAD.search(title + ' ' + text[:80]): return None  # 여러 행사를 모은 글·해외 행사는 날짜가 섞여서 제외
    name = find_name(title)
    name = tidy_name(name) if name else None
    if not name or not good_name(name): return None
    s, e = find_dates(title + ' ' + text, doc.get('date'))
    if not s or e < today() or s > today(300): return None
    sido, sgg = find_region(title + ' ' + text)
    if not sido: return None
    show = re.search(r'공연|콘서트|전시|체험', name) and not re.search(r'축제|페스티벌|마켓', name)
    return {'name': name, 'start': s, 'end': e, 'place': '', 'address': '', 'sido': sido, 'sigungu': sgg,
            'type': 'show' if show else 'fest', 'kids': bool(KID.search(title + text)), 'summary': text[:200], 'fee': ''}


def clean_old(rows):
    """예전 규칙으로 저장된 결과도 지금 규칙으로 다시 거른다(이름 다듬기, 막연한 이름·해외 제외)."""
    out = []
    for e in rows:
        n = tidy_name(e.get('n', ''))
        if good_name(n) and not ABROAD.search(e.get('n', '') + ' ' + e.get('c', '')[:80]):
            out.append(dict(e, n=n))
    return out
