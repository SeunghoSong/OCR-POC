# zone2_ocr_server

1번(`zone1_client`)이 `POST /ocr`로 보낸 Base64 프레임 이미지를 디코딩해 컬러 샤프닝 전처리 → EasyOCR 추론 →
영문 철자 교정 후처리를 거친 뒤, 3번(`zone3_db_dashboard`)에 필요한 3개 필드(`card_id`, `card_body`, `timestamp`)만
담은 JSON을 생성하는 OCR AI 서버 파트. 전체 프로젝트 구조는 [루트 README](../README.md) 참고.

## 구성

- `server.py` : FastAPI 서버. `POST /ocr` 엔드포인트, 전처리/후처리 파이프라인
- `requirements.txt` : Python 의존성
- `Dockerfile`, `docker-compose.yml` : 컨테이너 빌드/실행 설정
- `captures/` : 처리된 프레임 스냅샷 저장 위치 (런타임 생성, git에는 포함하지 않음)
- `output_json/` : 카드별 결과 JSON 저장 위치 (런타임 생성, git에는 포함하지 않음)
- `DEVLOG.md` : 개발 반복 히스토리(Iteration 1~23) 및 zone2 폴더 통합 기록

## 1번 ↔ 2번 통신 인터페이스 규격

- **엔드포인트**: `POST http://localhost:5000/ocr`
- **요청 바디**

```json
{ "image": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD..." }
```

- **응답 바디** (1번 화면 로그용)

```json
{ "card_id": "001", "text": "THE QUIET MACHINERY OF CITIES\n\n..." }
```

- **3번 전달용 저장 파일** (`output_json/card_{id}_{n}.json`, 신뢰도 0.35 이상 & 본문 20자 이상일 때만 생성)

```json
{ "card_id": "001", "card_body": "...", "timestamp": "2026-08-24T12:00:00" }
```

## 처리 파이프라인

1. Base64 데이터 URL 디코딩 → OpenCV BGR 매트릭스 변환
2. 컬러 엣지 샤프닝 전처리 (`advanced_color_preprocessing`, 960px 리사이즈 + 언샤프 마스크)
3. EasyOCR 추론 (`asyncio.to_thread`로 메인 이벤트 루프 비차단 처리)
4. 신뢰도 0.20 미만 결과 필터링 후 Y좌표 기준 정렬 → 카드 ID/문단 파싱 (`parse_card_text_by_position`)
5. `pyspellchecker` 기반 영문 철자 교정 후처리 (`intelligent_post_process`, OCR 흔한 오인식 사전 매핑 포함)
6. 동일 카드 중복 저장 방지 (2초 쿨다운) 후 `output_json/`에 3대 필드 JSON 저장 + `captures/`에 스냅샷 저장
7. 1번에 `{ text, card_id }` 응답 반환

## 기술 스택 선정 이유

- **FastAPI**: 비동기(`async/await`) 네이티브 지원으로 다중 요청·대용량 스트리밍 처리에 적합하고, Python 프레임워크 중 처리 속도가 빠름.
- **EasyOCR (vs Tesseract/PaddleOCR)**: PyTorch 딥러닝 기반(CRAFT 검출 + CRNN 인식)으로 조명 변화·폰트 다양성·카메라 왜곡에 강하고, 신뢰도 점수를 제공해 불량 데이터 필터링이 쉬움.
- **`pyspellchecker` 후처리**: 비전 오인식(`Iaid`→`laid`, `Ihe`→`the` 등)을 규칙 기반 사전 매핑 + 사전 기반 교정으로 0.001초 내 자동 복원.
- **`asyncio.to_thread`**: OCR 추론처럼 무거운 동기 연산을 별도 스레드로 격리해, 여러 요청이 몰려도 메인 이벤트 루프가 멈추지 않게 함.

## 실행

### 로컬

```bash
cd zone2_ocr_server
pip install -r requirements.txt
python server.py
```

`http://localhost:5000`에서 서버가 뜬다.

### Docker (단독 실행)

이 폴더 안의 `docker-compose.yml`은 **zone2만 단독으로** 띄워서 개발/테스트할 때 쓴다. zone1(클라이언트), zone3(DB/대시보드)까지 함께 띄우려면 [루트 docker-compose.yml](../docker-compose.yml)을 사용한다.

```bash
cd zone2_ocr_server
docker compose up --build
```

`http://localhost:5000`으로 접속 가능하며, 컨테이너는 `ocr-net` 공유 네트워크에 붙는다.

### 1번(zone1_client)과 연동 테스트

```bash
# zone2 서버를 먼저 띄운 뒤
cd zone1_client
OCR_ENDPOINT=http://localhost:5000/ocr npm start
```

같은 Docker 네트워크(`ocr-net`)에서 함께 띄운 경우에는 서비스명으로 통신한다: `OCR_ENDPOINT=http://ocr-server:5000/ocr`.

## 향후 계획

자세한 로드맵과 반복 개발 히스토리는 [DEVLOG.md](DEVLOG.md) 참고. 핵심은 3번 Supabase 모듈(`save_to_supabase()`) 직접 호출 연동과 이미지 전처리 고도화(적응형 이진화, ROI 자동 크롭).
