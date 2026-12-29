# 공부해야 강해짐 · 서버

중앙대학교 캡스톤디자인 06분반 08팀의 수학 학습 서비스 백엔드입니다. FastAPI와 PostgreSQL로 계정별 학습 기록을 관리하고, 별도 워커가 사진·PDF 풀이를 전사해 학생 확인, 평가·첨삭, 복습으로 연결합니다.

이 공개본은 개발 서버 `main`의 `96e4c4456c8c42c97d95466a116f34f7c8567f4c`을 기준으로 준비했습니다. 앱·서버·AI의 제출 시점 버전과 Android APK는 [최종 제출 저장소](https://github.com/2026-capstone-study-stronger/study-stronger-final)에서 확인할 수 있습니다.

## 구성

| 경로 | 내용 |
| --- | --- |
| `main.py`, `run_server.py` | FastAPI 앱과 로컬 실행 진입점 |
| `worker.py`, `ai_model/` | 전사·평가 워커와 공개 AI 저장소 서브모듈 |
| `sql/` | 기존 PostgreSQL 스키마를 위한 버전별 이관 |
| `contracts/` | 전사·평가·회상 JSON 계약과 예시 |
| `docs/`, `flutter_example/` | API 접속 안내와 Flutter 연동 예시 |
| `tests/`, `deploy/lightsail/` | 회귀 검사와 Caddy·systemd 설정 예시 |

## 로컬 실행

Python 3.12 환경에서 저장소를 받은 뒤 API 의존성을 설치합니다.

```bash
git clone https://github.com/2026-capstone-study-stronger/study-stronger-server-public-.git
cd study-stronger-server-public-
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp -n .env.example .env
.venv/bin/python run_server.py
```

| 주소 | 용도 |
| --- | --- |
| `http://127.0.0.1:8000/health` | API 프로세스 응답 |
| `http://127.0.0.1:8000/docs` | 현재 코드에서 생성한 Swagger 문서 |
| `http://127.0.0.1:8000/health/db` | PostgreSQL 연결 |
| `http://127.0.0.1:8000/api/v1` | 앱 및 Flutter 예시의 API 기준 주소 |

DB 기능을 실행하려면 프로젝트 기반 스키마와 역할이 준비된 별도 로컬 PostgreSQL을 연결하고 `.env`의 `DB_*` 값을 채웁니다. `sql/`은 기존 스키마에 적용하는 이관입니다. 대상 DB의 이관 이력을 확인한 뒤 필요한 스크립트를 선택합니다. API 프로세스는 이관을 자동으로 실행하지 않습니다.

### 전사·평가 워커

```bash
git submodule update --init ai_model
.venv/bin/python -m pip install -r requirements-worker.txt
```

API와 워커는 같은 DB와 파일 저장소를 사용합니다. 로컬 모의 응답을 쓰려면 `.env`에 `AI_REPO_PATH=ai_model`, `AI_WORKER_ENABLED=true`, `AI_MOCK=1`을 설정한 다음 API를 다시 실행합니다. `AI_MOCK=1`은 고정 예시 전사·평가 응답을 반환합니다. 별도 터미널에서 워커를 실행합니다.

```bash
.venv/bin/python worker.py --queue pipeline
```

### 오프라인 검사

전체 회귀 검사, 교육과정 적재, 회상 채점에는 추가 입력이 필요합니다. [공개 최종 제출본의 서버 소스](https://github.com/2026-capstone-study-stronger/study-stronger-final/tree/5e31e4fb3c817a7c54da9d1c27e59416b13417e9/server/api)에 있는 `data/`와 `vendor/`를 각각 로컬 저장소 루트에 복사합니다. Git은 두 디렉터리를 무시합니다.

AI 서브모듈과 워커 의존성을 설치한 뒤 실행합니다. DB 통합 검사는 각 테스트에 명시된 테스트 DB 설정이 있을 때 실행됩니다.

```bash
AI_MOCK=1 TEST_AI_REPO="$PWD/ai_model" .venv/bin/python -m unittest discover -s tests -v
```

## 공개 범위

서버 코드, SQL 이관, 로컬 API 접속 안내, 환경설정 예시, 테스트와 공개 AI 모듈의 고정 커밋을 포함합니다. 팀 운영 설정 및 인계 기록, 학습 데이터와 자산, 실제 인증 정보·사용자 업로드, 수집 기출 원본 PDF·이미지와 비공개 Git 이력은 공개 목록에서 제외했습니다.
