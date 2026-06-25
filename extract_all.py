import os
import glob
import cv2
import numpy as np
from pdf2image import convert_from_path
from PIL import Image
import easyocr
from openpyxl import Workbook
from openpyxl.styles import PatternFill

# pip install easyocr pdf2image
# pip install pytesseract Pillow

'''
入力図面をOCRで読み取り、図面中に存在する必要項目を抽出しExcel出力を行う
1. 1PDF文書が複数ページの場合、および複数PDF文書を考慮

2. pdf_pathに存在するすべてのPDF文章を処理対象とする

3. 前処理（CLAHE＋二値化＋シャープ化）を行い、OCR精度を向上させる

4. 複数図面フォーマットに対応するための候補ごとの座標情報を前もってコード上に登録しておく

5. 複数画面の切り分けを、入力図面中の特徴的な文字列の有無により判定(暫定)
   フォーマットA：図面中に「トラップ」の文字列がある場合(「トラッ」、「トラ」のバリエーションを考慮)
   フォーマットB：図面中に「ウォシュレット」の文字列がある場合(「ウォシュ」のバリエーションを考慮)

6. 結果をExcelに出力
   フォーマットことに収集候補が異なるため、ORを取ってExcel化
   ・存在しない列は"-"を入力します。
   ・精度の列を作成し、confidence値を設定。
     精度は以下のConfidence範囲ごとに色付け。
     95%以上：色付けなし
     70%-95%未満：黄色
     70%未満：赤色
'''


# =========================
# 設定
# =========================
POPLER_PATH = r"C:\poppler-26.02.0\Library\bin"
PDF_DIR = r"C:\Users\GEG03\dev\ocr-read"  # PDFがあるフォルダ
OUTPUT_EXCEL = "result.xlsx"

# =========================
# OCRリーダ
# =========================
reader = easyocr.Reader(['ja', 'en'])

# =========================
# 前処理（CLAHE＋二値化＋シャープ化）
# =========================
def preprocess_image(img_pil):
    img_np = np.array(img_pil)
    img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)

    # CLAHE
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # 二値化（Otsu）
    _, th = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # シャープ化
    kernel = np.array([[0, -1, 0],
                       [-1, 5, -1],
                       [0, -1, 0]])
    sharp = cv2.filter2D(th, -1, kernel)

    return sharp

# =========================
# OCR（最適設定）
# =========================
def run_ocr_optimized(pre_np):
    results = reader.readtext(
        pre_np,
        detail=1,
        contrast_ths=0.05,
        adjust_contrast=0.7,
        text_threshold=0.3,
        decoder='beamsearch'
    )
    return results

# =========================
# 座標抽出共通関数
# =========================
def extract_by_bbox(results, x_min, x_max, y_min, y_max):
    texts = []
    confs = []

    for bbox, text, conf in results:
        x1, y1 = bbox[0]
        x2, y2 = bbox[2]
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2

        if x_min <= cx <= x_max and y_min <= cy <= y_max:
            texts.append(text)
            confs.append(conf)

    if not texts:
        return "-", 0.0

    return " ".join(texts), float(np.mean(confs))

# =========================
# フォーマット別 座標マップ
# =========================
FORMAT_MAP = {
    "A": {
        "名称":  {"x_min":1300, "x_max":2300, "y_min":4200, "y_max":4420},
        "製図":  {"x_min":2500, "x_max":2700, "y_min":4200, "y_max":4300},
        "検図":  {"x_min":2500, "x_max":2700, "y_min":4350, "y_max":4460},
        "日付":  {"x_min":2780, "x_max":3080, "y_min":4350, "y_max":4470},
        "品番":  {"x_min":4700, "x_max":5100, "y_min":4250, "y_max":4380},
        # 図番など追加したければここに
    },
    "B": {
        "名称":  {"x_min":5500, "x_max":6050, "y_min":4000, "y_max":4150},
        "製図":  {"x_min":3800, "x_max":4050, "y_min":4100, "y_max":4220},
        "検図1": {"x_min":4200, "x_max":4450, "y_min":4070, "y_max":4190},
        "検図2": {"x_min":4200, "x_max":4450, "y_min":4150, "y_max":4260},
        "日付":  {"x_min":4500, "x_max":4800, "y_min":4100, "y_max":4220},
        "品番":  {"x_min":5600, "x_max":5950, "y_min":4210, "y_max":4350},
        "備考":  {"x_min":3700, "x_max":4250, "y_min":4350, "y_max":4470},
    }
}

# =========================
# フォーマット判定（方法2：特徴文字列）
# =========================
def detect_format(results):
    all_text = " ".join([t for _, t, _ in results])

    # フォーマットB優先（ウォシュレット）
    if ("ウォシュレット" in all_text) or ("ウォシュ" in all_text):
        return "B"
    # フォーマットA（トラップ）
    if ("トラップ" in all_text) or ("トラッ" in all_text) or ("トラ" in all_text):
        return "A"

    # デフォルトはAにしておく（必要なら変更）
    return "A"

# =========================
# 1ページ分の項目抽出
# =========================
def extract_fields_for_page(results, fmt):
    coord_map = FORMAT_MAP.get(fmt, {})
    row = {}

    # まず全キーを "-" 初期化（Excel列用）
    all_keys = set()
    for m in FORMAT_MAP.values():
        all_keys.update(m.keys())
    for k in all_keys:
        row[k] = ("-", 0.0)

    # 実際に存在するキーだけ上書き
    for key, coord in coord_map.items():
        value, conf = extract_by_bbox(results,
                                      coord["x_min"], coord["x_max"],
                                      coord["y_min"], coord["y_max"])
        row[key] = (value, conf)

    return row

# =========================
# PDF1件を処理（全ページ）
# =========================
def process_pdf(pdf_path):
    pages = convert_from_path(pdf_path, dpi=400, poppler_path=POPLER_PATH)
    rows = []

    for page_index, img in enumerate(pages, start=1):
        pre_np = preprocess_image(img)
        results = run_ocr_optimized(pre_np)

        fmt = detect_format(results)
        fields = extract_fields_for_page(results, fmt)

        # 付加情報
        fields["__pdf__"] = (os.path.basename(pdf_path), 1.0)
        fields["__page__"] = (page_index, 1.0)
        fields["__format__"] = (fmt, 1.0)

        rows.append(fields)

    return rows

# =========================
# Excel出力
# =========================
def export_to_excel(all_rows, output_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "OCR結果"

    # 全列名を集約
    all_keys = set()
    for row in all_rows:
        all_keys.update(row.keys())
    # メタ情報を先頭に
    meta_keys = ["__pdf__", "__page__", "__format__"]
    field_keys = sorted(k for k in all_keys if k not in meta_keys)
    headers = meta_keys + field_keys

    # ヘッダ行
    ws.append(headers)

    # 色設定
    yellow = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
    red = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")

    # データ行
    for row in all_rows:
        line = []
        confs = []

        for key in headers:
            value, conf = row.get(key, ("-", 0.0))
            line.append(value)
            confs.append(conf)

        ws.append(line)
        excel_row_idx = ws.max_row

        # 精度に応じた色付け（メタ列は除外）
        for col_idx, (key, conf) in enumerate(zip(headers, confs), start=1):
            if key in meta_keys:
                continue
            cell = ws.cell(row=excel_row_idx, column=col_idx)
            if conf < 0.7:
                cell.fill = red
            elif conf < 0.95:
                cell.fill = yellow
            # 0.95以上は色なし

    wb.save(output_path)

# =========================
# メイン処理
# =========================
def main():
    pdf_files = glob.glob(os.path.join(PDF_DIR, "*.pdf"))
    all_rows = []

    for pdf_path in pdf_files:
        print(f"Processing: {pdf_path}")
        rows = process_pdf(pdf_path)
        all_rows.extend(rows)

    export_to_excel(all_rows, OUTPUT_EXCEL)
    print(f"Excel出力完了: {OUTPUT_EXCEL}")

if __name__ == "__main__":
    main()
