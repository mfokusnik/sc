"""Editable starter service catalogue; seed only an empty catalogue on first setup.

Local public price lists consulted 2026-12-05. Estimates, not live market quotes.
Repair work prices exclude parts. Cartridge prices are whole refill service tariffs.
No default commission is imposed.
"""
from sqlalchemy import select
from .models import PriceItem
ROWS=[
('phone','','Диагностика телефона',200,[]),
('pc','','Диагностика компьютера',400,[]),
('laptop','','Диагностика ноутбука',400,[]),
('tablet','','Диагностика планшета',400,[]),
('printer','','Диагностика принтера / МФУ',500,[]),
('pc','','Чистка компьютера от пыли',900,[]),
('pc','','Установка / замена комплектующей',600,[]),
('pc','','Установка ОС и драйверов',2000,[]),
('laptop','','Чистка с заменой термопасты',1200,[]),
('laptop','','Замена матрицы (работа)',1500,[]),
('laptop','','Замена клавиатуры (работа)',1200,[]),
('laptop','','Установка SSD / HDD (работа)',800,[]),
('laptop','','Замена аккумулятора (работа)',700,[]),
('phone','','Замена дисплейного модуля (работа)',1500,[]),
('phone','','Замена стекла (работа, после оценки)',2500,[]),
('phone','','Замена аккумулятора (работа)',1000,[]),
('phone','','Замена разъёма зарядки (работа)',1500,[]),
('tablet','','Замена дисплея (работа)',1800,[]),
('printer','','Профилактика принтера',1200,[]),
('cartridge','HP CE285A','Заправка HP 85A',720,['85A','CE285A']),
('cartridge','Canon 725','Заправка Canon 725',720,['725','3484B002']),
('cartridge','Canon 703','Заправка Canon 703',750,['703','7616A005']),
('cartridge','Brother TN-1075','Заправка Brother TN-1075',720,['TN1075','TN-1075']),
('cartridge','Brother TN-2375','Заправка Brother TN-2375',990,['TN2375','TN-2375']),
('cartridge','HP CF218A','Заправка HP 18A',910,['18A','CF218A']),
('cartridge','HP CF230A','Заправка HP 30A',780,['30A','CF230A']),
('cartridge','Samsung MLT-D101S','Заправка Samsung D101S',690,['D101S','MLT-D101S']),
('cartridge','Pantum PC-211','Заправка Pantum PC-211',1120,['PC211','PC-211']),
('cartridge','Kyocera TK-1170','Заправка Kyocera TK-1170',1860,['TK1170','TK-1170']),
]
def seed_prices(db):
    if db.scalar(select(PriceItem.id).limit(1)):return 0
    items=[PriceItem(category=c,model=m,title=t,price=p*100,cost=0,aliases=a,line_kind='labor') for c,m,t,p,a in ROWS]
    db.add_all(items);db.flush()
    from .models import Organization
    o=db.get(Organization,1)
    if o and not o.intake_policy:
        o.intake_policy={p.category:{'diagnosis_price_id':p.id,'diagnosis_conditional':True,'fields':[]} for p in items if p.title.startswith('Диагностика')}
    return len(ROWS)
