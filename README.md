# 해외제조업소 갱신 / 정밀검사 업데이트 알림

공공데이터포털 [해외제조업소 정보 API](https://www.data.go.kr/data/15073967/openapi.do)에서
해외제조업소 코드를 불러와 **2년 등록 갱신**과 **5년 정밀검사**의 다음 마감일을 계산하고,
업데이트 대상을 단계별로 나눠 보여줍니다.

- **마감 3개월 전 목록**: 먼저 업데이트할 것 (마감 3개월 전 ~ 1개월 전 직전)
- **마감 1개월 전 목록**: 지금 업데이트할 것 (마감 1개월 전 ~ 마감일)

두 목록은 겹치지 않습니다. 1개월 이내로 들어온 항목은 3개월 목록에서 빠지고 1개월 목록으로 옮겨집니다.
마감일은 기준일 + 주기(2년/5년)를 반복해서, 오늘 이후로 가장 가까운 날로 계산합니다.
단계 개월 수는 `.env`의 `ALERT_MONTHS`(기본 `3,1`)로 바꿀 수 있습니다.

## 폴더 구조
```
YHS_practice/
├─ backend/    파이썬 백엔드 — 계산(expiry.py), 공공 API(api_client.py), DB(db.py·tab2.py), HTTP API(api.py·api_tab2.py),
│              CLI(main.py), 테스트(tests/), 판독 JSON 예시(samples/), 백엔드가 띄우는 HTML(web/registry_home.html)
└─ frontend/   Next.js 화면 — 홈·탭 2 (백엔드 /registry/v2 에 연결)
```
**백엔드 명령은 모두 `backend/` 폴더에서**, 화면 명령은 `frontend/` 폴더에서 실행합니다. `.env`와 `data/registry.db`도 `backend/` 안에 생깁니다.

## 설치
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # DATA_GO_KR_SERVICE_KEY 에 인증키(디코딩 키) 입력
```

엔드포인트: `https://apis.data.go.kr/1471000/IprtFoodOvseaMnftBsshInfoService02/getIprtFoodOvseaMnftBsshInfoInq02`
(요청 파라미터: `serviceKey`, `pageNo`, `numOfRows`, `type=json`)

## 사용
```bash
cd backend
python main.py               # 랜덤 3개 업소: 이름 / 기준일 / 다음 갱신·정밀검사일 / 코드
python main.py -n 5          # 랜덤 5개
python main.py --ping        # 연결 확인 (샘플 3건)
python main.py --inspect     # 날짜 필드 확인 → EXPIRY_BASE_FIELD 결정
python main.py --all         # 전체 조회 → 3개월 전 / 1개월 전 업데이트 대상
python main.py --all --code 업소코드
python main.py --all --csv output/result.csv
python main.py --from-file tests/sample_response.json   # 키 없이 오프라인 테스트
pytest -q
```

## 응답 필드 메모
| 필드 | 의미(추정) |
|---|---|
| OCTR_MNFT_BSSH_CD / _NM / _ADDR | 해외제조업소 코드 / 이름 / 주소 |
| NATN_NM, AREA_NM | 국가, 지역 |
| CERT_NM, CERT_INST_CERT_DT, CERT_INST_EXPRN_DT | 식품안전관리 인증명, 인증일, 인증 만료일 |
| DSCTN_YN, DSCTN_DT | 폐업 여부, 폐업일 |
| FCLT_RTRCN_DT | 시설 취소일 |
| FOOD_SLDT_BGNG_DT / END_DT, MARN_BGNG_DT | 의미 확인 필요 |

응답에 "등록일/갱신일"이라고 명확한 필드가 없어, 2년 계산 기준 필드는 `.env`의
`EXPIRY_BASE_FIELD`, 5년 정밀검사 기준 필드는 `INSPECTION_BASE_FIELD`로 지정합니다. `--inspect`로 실제 값을 보고 정하세요.

각 기준 필드가 비어 있으면 `FOOD_SLDT_BGNG_DT` → `MARN_BGNG_DT` → `CERT_INST_CERT_DT`
순서로 값이 있는 첫 필드를 쓰고, 어떤 필드를 썼는지 괄호로 표시합니다.

## 화면 (frontend/, Next.js)

`frontend/`는 `registry_home_prototype.html`과 같은 디자인·UI로 만든 홈·탭 2 화면입니다(스타일은 원본 CSS를 그대로 옮김).
백엔드의 `/registry/v2` API에 연결되며, 아래 "홈·탭 2 화면" 절의 계산 규칙을 그대로 따릅니다.

- **홈** `/`: 작업 화주 띠, 만료 알림 띠(가장 급한 항목 n건 · 해외제조업소/정밀검사 1개월 이하)
- **탭 2** `/registry/`: 화주 선택 · [📄 서류 올리기], 하위 탭(해외제조업소 2년 / 정밀검사 5년), 검색·라벨 범례,
  3개월 전 · 1개월 이하 두 구간 카드, 상세·이력 패널, 갱신 기록 / 재검사(새 실적) 기록 대화상자
- 화면 아래 프로토타입 도구(백엔드 상태·가상 데이터 처음으로)는 시연 모드(`REGISTRY_DEMO`≠0)일 때만 보입니다

### 실행 (터미널 2개)
```bash
cd backend && python tab2_demo.py && REGISTRY_TODAY=2026-11-29 REGISTRY_HOLIDAYS_FILE=tests/holidays_demo.txt uvicorn api:app --port 8000
```
```bash
cd frontend && npm install && npm run dev   # http://localhost:3000
```
- 백엔드 주소를 바꾸려면 `frontend/.env.local`에 `NEXT_PUBLIC_API_BASE=http://...`, 화면 주소가 다르면 백엔드에 `FRONTEND_ORIGIN`도 맞춥니다.
- 실제 서류로 쓸 때는 아래 "실행 — 실제 서류"처럼 `REGISTRY_TODAY` 없이, `REGISTRY_DEMO=0`으로 켭니다.

### 예전 화면 API (`/registry/...`, 공공 API 업소 기준)
| 메서드·경로 | 용도 |
|---|---|
| `GET /registry/notices?kind=factory\|inspection&q=&stage=` | 하위 탭 목록(구간별) |
| `GET /registry/counts` | 하위 탭 건수 |
| `GET /registry/history/{code}` | 업소 이력(갱신·정밀검사) |
| `GET /registry/preview?kind=&date=` | 저장하면 다음 마감일 |
| `POST /registry/updates` | 기록 저장 `{kind, factory_code, date, code?, note?}` (헤더 `X-User` = 입력자) |
| `POST /registry/sync` | 업소 정보 받기 |

오류는 `{"error": {"code", "message"}}` (`not_configured`, `mfds_api_error`, `not_found`, `invalid_date`, `code_required`).

## 홈·탭 2 화면 (backend/web/registry_home.html, 화주·실적·서류 올리기 포함)

`backend/web/registry_home.html`은 백엔드가 직접 띄웁니다(`http://localhost:8000/app/`). 화면은 `/registry/v2/...` API만 부르고,
마감일·남은 영업일·라벨(긴급·주의·유효·확인 필요)·구간(1개월 이하·3개월 전)은 모두 서버(`tab2.py`)가 계산합니다.

- 해외제조업소: 등록(갱신)일 + 2년 / 정밀검사 실적: 승인일 + 5년 (`expiry.add_years`, 당일까지 사용)
- 구간(달력): 만료일 ≤ 오늘 + 1개월 = 1개월 이하, ≤ 오늘 + 3개월 = 3개월 전 (`expiry.add_months`, 말일 보정). 만료·3개월 밖은 목록에서 빠짐
- 라벨: 남은 영업일(주말·공휴일 제외). 업소코드 긴급 ≤10·주의 ≤20, 실적 긴급 ≤15·주의 ≤30 (`FACTORY_URGENT_BD` 등 환경 변수로 변경)
- 화주별 업소·실적, 갱신·검사 기록, 코드 변경, 올린 서류는 `data/registry.db`에 모두 쌓입니다(지우지 않음)
- 서류 올리기: **판독 JSON**은 내용을 읽습니다(`samples/import_decl_A.json`, `samples/test_report_A.json`). **PDF·엑셀**은 실제 판독이 아직 없어 원래 화면과 같은 가상 판독 결과(후보 2건)를 돌려줍니다

### 실행 — 실제 서류 (빈 DB에서 시작)
```bash
cd backend
pip install -r requirements.txt
REGISTRY_DEMO=0 REGISTRY_HOLIDAYS_FILE=공휴일목록.txt uvicorn api:app --port 8000
```
- `REGISTRY_TODAY`는 **넣지 않습니다**(넣으면 그 날짜를 오늘로 보고 남은 날을 셉니다).
- 공휴일 목록 파일(한 줄에 `YYYY-MM-DD`)을 주지 않으면 **주말만 빼고** 영업일을 셉니다(화면 아래에 "공휴일 미반영"). 대체·임시공휴일까지 넣은 실제 목록을 쓰세요.
- `REGISTRY_DEMO=0`이면 시연 도구(백엔드 상태·가상 데이터 처음으로)가 꺼지고, PDF·엑셀은 가상 후보 대신 "판독 미구현" 오류를 냅니다.

### 실행 — 시연 (가상 데이터)
```bash
cd backend
python tab2_demo.py      # 가상 화주(A사·B사)·가상 업소 6곳·실적 6건
REGISTRY_TODAY=2026-11-29 REGISTRY_HOLIDAYS_FILE=tests/holidays_demo.txt uvicorn api:app --port 8000
```
브라우저에서 `http://localhost:8000/app/`. 화면 아래 **프로토타입 도구**의 백엔드 상태(정상·느린 응답·정밀검사 실적 응답만 실패·백엔드 꺼짐)는 서버가 실제로 그렇게 응답하게 바꾸고, [가상 데이터 처음으로]는 가상 데이터와 상태를 처음으로 되돌립니다. 실제 데이터로 쓸 때는 `REGISTRY_DEMO=0`으로 이 도구를 끕니다.
`REGISTRY_TODAY`를 빼면 실제 오늘, `REGISTRY_HOLIDAYS_FILE`을 빼면 주말만 빼고 영업일을 셉니다.

| 메서드·경로 (`/registry/v2`) | 용도 |
|---|---|
| `GET /config` | 기준일·라벨 기준 |
| `GET /due?kind=factory\|record&shipper_id=&q=&within=1m` | 하위 탭 목록(두 구간), 홈 띠(`within=1m`) |
| `GET /detail/{kind}/{id}` | 상세·이력(갱신 이력·코드 변경 / 검사 이력·실적 갱신 사슬) |
| `GET /judge?kind=&date=` | 날짜를 넣으면 마감일·남은 영업일·라벨 미리보기 |
| `POST /updates` | 해외제조업소 갱신 기록 `{kind:"factory", id, date, new_code?, note?}` / 재검사(새 실적) `{kind:"record", id, date, new_code, icode, note?}` |
| `POST /uploads` · `POST /uploads/{id}/commit` · `POST /uploads/{id}/cancel` · `GET /uploads?shipper_id=` | 서류 올리기 → 등록 후보 → 등록 / 취소, 최근 올린 파일 |
| `POST /demo/mode` `{mode}` | 백엔드 상태 바꾸기 `normal`·`slow`·`partial`·`backend_off` (`REGISTRY_DEMO=0`이면 꺼짐) |
| `POST /demo/reset` | 가상 데이터·상태 처음으로 (`REGISTRY_DEMO=0`이면 꺼짐) |
