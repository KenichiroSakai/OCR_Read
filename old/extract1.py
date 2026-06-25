import os
import numpy as np
from pdf2image import convert_from_path
import easyocr
import math

# ============================
# 0. Poppler パス設定（Windows）
# ============================
POPLER_PATH = r"C:\poppler-26.02.0\Library\bin"  # ←環境に合わせて変更

# ============================
# 1. PDF → 画像変換（1ページ目のみ）
# ============================
def pdf_to_image_first_page(pdf_path):
    images = convert_from_path(pdf_path, dpi=300, poppler_path=POPLER_PATH)
    return images[0]  # 1ページ目だけ


# ============================
# 2. OCR（EasyOCR + numpy対応）
# ============================
reader = easyocr.Reader(['ja', 'en'])

def run_ocr(img):
    img_np = np.array(img)  # numpy配列に変換
    results = reader.readtext(img_np, detail=1)
    # results = [(bbox, text, confidence), ...]
    return results


# ============================
# 3. 座標距離
# ============================
def distance(p1, p2):
    return math.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2)


# ============================
# 4. 同一ブロック内のキーワード後ろを抽出
# ============================
def extract_value_in_same_block(text, key_words):
    for key in key_words:
        if key in text:
            idx = text.find(key) + len(key)
            value = text[idx:].strip()
            value = value.lstrip("：: ")
            return value
    return None


# ============================
# 5. キーワード右側の値を抽出（従来ロジック）
# ============================
def find_value_right_of_key(results, key_words, y_tolerance=25):
    candidates = []

    for bbox, text, conf in results:
        if any(k in text for k in key_words):
            key_right_x = bbox[2][0]
            key_y_center = (bbox[0][1] + bbox[2][1]) / 2

            for bbox2, text2, conf2 in results:
                x1 = bbox2[0][0]
                y_center = (bbox2[0][1] + bbox2[2][1]) / 2

                if x1 > key_right_x and abs(y_center - key_y_center) < y_tolerance:
                    dist = distance((key_right_x, key_y_center), (x1, y_center))
                    candidates.append((dist, text2, conf2))

    if not candidates:
        return None, None

    candidates.sort(key=lambda x: x[0])
    _, value, conf = candidates[0]
    return value, conf


# ============================
# 6. ハイブリッド抽出（同一ブロック → 右側）
# ============================
def find_value(results, key_words):
    # 1. 同一ブロック内に値があるかチェック
    for bbox, text, conf in results:
        value = extract_value_in_same_block(text, key_words)
        if value:
            return value, conf

    # 2. 右側探索
    return find_value_right_of_key(results, key_words)


# ============================
# 7. キーワード辞書
# ============================
KEYWORDS = {
    "名称": ["名称", "名 称"],
    "製図": ["製図"],
    "検図": ["検図"],
    "日付": ["日付", "日 付"],
    "品番": ["品番"],
    "図番": ["図番", "図 番"]
}


# ============================
# 8. 抽出メイン処理
# ============================
def extract_fields(results):
    extracted = {}

    for field, keys in KEYWORDS.items():
        value, conf = find_value(results, keys)
        extracted[field] = {
            "value": value,
            "confidence": conf
        }

    return extracted


# ============================
# 9. 実行関数
# ============================
def process_pdf(pdf_path):
    img = pdf_to_image_first_page(pdf_path)
    results = run_ocr(img)
    extracted = extract_fields(results)
    return extracted


# ============================
# 10. 実行例
# ============================
if __name__ == "__main__":
    pdf_path = "sample.pdf"
    data = process_pdf(pdf_path)

    for k, v in data.items():
        print(f"{k}: {v['value']} (conf={v['confidence']})")
