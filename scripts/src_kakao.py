"""카카오(다음) 검색 API(블로그·카페·웹문서)로 축제·행사 글을 찾아 Claude로 날짜·장소를 뽑는다.

공식 API, 카드 등록 없이 API마다 하루 30,000회 무료.
- developers.kakao.com → 내 애플리케이션 → 애플리케이션 추가 → 앱 키의 'REST API 키'
- GitHub Secrets: KAKAO_REST_KEY, ANTHROPIC_API_KEY
- 검색어는 네이버와 같은 scripts/naver_queries.txt 를 쓴다."""
import json, os, time, urllib.parse, urllib.request
from common import load, save, today, ymd
from ai_extract import extract_batch, to_row
import rule_extract
from src_naver import queries, clean, EVENTISH, BATCH

NAME = '카카오(다음) 블로그·카페·웹 검색(AI 추출)'
NEEDS = ['KAKAO_REST_KEY']  # ANTHROPIC_API_KEY 가 있으면 AI, 없으면 무료 규칙 추출
MAX_DOCS = int(os.environ.get('KAKAO_MAX_DOCS') or 1500)  # 한 번에 AI로 읽을 최대 글 수(비용 상한)
KINDS = {'blog': '블로그', 'cafe': '카페', 'web': '웹문서'}


def search(kind, q):
    url = f'https://dapi.kakao.com/v2/search/{kind}?' + urllib.parse.urlencode({'query': q, 'sort': 'recency', 'size': 50})
    req = urllib.request.Request(url, headers={'Authorization': 'KakaoAK ' + os.environ['KAKAO_REST_KEY']})
    for i in range(3):
        try: return json.load(urllib.request.urlopen(req, timeout=30)).get('documents', [])
        except Exception as e:
            print(f'  검색 실패({kind} {q}):', str(e)[:100]); time.sleep(2 + i * 3)
    return []


def docs():
    since = today(-21)
    for q in queries():
        for kind, label in KINDS.items():
            for it in search(kind, q):
                date = ymd(it.get('datetime'))
                if date and date < since: continue
                title, text = clean(it.get('title')), clean(it.get('contents'))
                if not EVENTISH.search(title + text): continue
                yield {'id': it.get('url'), 'url': it.get('url'), 'date': date or today(), 'title': title, 'text': text, 'kind': label,
                       'img': (it.get('thumbnail') or '').replace('http://', 'https://')}
            time.sleep(0.05)


def fetch():
    client = None
    if os.environ.get('ANTHROPIC_API_KEY'):
        import anthropic
        client = anthropic.Anthropic()
    seen = set(load('kakao_seen.json'))
    cut = today(-30)
    out = [e for e in load('src_kakao.json') if (e.get('e') or e.get('s') or '') >= cut]
    if not client: out = rule_extract.clean_old(out)
    todo, ids = [], set()
    for d in docs():
        if not d['id'] or d['id'] in seen or d['id'] in ids: continue
        ids.add(d['id']); todo.append(d)
        if client and len(todo) >= MAX_DOCS: break  # AI는 비용 상한, 규칙 추출은 무료라 제한 없음
    print(f"  새 글 {len(todo)}개를 {'AI' if client else '규칙(무료)'}로 읽는 중")
    added = 0
    for i in range(0, len(todo), BATCH):
        part = todo[i:i + BATCH]
        found = extract_batch(client, part) if client else [(j, ev) for j, d in enumerate(part) if (ev := rule_extract.extract(d))]
        for di, ev in found:
            d = part[di]
            row = to_row(ev, d['url'], f"다음 {d['kind']}", d['date'], f"kakao:{d['id']}:{ev.get('name', '')[:20]}")
            if row:
                if d.get('img'): row['im'] = d['img']  # 블로그·카페 글의 대표 사진(검색 결과 썸네일)
                out.append(row); added += 1
        seen.update(x['id'] for x in part)
    save('kakao_seen.json', sorted(seen)[-80000:])
    print(f'  행사 {added}개 추가')
    return out
