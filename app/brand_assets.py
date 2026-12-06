"""The approved Alfa-M monogram, rendered locally with Pillow.

The source vector is app/static/alfa-m.svg. Keep the proportions and palette in
sync. PNG generation has no external dependencies beyond existing Pillow.
"""
from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw

ALFA_NAME='Альфа-М'
ALFA_INN='5404362809'
ALFA_OGRN='1085404015729'
ALFA_BG='#282d36'
ALFA_ACCENT='#ff9d32'

@lru_cache(maxsize=1)
def alfa_icon():
    # Supersample to preserve crisp edges even at favicon sizes.
    scale=4
    image=Image.new('RGBA',(256*scale,256*scale))
    draw=ImageDraw.Draw(image)
    def coords(points):return [(round(x*scale),round(y*scale)) for x,y in points]
    draw.rounded_rectangle((0,0,256*scale-1,256*scale-1),radius=58*scale,fill=ALFA_BG)
    def line(points,color,width):
        draw.line(coords(points),fill=color,width=width*scale,joint='curve')
    line([(36,194),(121,30),(206,194)],'#ffffff',24)
    line([(78,115),(163,115)],'#ffffff',24)
    line([(130,194),(187,126),(233,194)],ALFA_ACCENT,21)
    image=image.resize((256,256),Image.Resampling.LANCZOS)
    out=BytesIO();image.save(out,format='PNG');return out.getvalue()

def display_name(org):
    return org.brand_name or org.name
