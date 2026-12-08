"""Render immutable document data for screen and A4 printing.

The QR is an authenticated staff link, never a public customer access token.
This is a rendering of a versioned data snapshot, not an archived signed PDF.
"""
from html import escape
from io import BytesIO
import base64
import qrcode
from .domain import DOC_KINDS, order_number


def render(doc, origin, auto_print=False, layout=None, customer_url=None):
    s = doc.snapshot
    o, c = s['organization'], s['client']
    print_options=s.get('print_options',{})
    doc_title=print_options.get('titles',{}).get(s['kind'],DOC_KINDS[s['kind']])
    if layout and layout.title:doc_title=layout.title
    order_no=s.get('order_number') or f'{s["order_id"]:06d}'
    def e(value):
        return escape(str(value if value is not None else ''))
    def rub(n):
        return f'{n/100:,.2f}'.replace(',', ' ').replace('.', ',') + ' ₽'
    def field(label, value):
        return f'<div class="field"><div class="label">{e(label)}</div><div class="value">{e(value or "—")}</div></div>'
    qr = qrcode.make(f'{origin}/?scan={doc.id}')
    stream = BytesIO()
    qr.save(stream, format='PNG')
    img = base64.b64encode(stream.getvalue()).decode()
    extras=''.join(field(x['label'],x['value']) for x in s.get('extra_fields',[]))
    rows = ''.join(
        f'<tr><td>{e(x["title"])}</td><td class="num">{x["qty"]}</td>'
        f'<td class="num">{rub(x["unit_price"])}</td><td class="num">{rub(x["discount"])}</td>'
        f'<td class="num">{rub(x["total"])}</td></tr>' for x in s['lines']
    )
    warranties = ''
    if s['kind'] == 'completion':
        warranty_rows = ''.join(f'<tr><td>{e(x["title"])}</td><td>{e(x["warranty_months"])} мес.</td><td>{e(x.get("warranty_until") or "—")}</td></tr>' for x in s['lines'] if x.get('warranty_months') is not None)
        if warranty_rows:
            warranties = '<section><h3>Гарантия</h3><table><thead><tr><th>Позиция</th><th>Срок</th><th>До</th></tr></thead><tbody>'+warranty_rows+'</tbody></table></section>'
        if not s.get('payment') and s.get('paid') is True and s.get('paid_total') is not None:
            warranties += f'<p>Оплачено: {rub(s["paid_total"])}</p>'
    pricing = ''
    if s['kind'] != 'intake' or (s.get('intake_kind')=='refill' and s['lines']):
        gross = sum(x['unit_price'] * x['qty'] for x in s['lines'])
        discounts = sum(x['discount'] for x in s['lines'])
        pricing = f'''<section><h3>Работы и материалы</h3>
        <table><thead><tr><th>Наименование</th><th class="num">Кол.</th><th class="num">Цена</th><th class="num">Скидка</th><th class="num">Сумма</th></tr></thead><tbody>{rows}</tbody></table>
        <div class="totals"><div><span>Стоимость позиций</span><b>{rub(gross)}</b></div><div><span>Скидки</span><b>{rub(discounts)}</b></div><div class="grand"><span>Итого</span><strong>{rub(s['total'])}</strong></div></div></section>'''
    payment=s.get('payment')
    if payment and payment.get('received'):
        pricing+=f'<p>Получено: {rub(payment["received"])}</p>'
        if payment.get('remaining') is not None:pricing+=f'<p>Остаток к оплате: {rub(payment["remaining"])}</p>'
        if payment.get('overpayment'):pricing+=f'<p>Переплата: {rub(payment["overpayment"])}</p>'
    diag = f'Диагностика: {rub(s["diagnosis_fee"])}.' + (' При последующем ремонте — бесплатно.' if s['diagnosis_conditional'] else '')
    if s.get('intake_kind')=='refill':
        diag = 'Заправка картриджа' + (' · Стоимость согласована при приёме.' if s['lines'] else ' · Стоимость уточняется.')
    diagnosis = f'<section><h3>Заключение диагностики</h3><p class="value">{e(s["diagnosis"])}</p></section>' if s['diagnosis'] else ''
    terms = f'<section><h3>Условия обслуживания</h3><p class="value small">{e(o["terms"])}</p></section>' if o['terms'] else ''
    return_ref = f'<div class="muted">Повторное обращение по заявке №{int(s["return_order_id"]):06d}</div>' if s.get('return_order_id') else ''
    auto = '<script>window.addEventListener("load", () => window.print());</script>' if auto_print else ''
    paper_name=layout.paper+' '+('альбомный' if layout.orientation=='landscape' else 'книжный') if layout else 'A4'
    field_html=f'''{field('Клиент',c['name'])}{field('Телефон',c['phone'])}{field('Оборудование',s['device'])}{field('Категория',s['category'])}{field('Серийный номер / IMEI',s['serial_number']) if s.get('serial_number') and print_options.get('show_serial',True) else ''}<div class="wide">{field('Заявленная неисправность',s['issue'])}</div>{field('Комплектация',s['kit']) if print_options.get('show_kit',True) else ''}{field('Внешнее состояние',s['condition']) if print_options.get('show_condition',True) else ''}{extras}'''
    customer=''
    if customer_url and s['kind']=='intake':
        qr_customer=qrcode.make(customer_url)
        output=BytesIO();qr_customer.save(output,format='PNG')
        image=base64.b64encode(output.getvalue()).decode()
        customer=f'<div style="display:flex;gap:10px;align-items:center;margin:12px 0;padding:8px;border:1px solid #ccc;border-radius:5px;break-inside:avoid"><img alt="QR проверки ремонта" style="width:20mm;height:20mm" src="data:image/png;base64,{image}"><div style="min-width:0;overflow-wrap:anywhere"><strong>Проверить статус ремонта</strong><div class="small">{e(customer_url)}</div><div class="muted">Откройте ссылку или QR и введите телефон из заявки.</div></div></div>'
    heading=f'<h2>{e(doc_title)} №{e(order_no)}</h2>'
    layout_css=''
    blocks={k:[] for k in ('top','after-fields','after-cost','before-signatures','bottom')}
    if layout:
        from .print_layouts import FIELDS
        values={'client':c['name'],'phone':c['phone'],'device':s['device'],'category':s['category'],'serial':s.get('serial_number',''),'issue':s['issue'],'kit':s['kit'],'condition':s['condition']}
        parts=[]
        for f in layout.fields:
            if not f.visible:continue
            if f.key=='serial' and not values['serial']:continue
            content=extras if f.key=='extras' else field(f.label or FIELDS[f.key],values[f.key])
            wide=' wide' if f.wide else ''
            if content:parts.append(f'<div class="layout-field{wide}" style="font-size:{f.size}pt">{content}</div>')
        field_html=''.join(parts)
        for b in getattr(layout,'blocks',[]):
            if not b.title.strip() and not b.text.strip():continue
            title=f'<div class="custom-block-title">{e(b.title)}</div>' if b.title.strip() else ''
            style=f'text-align:{b.align};font-size:{b.size}pt;font-weight:{700 if b.bold else 400}'
            cls='custom-block boxed' if b.border else 'custom-block'
            blocks[b.position].append(f'<div class="{cls}" style="{style}">{title}<div class="custom-block-text">{e(b.text)}</div></div>')
        heading=f'<h2 class="layout-title">{e(doc_title)}</h2><div class="layout-number">№{e(order_no)}</div>'
        width,height=(210,297) if layout.paper=='A4' else (148,210)
        if layout.orientation=='landscape':width,height=height,width
        gap=5 if layout.compact else 10
        qr_style='display:none' if not layout.show_qr else 'flex:0 0 22mm'
        layout_css=f'''@page{{size:{layout.paper} {layout.orientation};margin:{layout.margin}mm}}
        .paper{{width:min({width}mm,calc(100% - 24px));min-height:{height}mm;padding:{layout.margin}mm;font-size:{layout.font}pt;line-height:1.35}}
        .paper .layout-title{{font-size:{layout.title_size}pt;margin-bottom:3px}}.layout-number{{font-size:{layout.number_size}pt;font-weight:750;line-height:1.15;overflow-wrap:anywhere;margin-bottom:5px}}
        .paper .org h1{{font-size:{layout.title_size}pt}}.paper .fields{{grid-template-columns:repeat({layout.columns},minmax(0,1fr));gap:{gap}px 12px}}
        .layout-field{{min-width:0;break-inside:avoid}}.layout-field .label{{font-size:0.8em}}.paper .qr{{{qr_style}}}.paper .qr img{{width:22mm;height:22mm}}
        .paper section{{margin-top:{gap+4}px}}.paper h3{{margin-bottom:{gap}px}}.paper table{{font-size:{max(8,layout.font-1)}pt;table-layout:fixed}}.paper .num{{white-space:normal;overflow-wrap:anywhere}}.paper .small{{font-size:{max(8,layout.font-1)}pt}}.paper .signatures{{margin-top:{gap+12}px}}
        .custom-block{{margin:8px 0;overflow-wrap:anywhere}}.custom-block.boxed{{border:1px solid #9ca5a0;padding:8px}}.custom-block-title{{font-weight:700;margin-bottom:4px;white-space:pre-wrap;break-after:avoid}}.custom-block-text{{white-space:pre-wrap}}\n        @media print{{.paper{{width:auto;min-height:0;padding:0;margin:0;font-size:{layout.font}pt}}.paper .fields{{grid-template-columns:repeat({layout.columns},minmax(0,1fr))}}}}
        @media screen and (max-width:600px){{.paper{{padding:12px;min-height:0}}.paper .fields{{grid-template-columns:1fr}}}}'''
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(doc_title)} №{e(order_no)}</title><style>
    *{{box-sizing:border-box}}body{{font:14px/1.45 Arial,sans-serif;color:#202321;background:#edf0ee;margin:0}}.screenbar{{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 24px;background:#fff;border-bottom:1px solid #dce4df;position:sticky;top:0;z-index:1}}.screenbar button{{font:inherit;font-weight:600;background:#176c56;color:white;border:0;padding:10px 18px;border-radius:6px;cursor:pointer}}.paper{{width:min(794px,calc(100% - 32px));margin:28px auto;padding:48px 50px;background:#fff;box-shadow:0 3px 24px #13251b16;min-height:900px}}.org{{display:flex;justify-content:space-between;gap:14px;align-items:flex-start;border-bottom:2px solid #242a26;padding-bottom:18px}}.org h1{{font-size:22px;line-height:1.2;margin:0 0 8px;overflow-wrap:anywhere}}.org-info{{font-size:11px;line-height:1.5;color:#555;white-space:pre-wrap;overflow-wrap:anywhere}}.qr{{text-align:center;flex:0 0 90px}}.qr img{{display:block;width:90px;height:90px}}.qr span{{font-size:9px;color:#555}}.doc-heading{{margin:22px 0 20px}}h2{{font-size:25px;line-height:1.25;letter-spacing:-.02em;margin:0 0 7px}}.muted{{color:#555;font-size:12px}}section{{margin-top:20px}}h3{{font-size:12px;letter-spacing:.055em;text-transform:uppercase;margin:0 0 12px;border-bottom:1px solid #c8cfca;padding-bottom:7px}}.fields{{display:grid;grid-template-columns:1fr 1fr;gap:12px 20px}}.field{{min-width:0}}.label{{font-size:11px;color:#555;margin-bottom:3px}}.value{{white-space:pre-wrap;overflow-wrap:anywhere;margin:0}}.wide{{grid-column:1/-1}}.diagnosis{{border:1px solid #c8cfca;padding:11px 13px;margin-top:14px;border-radius:4px;font-size:13px}}.small{{font-size:12px}}table{{width:100%;border-collapse:collapse;font-size:12px}}th,td{{padding:8px 6px;border-bottom:1px solid #d4d8d5;text-align:left;overflow-wrap:anywhere}}th{{background:#f2f4f2;font-size:11px}}.num{{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}}.totals{{width:min(100%,300px);margin:12px 0 0 auto;font-size:12px}}.totals>div{{display:flex;justify-content:space-between;gap:8px;padding:4px 0}}.totals .grand{{border-top:1px solid #444;padding:8px 0;font-size:15px}}.signatures{{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin-top:32px;break-inside:avoid}}.signline{{height:26px;border-bottom:1px solid #444;margin-bottom:5px}}.footer{{margin-top:26px;padding-top:8px;border-top:1px solid #ddd;font-size:9px;overflow-wrap:anywhere;color:#555}}@page{{size:A4;margin:15mm}}@media print{{body{{background:white}}.screenbar{{display:none}}.paper{{width:auto;min-height:0;margin:0;padding:0;box-shadow:none;font-size:13px;line-height:1.35}}.org{{padding-bottom:10px}}.qr img{{width:76px;height:76px;margin:auto}}.doc-heading{{margin:13px 0}}h2{{font-size:21px}}section{{margin-top:13px}}h3{{break-after:avoid;margin-bottom:8px;padding-bottom:5px}}.fields{{gap:8px 16px}}.diagnosis{{margin-top:9px;padding:7px 10px}}th,td{{padding:5px 5px}}.totals{{margin-top:8px}}.totals>div{{padding:2px 0}}.signatures{{margin-top:20px}}.footer{{margin-top:15px}}tr,.field,.diagnosis,.totals,.signatures{{break-inside:avoid}}thead{{display:table-header-group}}}}@media screen and (max-width:600px){{.paper{{margin:12px auto;padding:22px 18px;min-height:0}}.screenbar{{padding:10px 14px}}.fields{{grid-template-columns:1fr}}h2{{font-size:20px}}th,td{{padding:5px 3px;font-size:10px}}.num{{white-space:normal}}.org h1{{font-size:18px}}}}
    {layout_css}</style></head><body><header class="screenbar"><div><b>{'Образец бланка' if doc.id==0 else 'Документ #'+str(doc.id)}</b><div class="muted">Версия {s['revision']} · {paper_name}</div></div><button onclick="window.print()">Печать / Ctrl+P</button></header><main class="paper">
    <div class="org"><div><h1>{e(o['name'])}</h1><div class="org-info">ИНН {e(o['inn'])} · ОГРН {e(o['ogrn'])}<br>{e(o['address'])}<br>{e(o['phone'])}</div></div><div class="qr"><img alt="QR для сотрудника" src="data:image/png;base64,{img}"><span>Скан для сотрудника</span></div></div>
    <div class="doc-heading">{heading}<div class="muted">Дата {e(s.get('local_date') or s['issued_at'][:10])} · Версия {s['revision']}</div>{return_ref}</div>{customer}
    {''.join(blocks['top'])}<section><h3>Клиент и оборудование</h3><div class="fields">{field_html}</div><div class="diagnosis">{e(diag)}</div></section>
    {''.join(blocks['after-fields'])}{diagnosis}{pricing}{warranties}{''.join(blocks['after-cost'])}{terms}{''.join(blocks['before-signatures'])}<div class="signatures"><div><div class="signline"></div><div class="muted">Сотрудник: {e(s['employee'])}</div></div><div><div class="signline"></div><div class="muted">Клиент: {e(c['name'])}</div></div></div>{''.join(blocks['bottom'])}<div class="footer">{"Образец · не является оформленным документом" if doc.id==0 else "ID документа "+str(doc.id)+" · SHA-256 снимка данных: "+e(doc.digest)}</div></main>{auto}</body></html>'''

def render_label(order, origin, auto_print=False, printing=None):
    """Internal equipment label: no customer details or credentials."""
    printing=printing or {}
    width=max(40,min(105,int(printing.get('label_width_mm',58))))
    height=max(25,min(100,int(printing.get('label_height_mm',40))))
    qr_size=max(16,min(24,height-5,width//2-3))
    number=escape(order_number(order))
    device=escape(order.device[:90])
    qr=qrcode.make(f'{origin}/?order={order.id}')
    stream=BytesIO()
    qr.save(stream,format='PNG')
    img=base64.b64encode(stream.getvalue()).decode()
    auto='<script>window.addEventListener("load",()=>window.print())</script>' if auto_print else ''
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Этикетка №{number}</title><style>
    *{{box-sizing:border-box}}body{{font:14px Arial,sans-serif;margin:16px;color:#111;background:white}}.label{{width:{width}mm;height:{height}mm;padding:2mm;border:1px solid #222;display:flex;align-items:center;gap:2mm}}.info{{flex:1;min-width:0;overflow:hidden}}.number{{font-size:14px;font-weight:bold;overflow-wrap:anywhere}}.device{{font-size:11px;margin-top:2mm;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}}img{{width:{qr_size}mm;height:{qr_size}mm;flex:none}}button{{margin:12px 0;padding:10px 18px}}@page{{size:{width}mm {height}mm;margin:0}}@media print{{body{{margin:0}}button{{display:none}}.label{{border:0}}}}
    </style></head><body><div class="label"><div class="info"><div class="number">№{number}</div><div class="device">{device}</div></div><img alt="QR заявки" src="data:image/png;base64,{img}"></div><button onclick="window.print()">Печать этикетки</button>{auto}</body></html>'''
