# -*- coding: utf-8 -*-
import time
import os
import re
import json
import asyncio
import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import uvicorn

app = FastAPI()

OUTPUT_JSON_DIR = "output_json"
CAPTURES_DIR = "captures"
os.makedirs(OUTPUT_JSON_DIR, exist_ok=True)
os.makedirs(CAPTURES_DIR, exist_ok=True)

# ==============================================================================
# ★ [플러그인 OCR 엔진 아키텍처]
# ==============================================================================
CURRENT_ENGINE_TYPE = "easyocr"

class BaseOCREngine:
    def extract_text(self, image):
        raise NotImplementedError

class EasyOCREngine(BaseOCREngine):
    def __init__(self):
        import easyocr
        print("[INFO] EasyOCR 딥러닝 엔진 로딩 중...")
        self.reader = easyocr.Reader(['en'], gpu=False)
        print("[SUCCESS] EasyOCR 준비 완료! (스레드 격리 모드)")

    def extract_text(self, image):
        return self.reader.readtext(
            image,
            text_threshold=0.35,
            low_text=0.15,
            link_threshold=0.35,
            paragraph=False
        )

def get_ocr_engine(engine_type="easyocr"):
    if engine_type == "easyocr":
        return EasyOCREngine()
    else:
        raise ValueError(f"지원하지 않는 엔진입니다: {engine_type}")

ocr_engine = get_ocr_engine(CURRENT_ENGINE_TYPE)

# ==============================================================================
# 파이프라인 파라미터
# ==============================================================================
MIN_CONFIDENCE = 0.35
MIN_TEXT_LEN = 20
DEDUP_COOLDOWN = 2.0
capture_count = 0

last_saved_card_id = ""
last_saved_title = ""
last_saved_time = 0

def clean_and_resize(image, target_w=960):
    h, w = image.shape[:2]
    if w > target_w:
        scale = target_w / float(w)
        target_h = int(h * scale)
        resized = cv2.resize(image, (target_w, target_h), interpolation=cv2.INTER_AREA)
    else:
        resized = image
    return resized

def parse_card_text_by_position(results, auto_id):
    sorted_results = sorted(results, key=lambda r: (r[0][0][1], r[0][0][0]))
    
    card_id = None
    title_candidates = []
    paragraphs = []
    current_paragraph = []
    last_y = -1

    for bbox, text, conf in sorted_results:
        t = text.strip()
        if len(t) < 2:
            continue

        curr_y = bbox[0][1]

        if not card_id:
            match = re.match(r'^\d{1,3}$', t)
            if match:
                card_id = str(match.group(0)).zfill(3)
                continue

        if len(paragraphs) == 0 and len(current_paragraph) == 0 and (t.isupper() or len(title_candidates) < 2):
            if len(t.split()) <= 6 and not t.endswith('.'):
                title_candidates.append(t)
                last_y = curr_y
                continue

        if last_y != -1 and (curr_y - last_y > 40):
            if current_paragraph:
                paragraphs.append(" ".join(current_paragraph))
                current_paragraph = []

        current_paragraph.append(t)
        last_y = curr_y

    if current_paragraph:
        paragraphs.append(" ".join(current_paragraph))

    if not card_id:
        card_id = f"CARD_{auto_id:03d}"

    title = " ".join(title_candidates).strip() if title_candidates else "UNKNOWN"
    card_body = "\n\n".join(paragraphs).strip()

    if title == "UNKNOWN" and paragraphs:
        title = paragraphs[0]
        card_body = "\n\n".join(paragraphs[1:]).strip()

    raw_text = f"{title}\n\n{card_body}".strip()

    return {
        "card_id": card_id,
        "title": title,
        "card_body": card_body if card_body else title,
        "raw_text": raw_text
    }

def print_pretty_card_box(card_id, title, card_body, conf, elapsed, json_file):
    border = "═" * 70
    print("\n" + "╔" + border + "╗")
    print(f"║ 📇 [Card #{card_id}]  {title.upper():<54} ║")
    print("╠" + border + "╣")
    
    paragraphs = card_body.split("\n\n")
    for p in paragraphs:
        words = p.split()
        line = "║   "
        for w in words:
            if len(line) + len(w) + 1 > 67:
                print(f"{line:<69}║")
                line = "║   " + w + " "
            else:
                line += w + " "
        if line.strip() != "║":
            print(f"{line:<69}║")
        print(f"║{' ':<70}║")

    print("╠" + border + "╣")
    print(f"║ 📊 신뢰도: {conf*100:.1f}%  |  ⏱️ 소요: {elapsed:.2f}s  |  💾 {json_file:<24} ║")
    print("╚" + border + "╝\n")

@app.get("/")
async def get_index():
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h2>index.html 파일을 찾을 수 없습니다.</h2>")

@app.websocket("/ws/stream")
async def video_stream_endpoint(websocket: WebSocket):
    global capture_count, last_saved_card_id, last_saved_title, last_saved_time
    await websocket.accept()
    print("\n" + "="*65)
    print("📱 [CONNECTED] 스마트폰 카메라 연결 (스레드 격리 & 지연 0% 모드)")
    print("="*65)

    latest_frame = None

    async def receive_frames():
        """스마트폰에서 들어오는 영상 중 항상 '가장 최신 프레임 1장'만 메모리에 유지"""
        nonlocal latest_frame
        try:
            while True:
                data = await websocket.receive_bytes()
                nparr = np.frombuffer(data, np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if frame is not None:
                    latest_frame = frame  # 항상 최신 프레임으로 덮어씀 (과거 프레임 자동 폐기!)
        except WebSocketDisconnect:
            pass
        except Exception:
            pass

    async def process_ocr_worker():
        """메인 이벤트 루프를 방해하지 않고 별도 스레드에서 OCR을 실행하는 비동기 워커"""
        nonlocal latest_frame
        global capture_count, last_saved_card_id, last_saved_title, last_saved_time

        while True:
            if latest_frame is not None:
                # 1. 최신 프레임을 꺼내고 버퍼를 즉시 비움 (실시간 동기화)
                frame_to_process = latest_frame
                latest_frame = None

                start_time = time.time()
                capture_count += 1

                target_img = clean_and_resize(frame_to_process, target_w=960)
                cv2.imwrite(f"{CAPTURES_DIR}/latest_raw.jpg", target_img)

                # 2. ★ 핵심: asyncio.to_thread로 OCR을 별도 스레드에서 실행! (이벤트 루프 멈춤 100% 방지)
                results = await asyncio.to_thread(ocr_engine.extract_text, target_img)
                elapsed = time.time() - start_time

                if results:
                    valid_results = [r for r in results if r[2] >= 0.20 and len(r[1].strip()) >= 2]

                    if valid_results:
                        confidences = [float(r[2]) for r in valid_results]
                        avg_conf = sum(confidences) / len(confidences)

                        parsed = parse_card_text_by_position(valid_results, capture_count)

                        if avg_conf >= MIN_CONFIDENCE and len(parsed["raw_text"]) >= MIN_TEXT_LEN:
                            now = time.time()
                            card_id = parsed["card_id"]
                            title_prefix = parsed["title"][:12]

                            is_dup = (card_id == last_saved_card_id or title_prefix == last_saved_title) and (now - last_saved_time < DEDUP_COOLDOWN)

                            if not is_dup:
                                last_saved_card_id = card_id
                                last_saved_title = title_prefix
                                last_saved_time = now

                                img_filename = f"{CAPTURES_DIR}/card_{card_id}_{capture_count:04d}.jpg"
                                cv2.imwrite(img_filename, target_img)

                                json_data = {
                                    "card_id": card_id,
                                    "title": parsed["title"],
                                    "card_body": parsed["card_body"],
                                    "raw_text": parsed["raw_text"],
                                    "confidence": round(avg_conf, 3),
                                    "captured_image": img_filename,
                                    "processing_time_sec": round(elapsed, 3),
                                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")
                                }

                                json_filename = f"{OUTPUT_JSON_DIR}/card_{card_id}_{capture_count:04d}.json"
                                with open(json_filename, "w", encoding="utf-8") as jf:
                                    json.dump(json_data, jf, ensure_ascii=False, indent=2)

                                with open("latest_card_preview.txt", "w", encoding="utf-8") as pf:
                                    pf.write(f"[{card_id}] {parsed['title']}\n\n{parsed['card_body']}\n\n(신뢰도: {avg_conf*100:.1f}%)")

                                print_pretty_card_box(
                                    card_id,
                                    parsed["title"],
                                    parsed["card_body"],
                                    avg_conf,
                                    elapsed,
                                    f"card_{card_id}_{capture_count:04d}.json"
                                )
                            else:
                                print(f"[{time.strftime('%H:%M:%S')}] 🔁 [중복 스킵] #{card_id} 【{parsed['title'][:15]}】")

            await asyncio.sleep(0.05) # 50ms 대기

    recv_task = asyncio.create_task(receive_frames())
    proc_task = asyncio.create_task(process_ocr_worker())

    done, pending = await asyncio.wait([recv_task, proc_task], return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    print("\n📴 [DISCONNECTED] 스마트폰 연결 종료")

if __name__ == "__main__":
    print(f"🚀 FastAPI 서버 시작 (엔진: {CURRENT_ENGINE_TYPE.upper()}): http://localhost:8000")
    # 웹소켓 타임아웃 방지 옵션 추가
    uvicorn.run(app, host="0.0.0.0", port=8000, ws_ping_interval=10, ws_ping_timeout=30)
