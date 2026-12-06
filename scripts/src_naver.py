"""네이버 검색 API(블로그·뉴스)로 축제·행사 글을 찾아 Claude로 날짜·장소를 뽑는다.

공식 API라 약관 문제 없음. 하루 25,000회 무료.
- 2026-07-31부터 신규 키는 NAVER API HUB(네이버 클라우드, 카드 등록 필요)에서만 발급. API HUB 키와 예전 개발자센터 키 모두 동작.
- GitHub Secrets: NAVER_CLIENT_ID, NAVER_CLIENT_SECRET, ANTHROPIC_API_KEY
- 검색어는 scripts/naver_queries.txt. 결과는 data/src_naver.json 에 쌓이고(지난 행사는 정리), 읽은 글은 data/naver_seen.json 에 남긴다."""
import html, os, re, time
from common import load, save, today, ymd, ROOT
from ai_extract import extract_batch, to_row
import rule_extract
import json, urllib.parse, urllib.request

NAME = '네이버 블로그·뉴스 검색(AI 추출)'
NEEDS = ['NAVER_CLIENT_ID', 'NAVER_CLIENT_SECRET']  # ANTHROPIC_API_KEY 가 있으면 AI, 없으면 무료 규칙 추출
MAX_DOCS = int(os.environ.get('NAVER_MAX_DOCS') or 1500)  # 한 번에 AI로 읽을 최대 글 수(비용 상한)
BATCH = 25
REGIONS = ['서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종', '경기', '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주']
EVENTISH = re.compile(r'축제|행사|공연|전시|체험|박람회|페스티벌|마켓|장터|콘서트|라인업|개장|개최|열린다|열려')
TAG = re.compile(r'<[^>]+>')
clean = lambda t: html.unescape(TAG.sub('', t or '')).strip()


def queries():
    with open(os.path.join(ROOT, 'scripts', 'naver_queries.txt'), encoding='utf-8') as f:
        lines = [l.strip() for l in f if l.strip() and not l.startswith('#')]
    out = []
    for l in lines:
        out += [l.replace('{지역}', r) for r in REGIONS] if '{지역}' in l else [l]
    return out


HUB = 'https://naverapihub.apigw.ntruss.com/search/v1/{kind}'   # NAVER API HUB (2026-07-31 이후 새 키)
OLD = 'https://openapi.naver.com/v1/search/{kind}.json'           # 예전 개발자센터 키 (2027-06-30까지)
_mode = []  # 처음 성공한 방식을 기억한다
# 무료 범위를 절대 넘지 않도록 호출 수 상한(블로그 무료 제공량: 하루 25,000 / 월 775,000). 우리는 그 4% 이하만 쓴다.
MAX_DAY = int(os.environ.get('NAVER_MAX_CALLS_DAY') or 1000)
MAX_MONTH = int(os.environ.get('NAVER_MAX_CALLS_MONTH') or 30000)
_usage = {}


def _budget_ok():
    if not _usage:
        u = load('naver_usage.json', {})
        if u.get('month') != today()[:7]: u = {'month': today()[:7], 'calls': 0}
        if u.get('day') != today(): u.update(day=today(), day_calls=0)
        _usage.update(u)
    return _usage['day_calls'] < MAX_DAY and _usage['calls'] < MAX_MONTH


def _count():
    _usage['day_calls'] += 1; _usage['calls'] += 1


def _get(mode, kind, q):
    cid, sec = os.environ['NAVER_CLIENT_ID'], os.environ['NAVER_CLIENT_SECRET']
    p = {'query': q, 'display': 100, 'sort': 'date'}
    if mode == 'hub':
        url, h = HUB.format(kind=kind) + '?' + urllib.parse.urlencode(dict(p, format='json')), {'X-NCP-APIGW-API-KEY-ID': cid, 'X-NCP-APIGW-API-KEY': sec}
    else:
        url, h = OLD.format(kind=kind) + '?' + urllib.parse.urlencode(p), {'X-Naver-Client-Id': cid, 'X-Naver-Client-Secret': sec}
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30)).get('items', [])


def search(kind, q):
    if not _budget_ok():
        return []  # 오늘(또는 이번 달) 무료 상한까지 썼으면 더 부르지 않는다
    for i in range(3):
        for mode in (_mode or ['hub', 'old']):
            try:
                _count()  # 실패한 호출도 센다(보수적으로)
                items = _get(mode, kind, q)
                if not _mode: _mode.append(mode); print('  네이버 연결 방식:', 'API HUB' if mode == 'hub' else '개발자센터')
                return items
            except Exception as e:
                err = e
        print(f'  검색 실패({q}):', str(err)[:100]); time.sleep(2 + i * 3)
    return []


def docs():
    since = today(-21)
    for q in queries():
        for kind in ('blog', 'news', 'cafearticle'):
            for it in search(kind, q):
                if kind == 'blog': date = ymd(it.get('postdate'))
                elif kind == 'news' and it.get('pubDate'): date = time.strftime('%Y-%m-%d', time.strptime(it['pubDate'][5:16], '%d %b %Y'))
                else: date = ''  # 카페 검색 결과에는 작성일이 없다(최신순으로만 받음)
                if date and date < since: continue
                title, text = clean(it.get('title')), clean(it.get('description'))
                if not EVENTISH.search(title + text): continue
                yield {'id': it.get('link'), 'url': it.get('originallink') or it.get('link'), 'date': date or today(),
                       'title': title, 'text': text, 'kind': {'news': '뉴스', 'cafearticle': '카페'}.get(kind, '블로그')}
            time.sleep(0.1)


def fetch():
    client = None
    if os.environ.get('ANTHROPIC_API_KEY'):
        import anthropic
        client = anthropic.Anthropic()
    seen = set(load('naver_seen.json'))
    cut = today(-30)
    out = [e for e in load('src_naver.json') if (e.get('e') or e.get('s') or '') >= cut]
    if not client: out = rule_extract.clean_old(out)
    todo, ids = [], set()
    for d in docs():
        if d['id'] in seen or d['id'] in ids: continue
        ids.add(d['id']); todo.append(d)
        if client and len(todo) >= MAX_DOCS: break  # AI는 비용 상한, 규칙 추출은 무료라 제한 없음
    print(f"  새 글 {len(todo)}개를 {'AI' if client else '규칙(무료)'}로 읽는 중")
    added = 0
    for i in range(0, len(todo), BATCH):
        part = todo[i:i + BATCH]
        found = extract_batch(client, part) if client else [(j, ev) for j, d in enumerate(part) if (ev := rule_extract.extract(d))]
        for di, ev in found:
            d = part[di]
            row = to_row(ev, d['url'], f"네이버 {d['kind']}", d['date'], f"naver:{d['id']}:{ev.get('name', '')[:20]}")
            if row: out.append(row); added += 1
        seen.update(x['id'] for x in part)
    save('naver_seen.json', sorted(seen)[-80000:])
    import json as _j, os as _o
    from common import DATA
    with open(_o.path.join(DATA, 'naver_usage.json'), 'w') as f: _j.dump(_usage, f)
    print(f"  네이버 호출: 오늘 {_usage.get('day_calls', 0)}회 / 이번 달 {_usage.get('calls', 0)}회 (상한 하루 {MAX_DAY}, 월 {MAX_MONTH})")
    print(f'  행사 {added}개 추가')
    return out
