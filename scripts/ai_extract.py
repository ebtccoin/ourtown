"""짧은 글(블로그·뉴스 검색 결과 등) 여러 개를 한 번에 Claude에 보내 행사 정보를 뽑는다."""
import json, os
from common import region, norm, clean_sgg, theme, s, KID, ymd, today

MODEL = os.environ.get('CLAUDE_MODEL') or 'claude-haiku-5-5'  # 가장 저렴한 모델(입력 100만 토큰 $0.10)
# Haiku는 서버 쪽 거절 대체(fallback)를 지원하지 않아서 Opus·Sonnet 계열일 때만 켠다
FALLBACK = {'betas': ['server-side-fallback-2026-07-01'], 'fallbacks': 'default'} if ('opus' in MODEL or 'sonnet' in MODEL or 'fable' in MODEL) else {}

SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['events'],
    'properties': {'events': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False,
        'required': ['doc', 'name', 'start', 'end', 'place', 'address', 'sido', 'sigungu', 'type', 'kids', 'summary', 'fee'],
        'properties': {
            'doc': {'type': 'integer', 'description': '행사가 나온 글 번호'},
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

SYSTEM = ('너는 한국 행사 정보를 정리하는 데이터 추출기다. 번호가 붙은 글 여러 개(블로그·뉴스 검색 결과 요약)를 읽고, '
          '한국에서 일반인이 직접 가 볼 수 있는 구체적인 행사(축제, 공연, 전시, 체험, 마켓, 대학 축제 등)를 알리는 글에서만 행사를 뽑는다. '
          '행사 이름, 날짜, 장소(최소 시도)가 글에서 확인될 때만 넣고, 추측해서 만들지 않는다. '
          '이미 끝난 행사 후기, 광고성 상품 판매, 일상 글, 해외 행사는 제외한다. 연도가 없으면 글 작성일 기준으로 가장 가까운 미래 날짜로 본다. '
          'doc에는 행사가 나온 글 번호를 넣는다. 같은 행사가 여러 글에 나오면 한 번만 넣는다. 없으면 events를 빈 배열로 둔다.')


def extract_batch(client, docs):
    """docs: [{'date': 'YYYY-MM-DD', 'title': str, 'text': str}] → [(doc_index, event dict)]"""
    body = '\n\n'.join(f"[{i}] 작성일 {d['date']}\n제목: {d['title']}\n내용: {d['text']}" for i, d in enumerate(docs))
    try:
        r = client.beta.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM, **FALLBACK,
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            messages=[{'role': 'user', 'content': body}])
    except Exception as e:
        print('  AI 추출 실패:', str(e)[:150]); return []
    if r.stop_reason == 'refusal': return []
    txt = next((b.text for b in r.content if b.type == 'text'), '')
    try: evs = json.loads(txt).get('events', [])
    except ValueError: return []
    return [(e.get('doc'), e) for e in evs if isinstance(e.get('doc'), int) and 0 <= e['doc'] < len(docs)]


def to_row(ev, url, origin, ref_date, eid):
    """AI가 뽑은 행사 하나를 사이트 형식으로. 쓸 수 없으면 None."""
    st, en = ymd(ev.get('start')), ymd(ev.get('end')) or ymd(ev.get('start'))
    sido = norm(ev.get('sido')) or region(None, ev.get('address') or ev.get('sido'))[0]
    if not (st and sido and s(ev.get('name'))) or en < today() or st > today(400): return None
    nm, summ = s(ev['name'])[:80], s(ev.get('summary'))[:300]
    return {'n': nm, 's': st, 'e': en, 'p': s(ev.get('place'))[:80], 'c': summ, 'a': s(ev.get('address'))[:120], 't': '',
            'u': url, 'o': origin, 'sd': sido, 'sg': clean_sgg(sido, ev.get('sigungu')) or region(None, ev.get('address'))[1],
            'k': 1 if (ev.get('kids') or KID.search(nm + summ)) else 0, 'th': theme(nm, summ),
            'ty': ev.get('type') if ev.get('type') in ('fest', 'show') else 'fest', 'fe': s(ev.get('fee'))[:60],
            'r': ref_date, 'id': eid}
