# zone1_client

폰 카메라로 촬영한 프레임을 WebSocket으로 서버에 전송하고, OCR 결과를 실시간 로그로 표시하는 클라이언트 파트. 전체 프로젝트 구조는 [루트 README](../README.md) 참고.

## 구성

- `server.js` : Express + Socket.io 서버
- `ocrClient.js` : OCR 엔진 서버로 프레임을 전달하는 어댑터 (`OCR_ENDPOINT` 미설정 시 목(mock) 응답)
- `public/index.html` : 연결 확인용 홈페이지 (QR코드 + OCR 결과 로그 스트림)
- `public/scan.html` : 폰에서 여는 카메라 캡처 페이지

## 기술 스택 선정 이유

- **프론트: 순수 HTML + `getUserMedia` + `qrcode.js`** — POC 단계에서 빌드 도구나 프레임워크(React 등) 없이 브라우저 표준 API만으로 카메라 캡처가 가능함을 먼저 검증하기 위함. 의존성을 최소화해 "폰에서 접속되는지"부터 빠르게 확인하는 것이 목표.
- **백엔드: Node.js + Express** — 서버 골격을 최소 구성으로 빠르게 세팅할 수 있고, 프론트/백엔드를 같은 언어(JS)로 다뤄 개발 속도를 높임.
- **전송 방식: WebSocket(Socket.io)** — 프레임을 300~500ms 간격으로 지속 전송해야 하므로, 매 요청마다 연결을 새로 맺는 HTTP 폴링보다 지연이 적고 서버→클라이언트 실시간 브로드캐스트(OCR 결과 표시)도 같은 커넥션으로 처리할 수 있음. Socket.io는 재연결 처리가 내장되어 있어 POC 수준에서 별도 구현이 필요 없음.
- **`ocrClient.js` 어댑터 + mock 응답** — OCR 엔진 서버 스펙이 아직 확정되지 않았거나 변경될 수 있으므로, 실제 엔진 없이도 프레임 캡처→전송→결과 표시 파이프라인 전체를 먼저 검증할 수 있도록 분리. 스펙이 정해지면 이 파일만 수정하면 됨.
- **Docker (Express + Socket.io 컨테이너화)** — 다른 담당자가 작업 중인 OCR 엔진과 별도 프로세스로 통합해야 하므로, 공유 네트워크(`ocr-net`)를 통해 서비스명 기반으로 통신하도록 구성. 로컬 환경 차이(Node 버전 등)에 영향받지 않고 동일하게 실행 가능.

## 실행

```bash
npm install
npm start
```

기본적으로 `http://localhost:8000`에서 서버가 뜬다.

## 폰에서 접속하기 (HTTPS 필요)

`getUserMedia`는 보안 컨텍스트(HTTPS 또는 localhost)에서만 동작하므로, 로컬 서버를 터널로 열어야 한다.

```bash
# ngrok 사용 시
ngrok http 8000

# 또는 cloudflared 사용 시
cloudflared tunnel --url http://localhost:8000
```

터널이 발급한 **https://** 로 시작하는 URL을 데스크탑 브라우저로 열면 홈페이지(`index.html`)가 뜨고, 거기에 표시된 QR코드를 폰으로 스캔하면 카메라 페이지(`scan.html`)로 연결된다. 카메라 권한을 허용하면 400ms 간격으로 프레임이 캡처되어 서버로 전송되고, 홈페이지의 로그에 OCR 결과가 실시간으로 쌓인다.

> 주의: 데스크탑 홈페이지도 `localhost`가 아니라 터널이 준 https URL로 열어야 QR코드가 올바른 (https) scan 주소를 인코딩한다.

## OCR 엔진 연동

`ocrClient.js`의 `OCR_ENDPOINT` 환경변수에 OCR 서버 URL을 설정하면, 캡처된 프레임(JPEG base64)을 `{ image }` JSON으로 POST하고 `{ text }` 형태의 응답을 기대한다. 실제 스펙이 확정되면 이 어댑터만 맞춰 수정하면 된다.

```bash
OCR_ENDPOINT=http://localhost:5000/ocr npm start
```

미설정 시에는 목(mock) 응답으로 파이프라인 동작만 확인할 수 있다.

## Docker로 실행하기

이 폴더 안의 `docker-compose.yml`은 **client만 단독으로** 띄워서 개발/테스트할 때 쓴다. zone2(OCR 서버), zone3(DB/대시보드)까지 함께 띄우려면 [루트 docker-compose.yml](../docker-compose.yml)을 사용한다.

```bash
cd zone1_client
docker compose up --build
```

`http://localhost:8000`으로 접속 가능하며, 컨테이너는 `ocr-net`이라는 공유 네트워크에 붙는다. OCR 엔진 컨테이너를 같은 `ocr-net` 네트워크에 붙이면 서비스명으로 서로 통신할 수 있다 (예: OCR 엔진 서비스명이 `ocr-engine`이면 `OCR_ENDPOINT=http://ocr-engine:5000/ocr`).

다른 팀의 docker-compose에서 이 네트워크에 합류하려면:

```yaml
networks:
  ocr-net:
    external: true
```

`OCR_ENDPOINT`는 환경변수로 오버라이드 가능하다:

```bash
OCR_ENDPOINT=http://ocr-engine:5000/ocr docker compose up --build
```

이미지만 직접 빌드/실행하려면:

```bash
docker build -t ocr-poc .
docker run -p 8000:8000 -e OCR_ENDPOINT=http://host.docker.internal:5000/ocr ocr-poc
```
