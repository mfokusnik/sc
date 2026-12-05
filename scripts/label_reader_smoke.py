"""Exercise actual OCR and barcode runtime using synthetic labels, no client data."""
import io
import qrcode
from PIL import Image,ImageDraw,ImageFont
from app.label_reader import prepare_image,recognize

def png(image):
    b=io.BytesIO()
    image.save(b,format='PNG')
    return b.getvalue()

def main():
    qr=qrcode.make('SC-TEST-12345').convert('RGB')
    result=recognize(prepare_image(png(qr)))
    assert any(c['value']=='SC-TEST-12345' for c in result['codes']),result
    image=Image.new('RGB',(1000,300),'white')
    draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',52)
    draw.text((30,30),'Model: LaserJet M404',font=font,fill='black')
    draw.text((30,130),'S/N: ABC12345',font=font,fill='black')
    result=recognize(prepare_image(png(image)))
    assert 'LaserJet M404' in result['models'],result
    assert 'ABC12345' in result['serials'],result
    print('PASS: offline OCR and QR recognition')

if __name__=='__main__':
    main()
