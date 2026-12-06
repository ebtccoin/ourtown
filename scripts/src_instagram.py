"""인스타그램 공식 Graph API 해시태그 검색 + Claude로 행사 정보 추출.

인스타 약관을 지키기 위해 크롤링은 하지 않고 공식 API만 쓴다.
- 필요: 인스타 비즈니스(또는 크리에이터) 계정을 페이스북 페이지에 연결 + Meta 개발자 앱(Instagram Public Content Access)
- GitHub Secrets: IG_USER_ID(인스타 비즈니스 계정 ID), IG_ACCESS_TOKEN(장기 토큰), ANTHROPIC_API_KEY
- 한도: 7일 동안 서로 다른 해시태그 30개, recent_media 는 최근 24시간 게시물만 → 매일 돌려서 쌓는다.
- 결과는 data/src_instagram.json 에 누적(지난 행사는 정리)하고, 처리한 게시물 ID는 data/ig_seen.json 에 남긴다.
- 사진 자체는 저장하지 않고 원문 게시물 링크만 보여 준다(저작권)."""
import json, os, re, time
from common import http, load, region, norm, clean_sgg, theme, s, KID, ymd, today, ROOT

NAME = '인스타그램 해시태그(AI 추출)'
NEEDS = ['IG_USER_ID', 'IG_ACCESS_TOKEN', 'ANTHROPIC_API_KEY']
CACHE = 'src_instagram.json'  # 누적형 소스: 실행할 때마다 이전 결과에 더한다
GRAPH = 'https://graph.facebook.com/' + (os.environ.get('IG_GRAPH_VERSION') or 'v23.0')
MODEL = os.environ.get('CLAUDE_MODEL') or 'claude-haiku-5-5'  # 가장 저렴한 모델(입력 100만 토큰 $0.10)
# Haiku는 서버 쪽 거절 대체(fallback)를 지원하지 않아서 Opus·Sonnet 계열일 때만 켠다
FALLBACK = {'betas': ['server-side-fallback-2026-07-01'], 'fallbacks': 'default'} if ('opus' in MODEL or 'sonnet' in MODEL or 'fable' in MODEL) else {}
MAX_POSTS = int(os.environ.get('IG_MAX_POSTS') or 300)  # 하루에 AI로 읽을 최대 게시물 수(비용 상한)
EVENTISH = re.compile(r'축제|행사|공연|전시|체험|박람회|페스티벌|마켓|장터|콘서트|라인업|일시|기간|장소|\d{1,2}\s*[./월]\s*\d{1,2}')

SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['events'],
    'properties': {'events': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False,
        'required': ['name', 'start', 'end', 'place', 'address', 'sido', 'sigungu', 'type', 'kids', 'summary', 'fee'],
        'properties': {
            'name': {'type': 'string', 'description': '행사 공식 이름'},
            'start': {'type': 'string', 'description': '시작일 YYYY-MM-DD'},
            'end': {'type': 'string', 'description': '종료일 YYYY-MM-DD (하루 행사면 시작일과 같게)'},
            'place': {'type': 'string', 'description': '장소 이름'},
            'address': {'type': 'string', 'description': '주소(모르면 빈 문자열)'},
            'sido': {'type': 'string', 'description': '시도 (예: 서울특별시, 경기도)'},
            'sigungu': {'type': 'string', 'description': '시군구 (예: 수원시, 강남구, 모르면 빈 문자열)'},
            'type': {'type': 'string', 'enum': ['fest', 'show'], 'description': 'fest=축제·행사·마켓, show=공연·전시·체험'},
            'kids': {'type': 'boolean', 'description': '아이·가족이 즐기기 좋은 행사인지'},
            'summary': {'type': 'string', 'description': '한두 문장 요약'},
            'fee': {'type': 'string', 'description': '요금(무료/금액, 모르면 빈 문자열)'},
        }}}}}

SYSTEM = ('너는 한국 행사 정보를 정리하는 데이터 추출기다. 인스타그램 게시물(글과 포스터 이미지)을 읽고, '
          '한국에서 일반인이 직접 가 볼 수 있는 구체적인 행사(축제, 공연, 전시, 체험, 마켓, 대학 축제 등)를 알리는 경우에만 events에 넣는다. '
          '날짜와 장소(최소 시도)가 게시물에서 확인되지 않으면 넣지 말고, 추측해서 만들지 않는다. '
          '광고성 상품 판매, 개인 일상, 지난 행사 후기, 해외 행사는 제외한다. 연도가 없으면 게시일 기준으로 가장 가까운 미래 날짜로 본다. '
          '해당하는 행사가 없으면 events를 빈 배열로 둔다.')


def graph(path, **params):
    params['access_token'] = os.environ['IG_ACCESS_TOKEN']
    return http(f'{GRAPH}/{path}', params, tries=3, timeout=60)


def tags():
    with open(os.path.join(ROOT, 'scripts', 'hashtags.txt'), encoding='utf-8') as f:
        t = [l.strip().lstrip('#') for l in f if l.strip() and not l.startswith('#')]
    return t[:30]


def posts():
    uid = os.environ['IG_USER_ID']
    fields = 'id,caption,media_type,media_url,permalink,timestamp,children{media_type,media_url}'
    for tag in tags():
        try:
            hid = graph('ig_hashtag_search', user_id=uid, q=tag)['data'][0]['id']
        except Exception as e:
            print(f'  #{tag} 검색 실패:', e); continue
        for edge, max_pages in (('recent_media', 4), ('top_media', 1)):
            j = {'paging': {}}; after = None
            for _ in range(max_pages):
                p = {'user_id': uid, 'fields': fields, 'limit': 50}
                if after: p['after'] = after
                try: j = graph(f'{hid}/{edge}', **p)
                except Exception as e: print(f'  #{tag} {edge} 실패:', e); break
                for m in j.get('data', []): yield tag, m
                after = j.get('paging', {}).get('cursors', {}).get('after')
                if not after or not j.get('paging', {}).get('next'): break


def image_url(m):
    if m.get('media_type') == 'IMAGE': return m.get('media_url')
    for c in (m.get('children') or {}).get('data', []):
        if c.get('media_type') == 'IMAGE' and c.get('media_url'): return c['media_url']
    return None


def extract(client, m):
    text = f"게시일: {m.get('timestamp', '')[:10]}\n게시물 글:\n{(m.get('caption') or '')[:3000]}"
    img = image_url(m)
    for with_img in ([True, False] if img else [False]):
        content = ([{'type': 'image', 'source': {'type': 'url', 'url': img}}] if with_img else []) + [{'type': 'text', 'text': text}]
        try:
            r = client.beta.messages.create(
                model=MODEL, max_tokens=4000, system=SYSTEM, **FALLBACK,
                output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
                messages=[{'role': 'user', 'content': content}])
        except Exception as e:  # 인스타 이미지 주소를 못 읽으면 글만으로 다시 시도
            if with_img: continue
            print('  AI 추출 실패:', str(e)[:150]); return []
        if r.stop_reason == 'refusal': return []
        txt = next((b.text for b in r.content if b.type == 'text'), '')
        try: return json.loads(txt).get('events', [])
        except ValueError: return []
    return []


def fetch():
    import anthropic
    client = anthropic.Anthropic()
    seen = set(load('ig_seen.json'))
    prev = load(CACHE)
    cut = today(-30)
    out = [e for e in prev if (e.get('e') or e.get('s') or '') >= cut]
    have = {e.get('id') for e in out}
    n_new = n_read = 0
    for tag, m in posts():
        if m['id'] in seen: continue
        if not EVENTISH.search(m.get('caption') or ''):
            seen.add(m['id']); continue
        if n_read >= MAX_POSTS: continue  # 한도 초과분은 다음 실행 때 읽도록 남겨 둔다
        seen.add(m['id']); n_read += 1
        for i, ev in enumerate(extract(client, m)):
            st, en = ymd(ev.get('start')), ymd(ev.get('end')) or ymd(ev.get('start'))
            sido = norm(ev.get('sido')) or region(None, ev.get('address') or ev.get('sido'))[0]
            if not (st and sido and s(ev.get('name'))) or en < today(): continue
            eid = f"insta:{m['id']}:{i}"
            if eid in have: continue
            nm, summ = s(ev['name'])[:80], s(ev.get('summary'))[:300]
            th = theme(nm, summ)
            out.append({'n': nm, 's': st, 'e': en, 'p': s(ev.get('place'))[:80], 'c': summ, 'a': s(ev.get('address'))[:120], 't': '',
                        'u': m.get('permalink', ''), 'o': f'인스타그램 #{tag}', 'sd': sido,
                        'sg': clean_sgg(sido, ev.get('sigungu')) or region(None, ev.get('address'))[1],
                        'k': 1 if (ev.get('kids') or KID.search(nm + summ)) else 0, 'th': th,
                        'ty': ev.get('type') if ev.get('type') in ('fest', 'show') else 'fest', 'fe': s(ev.get('fee'))[:60],
                        'r': m.get('timestamp', '')[:10], 'id': eid})
            n_new += 1
    from common import save
    save('ig_seen.json', sorted(seen)[-50000:])
    print(f'  게시물 {n_read}개를 AI로 읽어 행사 {n_new}개 추가')
    return out
