# 해외제조업소 갱신 / 정밀검사 업데이트 알림

공공데이터포털 [해외제조업소 정보 API](https://www.data.go.kr/data/15073967/openapi.do)에서
해외제조업소 코드를 불러와 **2년 등록 갱신**과 **5년 정밀검사**의 다음 마감일을 계산하고,
업데이트 대상을 단계별로 나눠 보여줍니다.

- **마감 3개월 전 목록**: 먼저 업데이트할 것 (마감 3개월 전 ~ 1개월 전 직전)
- **마감 1개월 전 목록**: 지금 업데이트할 것 (마감 1개월 전 ~ 마감일)

두 목록은 겹치지 않습니다. 1개월 이내로 들어온 항목은 3개월 목록에서 빠지고 1개월 목록으로 옮겨집니다.
마감일은 기준일 + 주기(2년/5년)를 반복해서, 오늘 이후로 가장 가까운 날로 계산합니다.
단계 개월 수는 `.env`의 `ALERT_MONTHS`(기본 `3,1`)로 바꿀 수 있습니다.

## 설치
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # DATA_GO_KR_SERVICE_KEY 에 인증키(디코딩 키) 입력
```

엔드포인트: `https://apis.data.go.kr/1471000/IprtFoodOvseaMnftBsshInfoService02/getIprtFoodOvseaMnftBsshInfoInq02`
(요청 파라미터: `serviceKey`, `pageNo`, `numOfRows`, `type=json`)

## 사용
```bash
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
