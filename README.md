# OCR-POC

폰 카메라로 촬영한 프레임을 실시간으로 서버에 전송해 OCR 처리하고, 결과를 DB/대시보드에 반영하는 프로젝트.

## 구조

```
├── docker-compose.yml         # [루트] 3개 파트를 통합 실행하는 Master Docker Compose 파일
├── .gitignore                 # [루트] 테스트 사진, 임시 파일 및 불필요한 파일 제외 설정
├── zone1_client/               # [Member 1] 클라이언트 파트 (폰 카메라 캡처 + 전송 서버)
├── zone2_ocr_server/           # [Member 2] OCR AI 서버 파트
└── zone3_db_dashboard/         # [Member 3] DB & 대시보드 파트
```

각 파트의 실행 방법/구성은 해당 폴더의 README를 참고한다.

- [zone1_client/README.md](zone1_client/README.md)
- [zone2_ocr_server/README.md](zone2_ocr_server/README.md)
- [zone3_db_dashboard/README.md](zone3_db_dashboard/README.md)

## 전체 실행

루트에서 아래 명령으로 3개 파트를 한 번에 실행한다.

```bash
docker compose up --build
```

현재 zone1_client(client), zone2_ocr_server(ocr-server), zone3_db_dashboard(db-dashboard) 3개 서비스가 모두 구성되어 있다. 모든 서비스는 `ocr-net` 공유 네트워크에 붙어 서비스명으로 서로 통신한다. `db-dashboard`는 `SUPABASE_URL` / `SUPABASE_SERVICE_KEY` / `OPENAI_API_KEY`가 필요하므로, 실행 전 [zone3_db_dashboard/.env.example](zone3_db_dashboard/.env.example)을 복사해 `zone3_db_dashboard/.env`를 채워야 한다.
