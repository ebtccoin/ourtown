"""여러 출처에서 행사를 모아 중복을 합쳐 events.json 을 만든다.

출처마다 scripts/src_*.py 하나. 키(GitHub Secrets)가 없거나 실패하면 그 출처는 지난번 결과(data/src_*.json)를 그대로 쓴다.
  python3 scripts/fetch_events.py events.json            # 전부
  python3 scripts/fetch_events.py events.json kopis tour  # 일부만 새로 받고 나머지는 저장된 것 사용
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import save, load, today
import src_standard, src_kopis, src_tour, src_culture, src_learning, src_instagram, src_naver, src_kakao

# 앞에 있을수록 정보가 정확하다고 보고, 중복을 합칠 때 그 값을 먼저 쓴다.
SOURCES = {'tour': src_tour, 'standard': src_standard, 'kopis': src_kopis, 'culture': src_culture, 'learning': src_learning, 'instagram': src_instagram, 'naver': src_naver, 'kakao': src_kakao}
LABEL = {'tour': '관광공사', 'standard': '공공데이터', 'kopis': 'KOPIS', 'culture': '문화포털', 'learning': '평생학습강좌', 'instagram': '인스타그램', 'naver': '네이버 검색', 'kakao': '다음 검색'}


def run_sources(only):
    report = {}
    for key, mod in SOURCES.items():
        cache = f'src_{key}.json'
        missing = [k for k in mod.NEEDS if not os.environ.get(k)]
        if only and key not in only:
            report[key] = '건너뜀(저장된 것 사용)'
        elif missing:
            report[key] = '키 없음: ' + ', '.join(missing)
        else:
            print(f'▶ {mod.NAME}')
            t = time.time()
            try:
                rows = mod.fetch()
                for r in rows: r['sr'] = key
                save(cache, rows)
                report[key] = f'{len(rows)}건 ({time.time() - t:.0f}초)'
            except Exception as e:
                report[key] = f'실패 → 지난 결과 사용: {str(e)[:160]}'
        print(f'  {LABEL[key]}: {report[key]}')
    return report


STRIP = re.compile(r'20\d\d년?|제\s*\d+\s*회|\d+(st|nd|rd|th)|[^0-9a-z가-힣]')
nkey = lambda n: STRIP.sub('', (n or '').lower())


def close(a, b):
    """두 행사의 기간이 겹치거나 3일 안쪽으로 붙어 있으면 같은 행사로 본다."""
    a1, a2, b1, b2 = a['s'], a['e'] or a['s'], b['s'], b['e'] or b['s']
    if not (a1 and b1): return True
    return a1 <= _plus(b2, 3) and b1 <= _plus(a2, 3)


def _plus(d, n):
    try: return time.strftime('%Y-%m-%d', time.localtime(time.mktime(time.strptime(d, '%Y-%m-%d')) + n * 86400))
    except ValueError: return d


def same(g, r):
    if not close(g, r): return False
    if r['sr'] in g['src'] and r['sr'] not in ('naver', 'kakao', 'instagram'):  # 같은 출처 안에서는(AI 제보 출처 제외) 장소까지 같아야 중복 (예: '토요 문화공연'이 도서관마다 따로 있음)
        return nkey(g.get('p')) == nkey(r.get('p'))
    if g.get('sg') and r.get('sg') and g['sg'] != r['sg']: return False
    return True


def merge(rows):
    groups = {}
    for r in rows:
        k = (r.get('sd'), nkey(r.get('n')))
        if not k[1]: continue
        for g in groups.setdefault(k, []):
            if same(g, r):
                for f, v in r.items():  # 비어 있는 칸만 다른 출처 값으로 채운다
                    if v not in ('', None, 0) and g.get(f) in ('', None, 0, 'etc'): g[f] = v
                if r['sr'] not in g['src']: g['src'].append(r['sr'])
                g['k'] = g['k'] or r.get('k', 0)
                break
        else:
            g = dict(r); g['src'] = [r['sr']]
            groups[k].append(g)
    out = []
    for gs in groups.values():
        for g in gs:
            g['sr'] = ','.join(g.pop('src'))
            g.pop('id', None)
            out.append({k: v for k, v in g.items() if v not in ('', None)})
    return out


def main(out_path, only):
    report = run_sources(only)
    rows = []
    for key in SOURCES:  # 우선순위 순서
        rows += [dict(r, sr=key) for r in load(f'src_{key}.json')]
    n_raw = len(rows)
    rows = [r for r in rows if r.get('s') and r.get('sd')]
    out = merge(rows)
    out.sort(key=lambda o: (o['s'], o['n']))
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('[\n' + ',\n'.join(json.dumps(o, ensure_ascii=False) for o in out) + '\n]\n')
    upcoming = sum(1 for o in out if (o.get('e') or o['s']) >= today())
    print(f'합치기 전 {n_raw}건 → 중복 정리 후 {len(out)}건 (진행 중·예정 {upcoming}건)')
    with open(os.path.join(os.path.dirname(out_path) or '.', 'sources.json'), 'w', encoding='utf-8') as f:
        json.dump({'updated': time.strftime('%Y-%m-%d %H:%M'), 'total': len(out), 'upcoming': upcoming, 'sources': report},
                  f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'events.json', set(sys.argv[2:]))
