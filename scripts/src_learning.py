"""전국평생학습강좌표준데이터 (공공데이터포털 15013110, 인증키 없이 파일 다운로드).
시·군·구 평생학습관·도서관·복지관이 여는 강좌 중 아이·가족 대상만 행사로 넣는다 (예: '12월 어린이 특강 과자집 만들기')."""
import re
from common import region, clean_sgg, theme, s, today
from src_standard import download

NAME = '공공데이터 평생학습강좌(아이·가족)'
NEEDS = []
KIDS = re.compile('어린이|유아|아동|초등|가족|키즈|부모|자녀|아이|엄마|아빠|친구들')
ADULT = re.compile('성인|어르신|노인|시니어|중장년|18세 ?이상|19세|학력인정|문해|자격증|취업|창업')


def fetch():
    out, cut = [], today(-7)
    for x in download('15013110'):
        end = s(x.get('EDC_END_DAY'))
        if end < cut: continue
        nm, co, tg = s(x.get('LCTRE_NM')), s(x.get('LCTRE_CO')), s(x.get('EDC_TRGET_TYPE'))
        if not KIDS.search(nm + ' ' + tg + ' ' + co) or ADULT.search(nm + ' ' + tg): continue
        if s(x.get('EDC_MTH_TYPE')) == '온라인': continue
        addr = s(x.get('EDC_RDNMADR'))
        sido, sgg = region(x.get('INSTT_NM'), addr)
        if not sido: continue
        cost = s(x.get('LCTRE_COST'))
        t1, t2 = s(x.get('EDC_START_TIME')), s(x.get('EDC_COLSE_TIME'))
        day = s(x.get('OPER_DAY'))
        out.append({'n': nm, 's': s(x.get('EDC_START_DAY')), 'e': end, 'p': s(x.get('EDC_PLACE')),
                    'c': ' · '.join(v for v in [co[:200], f'대상 {tg}' if tg else '', f'접수 {s(x.get("RCEPT_START_DATE"))}~{s(x.get("RCEPT_END_DATE"))} {s(x.get("RCEPT_MTH_TYPE"))}'.strip()] if v),
                    'a': addr, 't': s(x.get('OPER_PHONE_NUMBER')), 'u': s(x.get('HOMEPAGE_URL')), 'o': s(x.get('OPER_INSTITUTION_NM')),
                    'sd': sido, 'sg': clean_sgg(sido, sgg), 'k': 1, 'th': 'kids', 'ty': 'show',
                    'fe': '무료' if cost in ('0', '') else f'{int(cost):,}원' if cost.isdigit() else cost[:30],
                    'tm': ' '.join(v for v in [day, t1 + ('~' + t2 if t2 else '') if t1 else ''] if v), 'ag': tg[:40],
                    'r': s(x.get('REFERENCE_DATE'))})
    return out
