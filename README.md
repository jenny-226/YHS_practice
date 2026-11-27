# 해외제조업소 갱신 만료 알림 (1단계)

공공데이터포털 [해외제조업소 정보 API](https://www.data.go.kr/data/15073967/openapi.do)에서
해외제조업소 코드를 불러오고, **2년 갱신 주기** 기준으로 만료일과 남은 일수를 계산합니다.
(5년 재정밀검사 알림은 2단계 예정)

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
python main.py               # 랜덤 3개 업소: 이름 / 승인일 / 만료일(+2년) / 코드
python main.py -n 5          # 랜덤 5개
python main.py --ping        # 연결 확인 (샘플 3건)
python main.py --inspect     # 날짜 필드 확인 → EXPIRY_BASE_FIELD 결정
python main.py --all         # 전체 조회, 만료 임박 순 출력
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
`EXPIRY_BASE_FIELD`로 지정합니다. `--inspect`로 실제 값을 보고 정하세요.

승인일은 `EXPIRY_BASE_FIELD`가 비어 있으면 `FOOD_SLDT_BGNG_DT` → `MARN_BGNG_DT` → `CERT_INST_CERT_DT`
순서로 값이 있는 첫 필드를 쓰고, 어떤 필드를 썼는지 괄호로 표시합니다.
