import numpy as np
import math
from pdf2image import convert_from_path
import easyocr

POPLER_PATH = r"C:\poppler-26.02.0\Library\bin"
reader = easyocr.Reader(['ja', 'en'])

def pdf_to_image_first_page(pdf_path):
    images = convert_from_path(pdf_path, dpi=300, poppler_path=POPLER_PATH)
    return images[0]

def run_ocr(img):
    img_np = np.array(img)
    return reader.readtext(img_np, detail=1)

# --- 行クラスタリング ---
def cluster_lines(results, y_threshold=20):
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
    return lines

# --- 同一行内抽出 ---
def extract_value_in_line(line_text, key_words):
    for key in key_words:
        if key in line_text:
            idx = line_text.find(key) + len(key)
            value = line_text[idx:].strip("：: ")
            return value
    return None

KEYWORDS = {
    "名称": ["名称", "名 称"],
    "製図": ["製図"],
    "検図": ["検図"],
    "日付": ["日付", "日 付"],
    "品番": ["品番"],
    "図番": ["図番", "図 番"]
}

def extract_fields(results):
    lines = cluster_lines(results)
    extracted = {}
    for field, keys in KEYWORDS.items():
        found = None
        for line in lines:
            line_text = " ".join(line["texts"])
            value = extract_value_in_line(line_text, keys)
            if value:
                conf = np.mean(line["confs"])
                found = (value, conf)
                break
        extracted[field] = {"value": found[0] if found else None,
                            "confidence": found[1] if found else None}
    return extracted

def process_pdf(pdf_path):
    img = pdf_to_image_first_page(pdf_path)
    results = run_ocr(img)
    return extract_fields(results)

if __name__ == "__main__":
    pdf_path = "sample.pdf"
    data = process_pdf(pdf_path)
    for k, v in data.items():
        print(f"{k}: {v['value']} (conf={v['confidence']})")
