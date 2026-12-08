"""Original inline vector illustrations for SC. No external resources or device photos."""
from html import escape

def box(x,y,w,h,r=12,fill='url(#sc-metal)',stroke='#78998c',sw=1.5):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'

def path(d,fill='none',stroke='#91b4a3',sw=2):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'

def circle(x,y,r,fill='#b6dfb9',stroke='none'):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}"/>'

def laptop():
    return (
        '<g class="art-main">' + box(94,76,326,211,17,'url(#sc-metal)')+
        box(105,87,304,186,9,'url(#sc-screen)')+
        path('M126 232 186 169 241 205 302 138 389 221','none','#72bfa1',4)+
        path('M127 246 388 246','none','#b5e0bf',1)+
        ''.join(path(f'M{x} 108 v147','none','#b8e4c6',.35) for x in range(128,400,24))+
        circle(257,82,2)+
        path('M94 287 H420 L474 326 Q477 336 462 338 H48 Q34 335 40 326 Z','url(#sc-metal)','#9ebaaa',2)+
        box(202,295,110,18,5,'#668477','#9ebaaa',1)+
        '</g>'
    )

def phone():
    return (
        '<g class="art-main" transform="rotate(-8 250 190)">'+
        box(170,37,165,293,26,'url(#sc-metal)')+
        box(179,46,147,275,20,'url(#sc-screen)')+
        path('M185 237 Q238 151 320 100 V292 H185Z','#3e806b','none')+
        path('M184 266 Q268 156 322 168 V304 H184Z','#92cbb0','none')+
        box(230,57,45,8,4,'#142b25','none')+
        box(235,307,35,3,1,'#b7d4c4','none')+
        '</g><g class="art-float" transform="rotate(12 365 200)">'+
        box(330,113,85,160,11,'#6f9f8a','#c2dfca')+
        box(343,131,59,107,6,'#2c5549','#a5c5b4')+
        path('M356 162 h32 M356 174 h32 M356 186 h22','none','#bce5c8',2)+
        circle(372,251,7,'#d6ebd4')+'</g>'
    )

def printer():
    return (
        '<g class="art-main">'+
        path('M126 123 155 70 H367 L404 123Z','url(#sc-metal)','#78998c')+
        box(165,37,192,102,5,'#eaf0e7','#b7ccbc')+
        path('M188 58 H333 M188 72 H314 M188 86 H326','none','#82a396',2)+
        box(94,119,336,187,24,'url(#sc-metal)')+
        box(112,139,300,47,12,'#28463c','#5e8172')+
        box(130,150,100,22,5,'#9bd6b2','none')+
        circle(381,162,7,'#9ee1af')+
        box(133,207,258,67,9,'#1a352e','#82a294')+
        '<g class="art-paper">'+
        path('M161 227 H363 L394 329 H130 Z','#eff3ed','#b5c9ba')+
        path('M171 250 H353 M164 265 H360 M158 280 H347 M151 295 H371','none','#83a99a',2)+
        '</g></g>'
    )

def cartridge():
    return (
        '<g class="art-main" transform="rotate(-10 260 190)">'+
        box(91,130,336,114,25,'url(#sc-metal)')+
        box(108,116,302,35,12,'#243a34','#95b2a3')+
        box(121,153,268,52,13,'#39574b','#97b5a4')+
        box(149,163,212,32,9,'#1b352d','#799f8e')+
        box(106,209,306,27,13,'#579c82','#afd0b8')+
        path('M126 222 H391','none','#c5ead0',4)+
        box(90,151,24,76,6,'#8da99a','#d3e3d6')+
        box(405,151,25,76,6,'#8da99a','#d3e3d6')+
        circle(102,190,6,'#243a34')+circle(417,190,6,'#243a34')+
        '</g><g class="art-float">'+
        box(319,265,120,50,12,'#213d33','#8cb39e')+
        circle(341,290,6,'#bee2c0')+
        path('M358 284 H419 M358 296 H402','none','#b2cfbf',2)+
        '</g>'
    )

def television():
    return (
        '<g class="art-main">'+box(66,76,388,226,14,'url(#sc-metal)')+
        box(75,85,370,207,8,'url(#sc-screen)')+
        path('M77 249 Q180 52 442 124 V291 H77Z','#315f4e','none')+
        path('M78 271 Q264 99 443 190 V291 H78Z','#6eae91','none')+
        path('M166 303 141 328 M353 303 378 328','none','#acc6b7',8)+
        '</g><g class="art-float">'+
        box(345,225,125,90,11,'#365e4a','#a4c4ae')+
        box(378,247,38,33,4,'#19382d','#a4c4ae')+
        path('M355 243 H378 M355 255 H378 M355 269 H378 M416 252 H454 M416 264 H454 M399 280 V303','none','#c2e4c2',2)+
        '</g>'
    )

def network():
    return (
        '<g class="art-main">'+
        path('M127 150 V72 M393 150 V72','none','#d2e3d4',11)+
        box(91,149,338,102,22,'url(#sc-metal)')+
        box(107,171,306,48,12,'#263f35','#8aa899')+
        ''.join(circle(x,195,4,'#a9e2ac') for x in range(132,218,20))+
        ''.join(box(x,181,25,25,4,'#132e24','#6e9f87') for x in range(267,391,30))+
        path('M199 116 Q260 60 321 116 M219 132 Q260 95 301 132','none','#c1e6c3',3)+
        circle(260,145,5,'#c1e6c3')+'</g>'
    )

DRAWINGS={'computers':laptop,'mobile':phone,'printing':printer,'refills':cartridge,'home':television,'network':network}

def svg_device_visual(kind):
    # Each illustration has its own SVG viewport and unique IDs, including the hero.
    if kind=='hero':
        art='<g transform="translate(-20 -5) scale(.93)">'+laptop()+'</g><g transform="translate(290 106) scale(.52)">'+phone()+'</g>'
    else:
        art=DRAWINGS.get(kind,network)()
    art=art.replace('sc-metal',f'sc-metal-{kind}').replace('sc-screen',f'sc-screen-{kind}')
    defs=f'<defs><linearGradient id="sc-metal-{kind}" x1="0" y1="0" x2=".85" y2="1"><stop stop-color="#c4d9cc"/><stop offset=".5" stop-color="#7f9f90"/><stop offset="1" stop-color="#3f6657"/></linearGradient><linearGradient id="sc-screen-{kind}" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#183b30"/><stop offset="1" stop-color="#0d211a"/></linearGradient></defs>'
    return f'<svg class="device-art" viewBox="0 0 520 380" fill="none" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">{defs}<ellipse cx="260" cy="328" rx="185" ry="23" fill="#071c14" opacity=".25"/><circle class="art-ring" cx="260" cy="190" r="151" stroke="#b7e4c2" stroke-opacity=".22" stroke-dasharray="3 10"/><circle cx="260" cy="190" r="128" stroke="#b7e4c2" stroke-opacity=".13"/>{art}</svg>'


from pathlib import Path

ART_DIR=Path(__file__).parent/'static'/'landing'
ART_NAMES=frozenset(('hero','computers','mobile','printing','refills','home','network','diagnostics','tracking'))

def device_visual(kind):
    if kind not in ART_NAMES:return svg_device_visual(kind)
    if not (ART_DIR/f'{kind}.webp').is_file():
        return svg_device_visual(kind) if kind not in ('diagnostics','tracking') else ''
    width,height=(1440,810) if kind=='hero' else (960,720)
    priority='fetchpriority="high" loading="eager"' if kind=='hero' else 'loading="lazy"'
    return (f'<picture class="landing-picture"><source media="(max-width: 600px)" srcset="/assets/landing/{kind}-small.webp">'
            f'<img class="landing-art" src="/assets/landing/{kind}.webp" width="{width}" height="{height}" {priority} decoding="async" alt=""></picture>')
