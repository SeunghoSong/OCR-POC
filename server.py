# -*- coding: utf-8 -*-
import time
import os
import re
import json
import base64
import asyncio
import cv2
import numpy as np
from pydantic import BaseModel
from spellchecker import SpellChecker
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import uvicorn

app = FastAPI()

# 1번 프론트엔드 연동을 위한 CORS 허용
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUT_JSON_DIR = "output_json"
CAPTURES_DIR = "captures"
os.makedirs(OUTPUT_JSON_DIR, exist_ok=True)
os.makedirs(CAPTURES_DIR, exist_ok=True)

# 0. 영문 철자 교정기(SpellChecker)
print("[INFO] 영문 철자 교정기(SpellChecker) 로딩 중...")
spell = SpellChecker(language='en')
spell.word_frequency.load_words(['wifi', 'wi-fi', 'bluetooth', 'qrcode', 'dataset'])
print("[SUCCESS] 영문 철자 교정기 준비 완료!")

# 1. OCR 엔진 로드
CURRENT_ENGINE_TYPE = "easyocr"

class BaseOCREngine:
    def extract_text(self, image):
        raise NotImplementedError

class EasyOCREngine(BaseOCREngine):
    def __init__(self):
        import easyocr
        print("[INFO] EasyOCR 딥러닝 엔진 로딩 중...")
        self.reader = easyocr.Reader(['en'], gpu=False)
        print("[SUCCESS] EasyOCR 준비 완료! (1번 Node.js 연동 모드)")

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

MIN_CONFIDENCE = 0.35
MIN_TEXT_LEN = 20
DEDUP_COOLDOWN = 2.0
capture_count = 0

last_saved_card_id = ""
last_saved_first_line = ""
last_saved_time = 0

# ==============================================================================
# 🎨 전처리: 컬러 엣지 샤프닝
# ==============================================================================
def advanced_color_preprocessing(image, target_w=960):
    h, w = image.shape[:2]
    if w > target_w:
        scale = target_w / float(w)
        target_h = int(h * scale)
        resized = cv2.resize(image, (target_w, target_h), interpolation=cv2.INTER_AREA)
    else:
        resized = image

    gaussian = cv2.GaussianBlur(resized, (0, 0), 2.0)
    sharpened = cv2.addWeighted(resized, 1.4, gaussian, -0.4, 0)
    return sharpened

# ==============================================================================
# 📝 후처리: 영문 오타 및 노이즈 자동 교정
# ==============================================================================
COMMON_OCR_REPLACEMENTS = {
    'Iaid': 'laid',
    'Ihe': 'the',
    'Ihis': 'this',
    'Ihat': 'that',
    'Ihey': 'they',
    'Ihere': 'there',
    'IS': 'is',
    'shor': 'short',
    'fo': 'for',
    've1ns': 'veins',
    'p1pes': 'pipes',
    'c1ty': 'city'
}

def correct_word_spelling(word):
    clean_w = re.sub(r'^[~`^_"\'|]+|[~`^_"\'|]+$', '', word)
    if not clean_w:
        return ""

    trailing_punct = ""
    if clean_w[-1] in '.,!?:;':
        trailing_punct = clean_w[-1]
        clean_w = clean_w[:-1]

    if clean_w in COMMON_OCR_REPLACEMENTS:
        clean_w = COMMON_OCR_REPLACEMENTS[clean_w]
    elif clean_w.isalpha() and len(clean_w) >= 3 and not clean_w.isupper():
        if clean_w.lower() not in spell:
            candidate = spell.correction(clean_w.lower())
            if candidate and len(candidate) == len(clean_w):
                if clean_w[0].isupper():
                    clean_w = candidate.capitalize()
                else:
                    clean_w = candidate

    return clean_w + trailing_punct

def intelligent_post_process(raw_text):
    cleaned = re.sub(r'[\^~_`|]+', '', raw_text)
    words = cleaned.split()
    corrected_words = [correct_word_spelling(w) for w in words]
    result = " ".join([w for w in corrected_words if w])
    result = re.sub(r':(?=\s+[A-Z]|$)', '.', result)
    return result

def parse_card_text_by_position(results, auto_id):
    sorted_results = sorted(results, key=lambda r: (r[0][0][1], r[0][0][0]))
    
    card_id = None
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

    corrected_paragraphs = [intelligent_post_process(p) for p in paragraphs]
    card_body = "\n\n".join(corrected_paragraphs).strip()

    return {
        "card_id": card_id,
        "card_body": card_body
    }

def print_pretty_card_box(card_id, card_body, conf, elapsed, json_file):
    border = "═" * 70
    print("\n" + "╔" + border + "╗")
    print(f"║ 📇 [Card #{card_id}]  {'1번 연동 성공 (JSON 자동 생성)':<45} ║")
    print("╠" + border + "╣")
    
    paragraphs = card_body.split("\n\n")
    for idx, p in enumerate(paragraphs):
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
        if idx < len(paragraphs) - 1:
            print(f"║{' ':<70}║")

    print("╠" + border + "╣")
    print(f"║ 📊 신뢰도: {conf*100:.1f}%  |  ⏱️ 소요: {elapsed:.2f}s  |  💾 {json_file:<24} ║")
    print("╚" + border + "╝\n")

# ==============================================================================
# 🌟 [1번 Node.js 게이트웨이 연동용 HTTP POST /ocr 엔드포인트]
# ==============================================================================
class OCRPayload(BaseModel):
    image: str  # Base64 데이터 URL (예: data:image/jpeg;base64,...)

@app.post("/ocr")
async def handle_ocr_request(payload: OCRPayload):
    global capture_count, last_saved_card_id, last_saved_first_line, last_saved_time
    start_time = time.time()
    capture_count += 1

    try:
        # 1. Base64 이미지 디코딩
        img_str = payload.image
        if "," in img_str:
            img_str = img_str.split(",")[1]
        img_bytes = base64.b64decode(img_str)
        nparr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if frame is None:
            return {"text": "[ERROR] Image decode failed"}

        # 2. 전처리 & AI OCR 추론
        proc_img = advanced_color_preprocessing(frame, target_w=960)
        cv2.imwrite(f"{CAPTURES_DIR}/latest_raw.jpg", proc_img)

        results = await asyncio.to_thread(ocr_engine.extract_text, proc_img)
        elapsed = time.time() - start_time

        if not results:
            return {"text": ""}

        valid_results = [r for r in results if r[2] >= 0.20 and len(r[1].strip()) >= 2]
        if not valid_results:
            return {"text": ""}

        confidences = [float(r[2]) for r in valid_results]
        avg_conf = sum(confidences) / len(confidences)

        # 3. Y좌표 위치 정렬 및 지능형 오타 교정
        parsed = parse_card_text_by_position(valid_results, capture_count)
        card_body = parsed["card_body"]
        card_id = parsed["card_id"]

        # 4. 유효 데이터 시 3번 전달용 JSON 파일 저장
        if avg_conf >= MIN_CONFIDENCE and len(card_body) >= MIN_TEXT_LEN:
            now = time.time()
            first_line = card_body.split("\n")[0][:15]

            is_dup = (card_id == last_saved_card_id or first_line == last_saved_first_line) and (now - last_saved_time < DEDUP_COOLDOWN)

            if not is_dup:
                last_saved_card_id = card_id
                last_saved_first_line = first_line
                last_saved_time = now

                img_filename = f"{CAPTURES_DIR}/card_{card_id}_{capture_count:04d}.jpg"
                cv2.imwrite(img_filename, proc_img)

                # 3번 전달용 최종 3대 필드 JSON 파일 생성
                json_data = {
                    "card_id": card_id,
                    "card_body": card_body,
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")
                }

                json_filename = f"{OUTPUT_JSON_DIR}/card_{card_id}_{capture_count:04d}.json"
                with open(json_filename, "w", encoding="utf-8") as jf:
                    json.dump(json_data, jf, ensure_ascii=False, indent=2)

                print_pretty_card_box(card_id, card_body, avg_conf, elapsed, f"card_{card_id}_{capture_count:04d}.json")

        # 1번 프론트에 결과 반환
        return {"text": card_body, "card_id": card_id}

    except Exception as e:
        print(f"[ERROR] OCR processing failed: {e}")
        return {"text": f"[ERROR] {str(e)}"}

@app.get("/")
async def root_health():
    return {"status": "ok", "service": "Zone 2 OCR AI Backend", "port": 5000}

if __name__ == "__main__":
    print(f"🚀 2번 OCR AI 백엔드 서버 가동 (1번 연동 포트: 5000): http://localhost:5000")
    uvicorn.run(app, host="0.0.0.0", port=5000)
