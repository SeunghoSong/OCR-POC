# 1. 파이썬 3.10 경량 베이스 이미지 사용
FROM python:3.10-slim

# 2. 필수 시스템 패키지 설치 (OpenCV 및 C++ 빌드 의존성)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 3. 작업 디렉터리 설정
WORKDIR /app

# 4. 의존성 파일 복사 및 설치 (도커 레이어 캐싱 활용)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. 소스 코드 복사
COPY . .

# 6. EasyOCR 사전 모델 다운로드 (컨테이너 최초 기동 속도 최적화)
RUN python -c "import easyocr; easyocr.Reader(['en'], gpu=False)"

# 7. 포트 노출 (1번 Node.js 게이트웨이가 호출하는 포트)
EXPOSE 5000

# 8. 서버 실행 명령
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "5000"]
