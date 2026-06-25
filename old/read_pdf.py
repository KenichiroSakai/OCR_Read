from pdf2image import convert_from_path
import easyocr
import numpy as np

# PDF → 画像化
def pdf_to_images(pdf_path, dpi=300, poppler_path=None):
    return convert_from_path(pdf_path, dpi=dpi, poppler_path=poppler_path)

# EasyOCR 読み取り
def ocr_image(image, reader):
    # PIL.Image → NumPy array に変換
    img_np = np.array(image)
    result = reader.readtext(img_np)
    return result

# メイン処理
if __name__ == "__main__":
    pdf_path = r"C:\Users\GEG03\dev\ocr-read\sample.pdf"
    poppler_bin = r"C:\poppler-26.02.0\Library\bin"  # PATH を通したなら不要

    # ① PDF → 画像
    images = pdf_to_images(pdf_path, dpi=300, poppler_path=poppler_bin)
#    images = pdf_to_images(pdf_path, dpi=300)
    print(f"ページ数: {len(images)}")

    # ② EasyOCR 初期化（日本語 + 英語）
    reader = easyocr.Reader(['ja', 'en'])

    # ③ 各ページを OCR
    for idx, img in enumerate(images):
        print(f"\n--- Page {idx+1} ---")
        results = ocr_image(img, reader)

        # ④ 読み取り結果を表示
        for bbox, text, confidence in results:
            print(f"{text}  (conf={confidence:.2f})")
