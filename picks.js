/* 이번 주말 아이랑 갈 곳 추천.
   고정 명소가 아니라 "이번 주말에 열리는" 행사 중에서 아이랑 가기 좋은 것을 점수로 골라 종류를 섞어 보여준다.
   점수: 아이 대상(+) · 이번 주말에만/새로 시작(+) · 블로그에서 많이 소개(+) · 무료(+) · 몇 달째 계속하는 전시(-) · 출처 불확실(-)
   브라우저에서는 window.pickWeekend, node 테스트에서는 module.exports 로 쓴다. */
(function (root) {
  const KIDS = /어린이|아이랑|아이와|아이들|키즈|가족|유아|아동|동화|인형극|그림책|자녀|패밀리|산타|놀이|아기|베이비|방학|썰매|눈썰매|크리스마스 ?마켓|체험|만들기|과학|공룡|동물|뮤지컬/;
  const KID_PLACE = /어린이|과학관|박물관|도서관|놀이|체험관|키즈|생태|수목원|동물원|천문|아쿠아/;
  const ADULT = /19세|성인|어른|청소년 ?이상|1[3-9]세 ?이상|만 ?1[2-9]세|중학생 ?이상|고등학생|60세|어르신|시니어|노인/;
  const KID_AGE = /전체|전연령|모든 ?연령|제한 ?없|누구나|개월|유아|미취학|[3-8]세|초등/;
  const NOISE = /할인|세일|특가|후기|리뷰|학술|대학교|하나로마트|마트점|폰|휴대폰|코스트코|분양|채용|모집 ?공고|설명회|세미나|포럼|총회|워크숍|째 ?주|가볼만한|모음|총정리|추천|일정 ?정리|^\d|\d{2} \d{2}|부동산|입시|학원|오픈 ?이벤트|사은품|경품|무료 ?(전시|체험|행사|공연)$|가볼 ?만한|가볼 ?곳|갈 ?곳|놀거리|데이트/;
  const GENERIC = /^(20\d\d\s*년?\s*)?(연말|겨울|여름|봄|가을|크리스마스|성탄|어린이날|주말)?\s*(감성 ?가득한\s*)?(실내|야외|어린이|아이|가족|키즈)?\s*(행사|축제|체험|빛축제|마켓|공연|전시|놀이)$/;
  const DAY = 86400000;

  const d = (s) => { const [y, m, dd] = String(s || '').split('-').map(Number); return y ? new Date(y, (m || 1) - 1, dd || 1) : null; };
  const firstSrc = (ev) => String(ev.sr || '').split(',')[0];
  const blogOnly = (ev) => /^(naver|kakao|instagram)$/.test(String(ev.sr || '')) || /^(naver|kakao|instagram)(,(naver|kakao|instagram))*$/.test(String(ev.sr || ''));

  function weekendOf(today) {
    const t = new Date(today); t.setHours(0, 0, 0, 0);
    const dow = (t.getDay() + 6) % 7; // 월=0
    const sat = new Date(t); sat.setDate(t.getDate() - dow + 5);
    const sun = new Date(sat); sun.setDate(sat.getDate() + 1);
    const from = t > sat ? t : sat; // 일요일이면 일요일만
    const mon = new Date(sat); mon.setDate(sat.getDate() - 5);
    return { sat, sun, from, mon };
  }

  function bucket(ev) {
    const t = ev.n + ' ' + (ev.c || '');
    if (ev.ty === 'fest' || (blogOnly(ev) && /마켓|축제|페스타|페스티벌|장터|빛|트리/.test(ev.n))) return 'out';      // 축제·마켓·나들이
    if (/전시|展|특별전|기획전|미술관|박물관/.test(ev.n + ' ' + (ev.p || ''))) return 'see';       // 전시·박물관
    if (/체험|만들기|교실|클래스|프로그램|놀이/.test(t)) return 'do';                              // 체험
    return 'show';                                                                               // 공연
  }
  const BUCKET_LABEL = { out: '나들이·축제', show: '공연', do: '체험', see: '전시' };

  // 다른 시·군 이름이 행사 이름에 들어 있으면(블로그 글을 잘못 읽은 것) 뺀다.
  function otherPlace(ev, places) {
    const own = [ev.sd, ev.sg].filter(Boolean).map((x) => x.replace(/(특별자치시|특별자치도|특별시|광역시|도|시|군|구)$/, ''));
    for (const p of places) if (p.length >= 2 && !own.includes(p) && ev.n.includes(p)) return true;
    return false;
  }

  // 블로그에서 뽑은 같은 행사(같은 지역·같은 기간)는 하나로 묶고, 소개한 글 수를 센다.
  // 공식 출처에 같은 기간·같은 이름의 행사가 있으면 그 행사에 글 수만 더해 준다.
  const nk = (t) => String(t || '').toLowerCase().replace(/20\d\d년?|제\s*\d+\s*회|[^0-9a-z가-힣]/g, '');
  const PHRASE = /[가-힣A-Za-z0-9]{2,}(?:\s?[가-힣A-Za-z0-9]+)?\s?(?:축제|마켓|페스티벌|페스타|빛축제|썰매장|스케이트장|전시회?|체험전|박람회|공연)/g;
  function clusterBlogs(rows) {
    const keep = [], groups = new Map(), official = [];
    for (const ev of rows) {
      if (!blogOnly(ev)) { const c = Object.assign({}, ev); keep.push(c); official.push(c); continue; }
      const k = [ev.sd, ev.s, ev.e].join('|');
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(ev);
    }
    for (const g of groups.values()) {
      const text = nk(g.map((ev) => ev.n + ' ' + (ev.c || '')).join(' '));
      const off = official.find((o) => o.sd === g[0].sd && o.s === g[0].s && (o.e || o.s) === (g[0].e || g[0].s) && nk(o.n).length >= 3 && text.includes(nk(o.n)));
      if (off) { off.blogs = (off.blogs || 0) + g.length; continue; }
      const named = g.filter((ev) => !NOISE.test(ev.n) && !GENERIC.test(ev.n.trim()));
      if (!named.length && g.length < 3) continue;
      // 글들에 가장 많이 나온 행사 이름을 대표 이름으로
      const cnt = new Map();
      for (const ev of g) for (const m of new Set((ev.n + ' ' + (ev.c || '')).match(PHRASE) || [])) { const t = m.trim(); if (!GENERIC.test(t) && !NOISE.test(t)) cnt.set(t, (cnt.get(t) || 0) + 1); }
      const top = [...cnt.entries()].sort((a, b) => b[1] - a[1] || a[0].length - b[0].length)[0];
      const score = (ev) => (/(공원|박물관|과학관|도서관|센터|광장|마을|숲|해변|강|대교|시장|타워)/.test(ev.n) ? -20 : 0) + ev.n.length;
      named.sort((a, b) => score(a) - score(b));
      const best = Object.assign({}, named[0] || g[0]);
      if (top && top[1] >= Math.max(2, g.length / 3)) best.n = top[0];
      else if (!named.length) continue;
      best.k = g.some((ev) => ev.k) ? 1 : 0;
      best.sg = best.sg || (g.find((ev) => ev.sg) || {}).sg || '';
      best.blogs = g.length;
      keep.push(best);
    }
    return keep;
  }

  function scoreOf(ev, wk) {
    const s = d(ev.s), e = d(ev.e) || s;
    const text = `${ev.n} ${ev.c || ''} ${ev.p || ''}`;
    const why = [];
    let sc = 0;
    const kid = ev.k || KIDS.test(ev.n) || KID_PLACE.test(ev.p || '') || (ev.ag && KID_AGE.test(ev.ag));
    if (!kid) return null;
    if (ev.ag && ADULT.test(ev.ag) && !KID_AGE.test(ev.ag)) return null;
    if (ADULT.test(ev.n)) return null;
    if (ev.k) sc += 4;
    if (KIDS.test(ev.n)) sc += 2;
    if (KID_PLACE.test(ev.p || '')) sc += 1;
    if (ev.ag && KID_AGE.test(ev.ag)) { sc += 1; why.push(ev.ag.length > 14 ? '아이 관람 가능' : ev.ag); }

    const len = Math.round((e - s) / DAY) + 1;
    if (s >= wk.mon && e <= wk.sun) { sc += 4; why.unshift(len <= 2 ? '이번 주말에만' : '이번 주에만'); }
    else if (s >= new Date(wk.mon - 7 * DAY)) { sc += 3; why.unshift('새로 시작'); }
    else if (e <= new Date(+wk.sun + 7 * DAY)) { sc += 2; why.unshift('곧 끝나요'); }
    else if (len > 60) { sc -= 2; why.push('주말 언제 가도 OK'); }

    if (ev.blogs > 1) { sc += Math.min(4, ev.blogs - 1); why.push(`블로그 ${ev.blogs}곳 소개`); }
    if (/^(무료|0원?)$/.test((ev.fe || '').trim()) || /무료/.test(`${ev.n} ${ev.c || ''}`)) { sc += 1; why.push('무료'); }
    if (ev.im) sc += 1;
    if (ev.p) sc += 1;
    if (String(ev.sr).includes(',')) sc += 1;
    if (blogOnly(ev)) sc -= 1;
    return { ev, sc, why, b: bucket(ev) };
  }

  /** data: events.json 행, opts: {sido, sgg, today, hidden:Set(키), n} → [{ev, sc, why, b, label}] */
  function pickWeekend(data, opts) {
    opts = opts || {};
    const wk = weekendOf(opts.today || new Date());
    const hidden = opts.hidden || new Set();
    const n = opts.n || 8;
    const places = opts.places || [];
    let rows = data.filter((ev) => {
      if (opts.sido && ev.sd !== opts.sido) return false;
      const s = d(ev.s), e = d(ev.e) || s;
      if (!s || e < wk.from || s > wk.sun) return false;
      if (blogOnly(ev) && (NOISE.test(ev.n) || GENERIC.test(ev.n.trim()) || otherPlace(ev, places))) return false;
      return true;
    });
    rows = clusterBlogs(rows).filter((ev) => !hidden.has(pickKey(ev)));
    // 시·군·구를 골랐으면 그 동네 것에 +3 (모자라면 같은 시·도의 가까운 곳으로 채워짐)
    const scored = rows.map((ev) => scoreOf(ev, wk)).filter(Boolean);
    if (opts.sgg) scored.forEach((p) => { if (p.ev.sg === opts.sgg) p.sc += 3; else p.near = true; });
    scored.sort((a, b) => b.sc - a.sc || (a.ev.s < b.ev.s ? 1 : -1));
    // 출처끼리 이름이 살짝 달라 안 합쳐진 같은 공연은 하나만
    const seenName = new Set();
    const uniq = scored.filter((p) => {
      const k = p.ev.s + p.ev.n.replace(/\[.*?\]|\(.*?\)|<.*?>|＜.*?＞/g, '').trim().replace(/^(연극|뮤지컬|공연)\s*/, '').replace(/[^0-9a-z가-힣]/gi, '').slice(0, 4);
      if (seenName.has(k)) return false; seenName.add(k); return true;
    });
    // 종류를 섞는다: 한 종류에 최대 3개, 같은 장소 최대 1개
    const out = [], perB = {}, perPlace = new Set();
    for (const p of uniq) {
      if (out.length >= n) break;
      const pl = (p.ev.p || '').replace(/\s|\[.*?\]|\(.*?\)/g, '');
      if ((perB[p.b] || 0) >= 3) continue;
      if (pl && perPlace.has(pl)) continue;
      perB[p.b] = (perB[p.b] || 0) + 1; if (pl) perPlace.add(pl);
      p.label = BUCKET_LABEL[p.b];
      out.push(p);
    }
    for (const p of uniq) {  // 종류 제한 때문에 자리가 남으면 점수 순으로 채움(같은 장소는 여전히 하나)
      if (out.length >= n) break;
      const pl = (p.ev.p || '').replace(/\s|\[.*?\]|\(.*?\)/g, '');
      if (out.includes(p) || (pl && perPlace.has(pl))) continue;
      if (pl) perPlace.add(pl);
      p.label = BUCKET_LABEL[p.b]; out.push(p);
    }
    return { picks: out, weekend: wk, total: uniq.length };
  }
  const pickKey = (ev) => `${ev.sd}|${ev.n}|${ev.s}`;

  // 늘 열려 있는 장소 중 이번 주에 가 볼 곳: 주마다 다른 순서(주 번호로 섞기), 종류는 섞고, 사진 있는 곳 먼저.
  function weekNo(t) { const d0 = new Date(t); d0.setHours(0, 0, 0, 0); return Math.floor((d0 - new Date(2026, 0, 5)) / (7 * DAY)); }
  function rand(seed) { let x = seed >>> 0 || 1; return () => { x ^= x << 13; x ^= x >>> 17; x ^= x << 5; return (x >>> 0) / 4294967296; }; }
  const PLACE_PRI = { '테마파크': 3, '박물관': 3, '농어촌 체험': 3, '체험': 3, '전통 체험': 2, '레저·놀이': 3, '수목원': 2, '자연·생태': 2, '어린이도서관': 2,
    '공원': 1, '휴양림': 2, '바다': 1, '전시관': 2, '미술관': 1, '관광지': 1, '견학': 2, '유람선': 2, '민속마을': 2, '캠핑장': 1, '도서관': 0, '과학관': 3, '동물·농장': 3, '전망·케이블카': 2, '공연장': 0, '문화시설': 0 };
  function pickPlaces(places, opts) {
    opts = opts || {};
    const hidden = opts.hidden || new Set(), n = opts.n || 4;
    const r = rand(weekNo(opts.today || new Date()) * 7919 + (opts.sgg || opts.sido || '').length * 31);
    const pool = places.filter((p) => !hidden.has(placeKey(p)) && (!opts.sgg || p.sg === opts.sgg || !p.sg))
      .map((p) => ({ p, sc: (PLACE_PRI[p.k] || 1) + (p.im ? 2 : 0) + (p.c ? 0.5 : 0) + r() * 4 }))
      .sort((a, b) => b.sc - a.sc);
    const out = [], kinds = {};
    for (const x of pool) { if (out.length >= n) break; if (kinds[x.p.k]) continue; kinds[x.p.k] = 1; out.push(x.p); }
    for (const x of pool) { if (out.length >= n) break; if (!out.includes(x.p)) out.push(x.p); }
    return out;
  }
  const placeKey = (p) => `place|${p.sd}|${p.n}`;

  const api = { pickWeekend, pickKey, weekendOf, pickPlaces, placeKey, PLACE_PRI };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else Object.assign(root, api);
})(typeof window !== 'undefined' ? window : this);
