# 🧠 [Zone 2: PROCESSING] 실시간 비전 AI & OCR 파이프라인 명세서 및 개발 일지
> **담당자**: 2번 (백엔드 서버 & AI 비전 엔지니어링)  
> **프로젝트**: Physical AI 컨베이어 OCR & Vector DB 시스템  
> **최종 업데이트**: 2026-08-24

---

## 1. 내 파트 개요 및 핵심 목표

1번 Client 게이트웨이(Node.js / Express)로부터 **`POST /ocr` HTTP 요청으로 수신된 Base64 프레임 이미지를 디코딩하여, [안전한 컬러 샤프닝 전처리]와 [지능형 영문 철자 교정 후처리]를 거쳐 3번 DB에 오직 필수적인 3개 필드(`card_id`, `card_body`, `timestamp`)만 담은 초슬림 정형 JSON을 생성하여 전달하는 고성능 중추 신경망 역할**을 담당합니다.

### 🎯 핵심 4대 목표
1. **1번 Node.js 게이트웨이 연동 (`POST /ocr`)**: Base64 이미지 수신 및 실시간 텍스트 결과 반환 (기본 포트: 5000)
2. **3대 핵심 필드 초슬림 JSON 규격**: `card_id`, `card_body`, `timestamp`만 깔끔하게 저장/전송
3. **지능형 영문 철자 교정 후처리 (`pyspellchecker`)**: `Iaid ➡️ laid`, `Ihe ➡️ the`, `shor ➡️ short` 등 비전 오인식 0.001초 자동 복원
4. **스레드 격리 비차단 연산 (`asyncio.to_thread`)**: 무거운 AI 연산 중에도 메인 이벤트 루프가 멈추지 않아 높은 처리량 보장

---

## 2. 🔌 1번과 2번의 통신 인터페이스 규격 (I/O Specification)

### 📥 1번(Client Gateway)으로부터 받는 요청 (INPUT)
* **엔드포인트**: `POST http://localhost:5000/ocr`
* **요청 바디 (JSON)**:
```json
{
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD..."
}
```

### 📤 1번(Client Gateway)으로 돌려주는 응답 (OUTPUT)
* **응답 바디 (JSON)**:
```json
{
  "card_id": "001",
  "text": "THE QUIET MACHINERY OF CITIES\n\nBeneath every pavement there is a second city that almost no one sees..."
}
```

---

## 3. 🛠️ 개발 & 수정 히스토리 (Changelog & Iteration History)

### 📍 [Iteration 1.0 ~ 22.0] — 초기 구축부터 `.gitignore` 완성까지
* 웹소켓 구축, QR 코드 지원, 줌/초점 컨트롤, 10 FPS 래치, 컬러 원본 최적화, 초록색 박스 크롭, 회색 제목 완벽 검출, 플러그인 엔진, 문단별 줄바꿈 뷰어, 비동기 스레드 격리, `pyspellchecker` 오타 교정, `card_body` 통합, 3대 필드 JSON 초슬림화, `.gitignore` 완성.

### 📍 [Iteration 23.0] — 🌟 1번 Node.js 게이트웨이 호환 `POST /ocr` 엔드포인트 구축 (현재 버전)
* **목표**: 1번 팀원이 완성한 Express/Socket.io 게이트웨이(`OCR-POC-main`)와 100% 한 몸으로 연동
* **구현 내용**:
  1. Base64 JPEG 이미지 문자열을 디코딩하여 OpenCV 매트릭스로 즉시 변환하는 파이프라인 추가.
  2. `POST /ocr` 엔드포인트 구축: 1번이 `ocrClient.js`를 통해 보낸 이미지를 받아 OCR 추론 후 `output_json/` 폴더에 최종 3대 필드(`card_id`, `card_body`, `timestamp`) JSON을 자동 생성하고, 1번 화면 로그용 `{ text, card_id }`를 즉시 반환.
  3. 기본 포트를 1번이 지정한 **`5000`번 포트**로 세팅.
  4. **결과**: 1번의 소스 코드를 단 한 줄도 수정하지 않고 완벽하게 한 번에 결합 완료!

---

## 4. 향후 수정 및 고도화 계획 (Next Roadmap)

- [ ] **3번 Supabase 모듈 직접 호출 연동**: 파일 저장 방식 외에 `save_to_supabase()` 파이썬 함수 직결 옵션 추가
- [ ] **Docker Compose 통합**: 1번 Node.js 게이트웨이(포트 8000) + 2번 Python OCR(포트 5000)을 `docker-compose.yml`로 묶어 원터치 구동
