"""Short-lived offline barcode decoder; started with a timeout by label_reader."""
import io
import json
import sys

from PIL import Image

def main():
    import zxingcpp
    data=sys.stdin.buffer.read(8*1024*1024+1)
    if len(data)>8*1024*1024:raise ValueError('image too large')
    with Image.open(io.BytesIO(data)) as image:
        if image.width*image.height>1800*1800:raise ValueError('image too large')
        codes=zxingcpp.read_barcodes(image)
        result=[{'format':str(code.format),'value':code.text} for code in codes[:30] if code.valid and len(code.text)<=128]
    print(json.dumps(result,ensure_ascii=True))

if __name__=='__main__':
    main()
