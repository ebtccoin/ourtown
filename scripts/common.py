"""수집기들이 같이 쓰는 도구: HTTP 재시도, 지역(시도/시군구) 판별, 아이·가족 판별, 저장."""
import json, os, re, time, urllib.parse, urllib.request
from theme import theme  # noqa: F401  (수집기에서 재사용)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
UA = {'User-Agent': 'Mozilla/5.0 (ourtown events bot)'}


def http(url, params=None, tries=6, timeout=120, raw=False):
    if params:
        url += ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
    last = None
    for i in range(tries):
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
            return body if raw else json.loads(body)
        except Exception as e:  # 공공 API는 연결이 자주 끊겨서 재시도
            last = e
            print('  retry', i, str(e)[:120])
            time.sleep(3 + i * 3)
    raise RuntimeError(f'요청 실패: {url.split("?")[0]} ({last})')


SIDO = ['서울특별시', '부산광역시', '대구광역시', '인천광역시', '광주광역시', '대전광역시', '울산광역시', '세종특별자치시', '경기도',
        '강원특별자치도', '충청북도', '충청남도', '전북특별자치도', '전라남도', '전남광주통합특별시', '경상북도', '경상남도', '제주특별자치도']
ALIAS = {'서울': '서울특별시', '서울시': '서울특별시', '부산': '부산광역시', '부산시': '부산광역시', '대구': '대구광역시', '대구시': '대구광역시',
         '인천': '인천광역시', '인천시': '인천광역시', '광주': '광주광역시', '광주시': '광주광역시', '대전': '대전광역시', '대전시': '대전광역시',
         '울산': '울산광역시', '울산시': '울산광역시', '세종': '세종특별자치시', '세종시': '세종특별자치시', '경기': '경기도',
         '강원': '강원특별자치도', '강원도': '강원특별자치도', '충북': '충청북도', '충남': '충청남도', '전북': '전북특별자치도',
         '전라북도': '전북특별자치도', '전남': '전라남도', '경북': '경상북도', '경남': '경상남도', '제주': '제주특별자치도',
         '제주도': '제주특별자치도'}
SGG = re.compile('(시|군|구)$')


def norm(t):
    t = (t or '').strip()
    return t if t in SIDO else ALIAS.get(t)


def region(inst_nm, addr_str):
    """기관명/주소 문자열에서 (시도 정식명, 시군구)를 뽑는다."""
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
                sido = norm(t); sgg = inst[i + 1] if len(inst) > i + 1 and SGG.search(inst[i + 1]) else None; break
    if sido == '세종특별자치시': sgg = None
    return sido, sgg or ''


def clean_sgg(sido, sgg):
    """'수원시 장안구'처럼 붙은 구는 떼고 시 단위로 맞춘다(지역 선택 UI가 시군구 1단계라서)."""
    sgg = (sgg or '').strip()
    if sido == '세종특별자치시': return ''
    parts = sgg.split()
    if not parts: return ''
    return parts[0] if SGG.search(parts[0]) else ''


KID = re.compile('어린이|아이|키즈|가족|유아|아동|동화|인형극|그림책|자녀|육아|패밀리|키드|산타|놀이|아기|베이비|방학|썰매')
KID_AGE = re.compile('개월|유아|미취학|전체 ?관람|[3-7]세|36|48')
s = lambda v: (v if isinstance(v, str) else '' if v is None else str(v)).strip()


def ymd(v):
    """'20261206', '2026.12.06', '2026-12-6' → '2026-12-06'."""
    m = re.match(r'(\d{4})\D?(\d{1,2})\D?(\d{1,2})', s(v))
    return f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}' if m else ''


def today(offset_days=0):
    return time.strftime('%Y-%m-%d', time.localtime(time.time() + offset_days * 86400))


def save(name, rows):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), 'w', encoding='utf-8') as f:
        f.write('[\n' + ',\n'.join(json.dumps(o, ensure_ascii=False) for o in rows) + '\n]\n')


def load(name, default=None):
    p = os.path.join(DATA, name)
    if not os.path.exists(p): return [] if default is None else default
    with open(p, encoding='utf-8') as f: return json.load(f)
