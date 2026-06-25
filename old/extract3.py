import numpy as np
from pdf2image import convert_from_path
import easyocr
import math
import re

# ============================
# Poppler パス（環境に合わせて変更）
# ============================
POPLER_PATH = r"C:\poppler-26.02.0\Library\bin"

# ============================
# PDF → 画像（1ページ目）
# ============================
def pdf_to_image_first_page(pdf_path):
    images = convert_from_path(pdf_path, dpi=300, poppler_path=POPLER_PATH)
    return images[0]

# ============================
# EasyOCR 読み取り
# ============================
reader = easyocr.Reader(['ja', 'en'])

def run_ocr(img):
    img_np = np.array(img)
    return reader.readtext(img_np, detail=1)

# ============================
# 行クラスタリング（あなたのPDF向けに最適化）
# ============================
def cluster_lines(results, y_threshold=150):
    lines = []
    for bbox, text, conf in results:
        y_center = (bbox[0][1] + bbox[2][1]) / 2
        matched = False

        for line in lines:
            if abs(line["y"] - y_center) < y_threshold:
                line["texts"].append(text)
                line["confs"].append(conf)
                matched = True
                break

        if not matched:
            lines.append({"y": y_center, "texts": [text], "confs": [conf]})

    # y座標でソート（上→下）
    lines.sort(key=lambda x: x["y"])
    return lines

# ============================
# 同一行内のキーワード後ろを抽出
# ============================
def extract_value_in_line(line_text, key_words):
    for key in key_words:
        if key in line_text:
            idx = line_text.find(key) + len(key)
            value = line_text[idx:].strip("：: ")
            return value
    return None

# ============================
# キーワード辞書
# ============================
KEYWORDS = {
    "名称": ["名称", "名 称"],
    "製図": ["製図", "製 図"],
    "検図": ["検図", "検 図"],
    "日付": ["日付", "日 付"],
    "品番": ["品番"],
    "図番": ["図番", "図 番"]
}

# ============================
# 誤読補正（PJOO1 → PJ001 など）
# ============================
def normalize_value(value):
    if value is None:
        return None
    value = value.replace("O", "0").replace("o", "0")
    value = value.replace("l", "1").replace("I", "1")
    return value

# ============================
# メイン抽出処理
# ============================
def extract_fields(results):
    lines = cluster_lines(results)
    extracted = {}

    for field, keys in KEYWORDS.items():
        found = None

        for line in lines:
            line_text = " ".join(line["texts"])
            value = extract_value_in_line(line_text, keys)

            if value:
                conf = float(np.mean(line["confs"]))
                value = normalize_value(value)
                found = (value, conf)
                break

        extracted[field] = {
            "value": found[0] if found else None,
            "confidence": found[1] if found else None
        }

    return extracted

# ============================
# 実行関数
# ============================
def process_pdf(pdf_path):
    img = pdf_to_image_first_page(pdf_path)

    # ★ デバッグ用：画像を表示して罫線が残っているか確認
    print("画像を表示します。閉じると OCR が開始されます。")
    img.show()  # ← ここで画像が開く（Windowsならフォトアプリなど）

    input("画像を閉じたら Enter を押してください...")

    results = run_ocr(img)
    return extract_fields(results)

# ============================
# 実行例
# ============================
if __name__ == "__main__":
    pdf_path = "sample.pdf"
    data = process_pdf(pdf_path)

    for k, v in data.items():
        print(f"{k}: {v['value']} (conf={v['confidence']})")
