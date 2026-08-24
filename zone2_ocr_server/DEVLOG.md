# Zone 2 개발 일지 (Changelog)

> `summary/` 작업 폴더(초기 개인 저장소)에서 정리해 이곳으로 통합한 개발 히스토리.

## Iteration 1.0 ~ 22.0 — 초기 구축 ~ `.gitignore` 완성

- 웹소켓 기반 스트리밍 구축, QR 코드 지원, 줌/초점 컨트롤
- 10 FPS 래치, 컬러 원본 최적화, 초록색 박스 크롭, 회색 제목 검출
- OCR 엔진 플러그인 구조화, 문단별 줄바꿈 뷰어
- `asyncio.to_thread`로 OCR 추론 비동기 스레드 격리
- `pyspellchecker` 기반 오타 교정 도입, `card_body` 필드 통합
- 응답/저장 JSON을 3대 필드(`card_id`, `card_body`, `timestamp`)로 초슬림화

이 시기의 산출물이던 웹소켓 스트리머 페이지(`index.html`, QR + `getUserMedia` 카메라 캡처)는
이후 1번 담당자가 [zone1_client](../zone1_client)에서 동일한 역할(`public/index.html`, `public/scan.html`)을
정식으로 구현하면서 역할이 이전되어, 통합 시점에 제거했다.

## Iteration 23.0 — 1번 Node.js 게이트웨이 호환 `POST /ocr` 엔드포인트 구축

- **목표**: 1번이 완성한 Express/Socket.io 게이트웨이(`zone1_client`)와 연동
- **구현 내용**
  1. Base64 JPEG 문자열을 디코딩해 OpenCV 매트릭스로 변환하는 파이프라인 추가
  2. `POST /ocr` 엔드포인트 구축: `{ image }`를 받아 OCR 추론 후 `output_json/`에 3대 필드 JSON을 저장하고, 1번 화면 로그용 `{ text, card_id }`를 즉시 반환
  3. 기본 포트를 1번이 지정한 **5000번**으로 통일
  4. 1번의 소스 코드를 수정하지 않고 결합 완료

## Zone 2 → Zone 1/Zone 3 폴더 통합 (2026-08-24)

- 개인 작업 폴더(`summary/`, 자체 git 저장소)를 `ocr-poc` 모노레포의 `zone2_ocr_server/`로 이전
- 문서 3종(`README.md`, `PROJECT_DOCUMENTATION.md`, `MY_PART_SERVER_OCR.md`)을 [README.md](README.md) + 이 파일로 재정리
- `requirements.txt`에 누락되어 있던 `pyspellchecker` 의존성 추가 (기존 상태로는 `pip install` 후 `server.py` 실행 시 `ModuleNotFoundError` 발생)
- `Dockerfile` / `docker-compose.yml`이 8000번 포트로 남아있던 것을 실제 코드·1번 연동 규격에 맞춰 **5000번**으로 통일
- 런타임 산출물(`captures/*.jpg`, `output_json/*.json`, `__pycache__/`, 캡처 이미지 샘플, `ocr_results.jsonl` 등)은 코드가 아니므로 이전하지 않고 `.gitkeep`만 유지
- 루트 [README.md](../README.md), 루트 [docker-compose.yml](../docker-compose.yml)에 zone2 서비스 블록 연결

## 향후 수정 및 고도화 계획 (Next Roadmap)

- [ ] 3번 Supabase 모듈 직접 호출 연동: 파일 저장 방식 외에 `save_to_supabase()` 파이썬 함수 직결 옵션 추가
- [ ] 모니터 빛 반사(글레어) 및 모아레 현상 완화를 위한 적응형 이진화(Adaptive Thresholding) 적용
- [ ] 텍스트 ROI(관심영역) 자동 검출 및 크롭(Crop) 로직 보완
