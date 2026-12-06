# 행사 수집 키 설정

`scripts/fetch_events.py`가 매일 아침 6시(한국 시간)에 아래 출처를 모두 돌고, 이름·지역·기간이 겹치는 행사는 하나로 합쳐 `events.json`을 만듭니다.
키가 없는 출처는 건너뛰고, 실패한 출처는 지난번 결과(`data/src_*.json`)를 그대로 씁니다. 출처별 결과는 `sources.json`에서 볼 수 있어요.

키는 저장소 **Settings → Secrets and variables → Actions → New repository secret** 에 넣습니다.

| 출처 | 담기는 행사 | Secret | 받는 곳 |
|---|---|---|---|
| 공공데이터 표준데이터 | 지자체 축제, 공연·행사 | 필요 없음 | – |
| 한국관광공사 TourAPI | 전국 축제·행사 (대표 사진 포함) | `DATA_GO_KR_KEY` | data.go.kr 에서 "한국관광공사_국문 관광정보 서비스_GW"(15101578) 활용신청 |
| 문화포털 한눈에보는문화정보 | 공연·전시, 행사·축제, 교육·체험 (박물관·도서관·문화재단 등) | `DATA_GO_KR_KEY` (같은 키) | data.go.kr 에서 "한국문화정보원_한눈에보는문화정보조회서비스"(15138937) 활용신청 |
| KOPIS 공연예술통합전산망 | 전국 공연장(대학 공연장 포함) 공연, 공연 축제 (포스터 포함) | `KOPIS_KEY` | kopis.or.kr 회원가입 → 공연통계 → 공연예술통합전산망 OpenAPI 신청 |
| 카카오(다음) 블로그·카페·웹 검색 | 네이버와 같은 검색어로 찾은 최근 3주 글에서 AI가 뽑은 행사 | `KAKAO_REST_KEY`, `ANTHROPIC_API_KEY` | 아래 참고 |
| 네이버 블로그·뉴스 검색 | `scripts/naver_queries.txt` 검색어(시도별 축제·행사·플리마켓 등)로 찾은 최근 3주 글에서 AI가 뽑은 행사 | `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`, `ANTHROPIC_API_KEY` | 아래 참고 |
| 인스타그램 해시태그 | `scripts/hashtags.txt`의 태그 게시물에서 AI가 날짜·장소를 뽑은 행사 | `IG_USER_ID`, `IG_ACCESS_TOKEN`, `ANTHROPIC_API_KEY` | 아래 참고 |

`DATA_GO_KR_KEY`는 data.go.kr 마이페이지의 **일반 인증키(Decoding)** 를 넣습니다.

## 카카오(다음) 검색 (추천, 카드 등록 없음)

1. developers.kakao.com 에 카카오 계정으로 로그인
2. **내 애플리케이션 → 애플리케이션 추가하기** (앱 이름: 우리동네행사, 회사명: 개인 이름)
3. 만든 앱의 **앱 키**에서 **REST API 키** 복사 → `KAKAO_REST_KEY`
4. (선택) `ANTHROPIC_API_KEY` 가 있으면 AI가 글을 읽고, 없으면 무료 규칙 추출(제목의 행사 이름 + 본문의 날짜·지역)을 씀

블로그·카페·웹 검색 각각 하루 30,000회 무료. 한 번 돌 때 검색 약 290회, AI는 최대 1,500개 글(25개씩 묶어 약 60번 호출). 줄이려면 Variables에 `KAKAO_MAX_DOCS`.

## 네이버 검색 (선택)

2026년 7월 31일부터 네이버 검색 API 신규 키는 개발자센터가 아니라 **NAVER API HUB**(네이버 클라우드)에서만 받을 수 있습니다.
하루 25,000회 무료는 그대로지만 네이버 클라우드 가입, 실명 인증, 카드 등록이 필요합니다.
받은 Client ID / Client Secret 을 `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` 에 넣으면 됩니다.

## 인스타그램

크롤링은 인스타 약관 위반이라 공식 Graph API의 Hashtag Search만 씁니다.

1. 인스타 계정을 **비즈니스(또는 크리에이터) 계정**으로 바꾸고 페이스북 페이지에 연결
2. developers.facebook.com 에서 앱 만들기 → Instagram Graph API 추가 → **Instagram Public Content Access** 권한(해시태그 검색에 필요, 앱 검수 필요)
3. 그래프 API 탐색기에서 `instagram_basic`, `pages_show_list` 권한으로 토큰 발급 → **장기 토큰(60일)** 으로 교환 → `IG_ACCESS_TOKEN`
4. `GET /me/accounts?fields=instagram_business_account` 로 나온 ID → `IG_USER_ID`
5. console.anthropic.com 에서 API 키 → `ANTHROPIC_API_KEY`

제한: 7일 동안 서로 다른 해시태그 30개, 해시태그별 최근 24시간 게시물만 조회됩니다. 그래서 매일 돌려서 쌓습니다.
장기 토큰은 60일마다 새로 받아 넣어야 합니다.

선택 설정(Variables 탭): `CLAUDE_MODEL`(기본 `claude-haiku-5-5`, 가장 저렴), `IG_MAX_POSTS`(하루에 AI로 읽을 게시물 최대 수, 기본 300).

## 직접 돌려 보기

```
DATA_GO_KR_KEY=... KOPIS_KEY=... python3 scripts/fetch_events.py events.json          # 전부
python3 scripts/fetch_events.py events.json kopis                                    # KOPIS만 새로 받고 나머지는 저장된 것 사용
```
