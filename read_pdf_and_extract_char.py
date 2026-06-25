# pip install easyocr pdf2image
# pip install pytesseract Pillow


from pdf2image import convert_from_path
import easyocr
import numpy as np


'''
1. PDF図面を画像化する(1PDF文書の最初のページに処理を限定)

2. OCR読み取りを実行し、bboxの座標とテキストを取得・表示する
'''

def pdf_to_images(pdf_path, dpi=300, poppler_path=None):
    return convert_from_path(pdf_path, dpi=dpi, poppler_path=poppler_path)


reader = easyocr.Reader(['ja', 'en'])

def ocr_image(image, reader):
    # PIL.Image → NumPy array に変換
    img_np = np.array(image)
    result = reader.readtext(img_np)
    return result


pdf_path = r"C:\Users\GEG03\dev\ocr-read\sample.pdf"
poppler_bin = r"C:\poppler-26.02.0\Library\bin"  # PATH を通したなら不要

# Step1: PDF → 画像化
images = pdf_to_images(pdf_path, dpi=600, poppler_path=poppler_bin)

# Step2: EasyOCR 読み取り
for i, img in enumerate(images):
    ocr_results = ocr_image(img, reader)
    print(f"Page {i + 1} list output:")
    print(ocr_results)    
    print(f"Page {i + 1} OCR Results:")
    for bbox, text, confidence in ocr_results:
        print(f"Text: {text}, Confidence: {confidence}, BBox: {bbox}")

