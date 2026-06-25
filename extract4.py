import numpy as np
from pdf2image import convert_from_path
import easyocr


# pip install easyocr pdf2image
# pip install pytesseract Pillow


'''
入力図面をOCRで読み取り、図面中に存在する必要項目を抽出しExcel出力を行う
1. 1PDF文書の最初のページに処理を限定

2. 複数図面フォーマットに対応するための候補ごとの座標情報を前もってコード上に登録しておく

3. 1ページ目のOCR結果をコンソールに出力し、bboxの座標とテキストを確認する

4. 結果をコンソール画面に出力
'''

# ============================
# Poppler パス（環境に合わせて変更）
# ============================
POPLER_PATH = r"C:\poppler-26.02.0\Library\bin"


# ============================
# デバッグ支援コード
# ============================
from PIL import ImageDraw, ImageFont

def debug_draw_ocr_boxes(img, results):
    """
    OCR結果の bbox と text を画像に描画して表示する
    """
    draw = ImageDraw.Draw(img)

    for bbox, text, conf in results:
        # bbox は4点の座標
        x1, y1 = bbox[0]
        x2, y2 = bbox[2]

        # 赤枠で囲む
        draw.rectangle([x1, y1, x2, y2], outline="red", width=3)

        # テキストを上に描画
        draw.text((x1, y1 - 20), f"{text}", fill="yellow")

    img.show()
    input("デバッグ画像を閉じたら Enter を押してください...")


def debug_draw_and_log(results, img):
    draw = ImageDraw.Draw(img)

    print("\n=== OCR BBOX DEBUG LOG ===")
    for bbox, text, conf in results:
        x1, y1 = bbox[0]
        x2, y2 = bbox[2]

        # 画像に赤枠を描画
        draw.rectangle([x1, y1, x2, y2], outline="red", width=3)

        # テキストを描画
        draw.text((x1, y1 - 20), text, fill="yellow")

        # コンソールにログ出力
        print(f"Text: {text}, Conf: {conf}")
        print(f"  BBox: x1={x1}, y1={y1}, x2={x2}, y2={y2}")
        print("")

    img.show()
    input("デバッグ画像を閉じたら Enter を押してください...")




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
# 座標決め打ち抽出
# ============================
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
        return None, None

    value = " ".join(texts)
    confidence = float(np.mean(confs))
    return value, confidence

# ============================
# 各項目の抽出（あなたの座標に基づく）
# ============================
'''
def extract_name(results):
    # 名称（2ブロックを結合）
    return extract_by_bbox(results, 1900, 3400, 6300, 6650)

def extract_seizu(results):
    # 製図（長川）
    return extract_by_bbox(results, 3800, 4000, 6300, 6450)

def extract_kenzu(results):
    # 検図（麻生）
    return extract_by_bbox(results, 3800, 4000, 6500, 6700)

def extract_date(results):
    # 日付（120704）
    return extract_by_bbox(results, 4200, 4600, 6500, 6700)

def extract_hinban(results):
    # 品番（PJOO1 → PJ001）
    value, conf = extract_by_bbox(results, 7100, 7700, 6350, 6550)
    if value:
        value = value.replace("O", "0")
    return value, conf

def extract_zuban(results):
    # 図番（A3 → 本来は別座標のはずだが、提示座標に合わせる）
    return extract_by_bbox(results, 9300, 9600, 6650, 6900)
'''
def extract_name(results):
    # 名称（2ブロックを結合）
    return extract_by_bbox(results,
        x_min=900, x_max=1700,
        y_min=3160, y_max=3320
    )

def extract_seizu(results):
    # 製図（長川）
    return extract_by_bbox(results,
        x_min=1850, x_max=2050,
        y_min=3140, y_max=3230
    )

def extract_kenzu(results):
    # 検図（麻生）
    return extract_by_bbox(results,
        x_min=1850, x_max=2050,
        y_min=3260, y_max=3350
    )

def extract_date(results):
    # 日付（12,07,04）
    return extract_by_bbox(results,
        x_min=2050, x_max=2350,
        y_min=3260, y_max=3360
    )

def extract_hinban(results):
    # 品番（PJOO1 → PJ001）
    value, conf = extract_by_bbox(results,
        x_min=3500, x_max=3900,
        y_min=3180, y_max=3300
    )
    # O を 0 に補正置換
    if value:
        value = value.replace("O", "0")
    return value, conf

def extract_zuban(results):
    # 図番（A3）
    return extract_by_bbox(results,
        x_min=4600, x_max=4800,
        y_min=3330, y_max=3450
    )


# ============================
# 全項目抽出
# ============================
def extract_all_fields(results):
    fields = {}
    fields["名称"] = extract_name(results)
    fields["製図"] = extract_seizu(results)
    fields["検図"] = extract_kenzu(results)
    fields["日付"] = extract_date(results)
    fields["品番"] = extract_hinban(results)
    fields["図番"] = extract_zuban(results)
    return fields

# ============================
# 実行関数
# ============================
def process_pdf(pdf_path):
    img = pdf_to_image_first_page(pdf_path)

    # デバッグ用：画像表示
    print("PDF→画像変換後の内容を表示します。罫線が保持されているか確認してください。")
    img.show()
    input("画像を閉じたら Enter を押してください...")

    results = run_ocr(img)

    # ★ デバッグ：OCR の bbox を描画して表示
#    debug_draw_ocr_boxes(img.copy(), results)

    # ★ デバッグ：OCRのbboxを描画＋ログ出力
    debug_draw_and_log(results, img.copy())

    return extract_all_fields(results)

# ============================
# 実行例
# ============================
if __name__ == "__main__":
#    pdf_path = "sample.pdf"
    pdf_path = "sample12.pdf"
    data = process_pdf(pdf_path)

    for k, v in data.items():
        print(f"{k}: {v[0]} (conf={v[1]})")
