# zone3_db_dashboard

2번(`zone2_ocr_server`)이 생성하는 카드 결과 JSON(`output_json/card_*.json`)을 감시해, OpenAI 임베딩을 생성하고
Supabase(pgvector)에 적재하는 백엔드 파트. 전체 프로젝트 구조는 [루트 README](../README.md) 참고.

> 현재까지는 **DB 적재 파이프라인**만 구현되어 있고, 모니터링/시맨틱 검색 **대시보드 UI**는 아직 구축 전이다
> (폴더명의 "dashboard"는 최종 목표 범위를 나타내며, 현재 상태는 하단 "진행 상황" 참고).

## 구성

- `server.js` : 진입점. `git-sync` 동기화와 파일 워처를 함께 기동
- `watcher.js` : `WATCH_FOLDER`를 감시(`chokidar`)하다가 새 JSON 파일이 생기면 파싱해 `db.js`로 전달
- `db.js` : `card_body`를 OpenAI 임베딩으로 변환 후 Supabase `ocr_records` 테이블에 insert
- `git-sync.js` : (선택) `GIT_REPO_PATH`에서 5초 간격으로 `git pull origin dev` — 2번/3번이 같은 머신·네트워크가 아닐 때 output_json을 동기화하기 위한 보조 수단
- `package.json` / `package-lock.json` : Node.js 의존성 (`@supabase/supabase-js`, `openai`, `chokidar`, `dotenv`, `express`)
- `.env.example` : 필요한 환경 변수 목록 (복사해서 `.env`로 채워 사용)

## 데이터 흐름

```
zone2_ocr_server/output_json/card_{id}_{n}.json
        │  (파일 생성 감지)
        ▼
   watcher.js (chokidar)
        │  JSON 파싱 → { card_id, card_body, timestamp }
        ▼
   db.js
        │  1) OpenAI text-embedding-3-small 로 card_body 임베딩 생성
        │  2) Supabase ocr_records 테이블에 insert(card_id, seq, card_body, embedding, captured_at)
        ▼
   Supabase (pgvector)
```

파일명 `card_{id}_{seq}.json`에서 뒤쪽 숫자(`seq`)를 시퀀스 번호로 사용해 저장한다.

## 환경 변수

`.env.example`을 복사해 `.env`를 만들고 값을 채운다.

```bash
cp .env.example .env
```

| 변수 | 설명 |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | Supabase 프로젝트 접속 정보 |
| `OPENAI_API_KEY` | 임베딩 생성용 OpenAI API 키 |
| `WATCH_FOLDER` | 감시할 output_json 폴더 경로 |
| `GIT_REPO_PATH` | (선택) git-sync가 pull할 로컬 클론 경로. 볼륨 공유 방식을 쓸 경우 비워둔다 |

## 실행

### 로컬

```bash
cd zone3_db_dashboard
npm install
cp .env.example .env   # 값 채우기
npm start
```

### Docker (단독 실행)

이 폴더 안의 `docker-compose.yml`은 **zone3만 단독으로** 띄워서 개발/테스트할 때 쓴다. 3개 파트를 함께 띄우려면 [루트 docker-compose.yml](../docker-compose.yml)을 사용한다.

```bash
cd zone3_db_dashboard
cp .env.example .env   # 값 채우기
docker compose up --build
```

기본 설정은 `../zone2_ocr_server/output_json`을 컨테이너의 `/app/output_json`으로 마운트해 그대로 감시한다.

### 루트에서 3파트 통합 실행

```bash
docker compose up --build
```

루트 compose는 zone2의 `output_json` 폴더를 zone3 컨테이너에 볼륨으로 공유하므로, 별도의 git 동기화 없이도 2번이 생성한 카드 JSON을 바로 감시할 수 있다. `zone3_db_dashboard/.env`는 로컬에 미리 준비되어 있어야 한다(민감정보라 git에는 포함하지 않음).

## 알아두어야 할 점 (통합 시 확인된 사항)

- `git-sync.js`는 `GIT_REPO_PATH`가 비어 있으면 앱 실행 디렉터리에서 `git pull`을 시도하다 실패 로그만 남기고 넘어간다(치명적 오류 아님). 같은 docker 네트워크에서 볼륨으로 `output_json`을 공유하는 구성(루트 compose 기준)에서는 `GIT_REPO_PATH`를 비워두고 이 로그는 무시해도 된다.
- `watcher.js`의 파일명 파싱 정규식(`card_(\d+)_(\d+)\.json`)은 2번이 카드 번호를 숫자로 인식하지 못했을 때 쓰는 대체 ID(`CARD_XXX`)가 포함된 파일명은 매칭하지 못한다. 숫자 카드 ID만 정상적으로 시퀀스가 추출된다.
- `express`는 의존성에 포함되어 있지만 현재 코드에서는 아직 사용하지 않는다 — 대시보드 UI/조회 API를 붙일 때 사용할 것으로 보인다.

## 진행 상황 / 향후 계획

- [x] Supabase insert + OpenAI 임베딩 파이프라인 (`db.js`)
- [x] `output_json` 폴더 워처 (`watcher.js`)
- [x] (선택) git 기반 원격 동기화 (`git-sync.js`)
- [ ] 실시간 관제 대시보드 UI (수신 프레임/최신 카드 피드/시스템 로그)
- [ ] 자연어 질문 기반 시맨틱 벡터 검색 API/화면
