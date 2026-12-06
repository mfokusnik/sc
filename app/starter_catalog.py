"""Compact, public reference vocabulary, independent of historical orders.

Curated equipment names from the legacy aggregate (SC_перенос), plus general
service vocabulary. These are suggestions, NOT stock, compatibility claims,
confirmed diagnostics or tariffs. No customer text, serials or personal data.
"""
from .cartridge_models import exact_model_key

ADDITIONAL_CATEGORIES=["tv","navigation","monitor","console","audio","network","ups"]

MODELS = {
    'pc': (
        'Системный блок', 'Моноблок', 'Мини-ПК',
        'Lenovo 90H0',
    ),
    'laptop': (
        'Lenovo B590', 'Lenovo B50-30', 'Lenovo G500', 'Lenovo G570', 'Lenovo G580',
        'ASUS X553M', 'ASUS K53S', 'ASUS X550L', 'Acer Aspire 3820T',
        'Acer Aspire E1-571G', 'DNS A15FD', 'DNS A17FD', 'Packard Bell Q5WTC',
        'Lenovo G50-45',
    ),
    'phone': (
        'Samsung Galaxy A12', 'Xiaomi Redmi 9A', 'Xiaomi Redmi 9T',
        'Honor 10 Lite', 'Honor 10i', 'Honor 8A', 'Huawei Y5 Lite',
        'realme Note 50', 'Apple iPhone 11', 'Apple iPhone 6', 'Apple iPhone 5s',
    ),
    'tablet': (
        'RoverPad Sky Glory S7', 'Lenovo TB-X306X', 'Samsung SM-T295',
        'Samsung SM-T285', 'Huawei AGS-L09', 'RoverPad Pro Q10 LTE',
        'Lenovo B8000-H', 'Irbis TZ172', 'Digma Optima 1507',
        'Lenovo Yoga YT3-X50M', 'Irbis TZ725',
    ),
    'printer': (
        'Kyocera FS-1040', 'Canon LBP2900', 'HP Ink Tank 315',
        'HP LaserJet M1132', 'HP LaserJet M1005', 'Brother DCP-1510R',
        'Pantum P2207', 'Pantum M6500W', 'HP LaserJet P2055',
        'Canon LBP6000', 'Canon PIXMA G2415', 'Canon PIXMA G2411',
        'Kyocera ECOSYS M2540',
    ),
    'other': ('Монитор', 'Источник бесперебойного питания', 'Блок питания', 'Роутер',
              'Монитор DNS V2756', 'ViewSonic VA2216W-4', 'Samsung T27A750'),
}
MODELS.update({"tv":["Телевизор Samsung","Телевизор LG","Телевизор Sony","Телевизор Haier","Телевизор Philips"],"navigation":["Garmin nüvi","Navitel","Prestigio GeoVision","Prology iMap","Видеорегистратор Xiaomi 70mai"],"monitor":["Монитор Samsung","Монитор LG","Монитор AOC","Монитор BenQ","ViewSonic VA2216W-4","DNS V2756"],"console":["Sony PlayStation 4","Sony PlayStation 5","Xbox One","Xbox Series X","Nintendo Switch","DualSense"],"audio":["JBL Charge","JBL Flip","Sony WH-1000XM","Edifier","Sven"],"network":["TP-Link Archer","Keenetic","MikroTik hAP","ASUS RT","D-Link DIR"],"ups":["APC Back-UPS","Ippon Back Power Pro","Powercom","CyberPower","Eaton"]})
# Explicit codes, never an alias between toner and drum or different capacities.
# TN-1075, TN-1095, TN-2080: old positive entries (2022–23) are insufficient
# evidence for a current tariff. TN-2335 appears in the repairs export.
# DR-1075 / DR-2275 are drum units, intentionally excluded from refill auto-pricing.
UNPRICED_CARTRIDGES = (
    ('Brother TN-1075', ('TN1075', 'TN 1075')),
    ('Brother TN-1095', ('TN1095', 'TN 1095')),
    ('Brother TN-2080', ('TN2080', 'TN 2080')),
    ('Brother TN-2090', ('TN2090', 'TN 2090')),
    ('Brother TN-2035', ('TN2035',)),
    ('Brother TN-2075', ('TN2075',)),
    ('Brother TN-2335', ('TN2335', 'TN 2335')),
    ('Brother TN-1045', ('TN1045',)),
    ('Brother TN-2375', ('TN2375',)),
    ('Brother TN-2410', ('TN2410',)),
    ('Brother TN-2420', ('TN2420',)),
    ('Brother DR-1075', ('DR1075', 'DR 1075', 'N-DR-1075')),
    ('Brother DR-2275', ('DR2275',)),
    ('Canon 052', ('CRG-052', '052A')),
    ('Canon 052H', ('CRG-052H',)),
    ('Canon 047', ('CRG-047',)),
    ('Canon 051', ('CRG-051',)),
    ('Canon 051H', ('CRG-051H',)),
    ('Canon 057', ('CRG-057',)),
    ('Canon 057H', ('CRG-057H',)),
    ('HP CF217A', ('HP 17A', '17A', 'CF217A')),
    ('HP CF219A', ('HP 19A', '19A', 'CF219A')),  # drum
    ('HP CF226A', ('HP 26A', '26A', 'CF226A')),
    ('HP CF226X', ('HP 26X', '26X', 'CF226X')),
    ('HP CF259A', ('HP 59A', '59A', 'CF259A')),
    ('HP CF280A', ('HP 80A', '80A', 'CF280A')),
    ('HP CF280X', ('HP 80X', '80X', 'CF280X')),
    ('HP CF230X', ('HP 30X', '30X', 'CF230X')),
    ('HP CF232A', ('HP 32A', '32A', 'CF232A')),  # drum
    ('Samsung MLT-D105S', ('D105S',)),
    ('Samsung MLT-D105L', ('D105L',)),
    ('Samsung MLT-D103S', ('D103S',)),
    ('Samsung MLT-D103L', ('D103L',)),
    ('Samsung MLT-D116L', ('D116L',)),
    ('Kyocera TK-1130', ('TK1130',)),
    ('Kyocera TK-1140', ('TK1140',)),
    ('Kyocera TK-1150', ('TK1150',)),
    ('Kyocera TK-1160', ('TK1160',)),
    ('Kyocera TK-5240K', ('TK5240K',)),
    ('Kyocera TK-5240C', ('TK5240C',)),
    ('Kyocera TK-5240M', ('TK5240M',)),
    ('Kyocera TK-5240Y', ('TK5240Y',)),
    ('Xerox 106R01378', ('106R01378', 'Xerox 3100')),
    ('Xerox 013R00625', ('013R00625', 'Xerox 3119')),
    ('Xerox 108R00908', ('108R00908', 'Xerox 3140')),
    ('Xerox 108R00909', ('108R00909', 'Xerox 3140')),
    ('Xerox 106R01485', ('106R01485',)),
)
# General names only; each value has optional search synonyms. These never
# enter an estimate automatically and carry no price or stock indication.
WORKS = {
 'pc': (
  ('Чистка от пыли','профилактика продувка'),('Замена термопасты','термоинтерфейс'),
  ('Установка операционной системы','ос windows виндовс'),('Установка драйверов','драйвер'),
  ('Замена накопителя','ssd hdd диск'),('Перенос данных','копирование клонирование'),
  ('Замена блока питания','бп'),('Замена оперативной памяти','озу ram'),
  ('Замена вентилятора','кулер'),('Замена материнской платы','плата'),
  ('Диагностика нестабильной работы','зависание выключение'),('Настройка сети','wifi wi-fi интернет'),
 ),
 'laptop': (
  ('Замена дисплея (матрицы)','экран дисплей матрица'),
  ('Замена аккумулятора','батарея акб'),('Замена клавиатуры','клава'),
  ('Ремонт петель','шарнир корпус'),('Замена разъёма питания','зарядка разъем'),
  ('Замена вентилятора','кулер'),('Замена термопасты','термоинтерфейс'),
  ('Замена накопителя','ssd hdd диск'),('Замена оперативной памяти','озу ram'),
  ('Установка операционной системы','ос windows виндовс'),
  ('Восстановление BIOS','биос прошивка'),('Чистка после попадания жидкости','залитие вода'),
  ('Перенос данных','копирование клонирование'),
 ),
 'phone': (
  ('Замена дисплея','экран дисплей модуль сенсор тачскрин'),
  ('Замена аккумулятора','батарея акб'),('Замена задней крышки','стекло корпус'),
  ('Замена нижней платы','зарядка плата usb'),('Замена камеры','фото'),
  ('Замена динамика','звук'),('Замена микрофона','звук'),
  ('Замена кнопки включения','питание'),('Замена шлейфа','flex'),
  ('Чистка после попадания жидкости','залитие вода'),
  ('Установка защитного стекла','пленка'),
 ),
 'tablet': (
  ('Замена дисплея','экран матрица модуль'),('Замена сенсорного стекла','тачскрин сенсор'),
  ('Замена аккумулятора','акб батарея'),('Замена разъёма питания','зарядка usb'),
  ('Перепрошивка','ос программное обеспечение'),('Чистка после попадания жидкости','залитие'),
  ('Замена динамика','звук'),('Замена кнопки включения','кнопка питание'),
 ),
 'printer': (
  ('Замена ролика захвата бумаги','подача бумага ролики'),
  ('Замена термоплёнки','термопленка печка фьюзер'),
  ('Ремонт узла закрепления','печка фьюзер'),('Ремонт тракта подачи бумаги','захват замятие'),
  ('Замена тормозной площадки','сепаратор подача'),
  ('Промывка системы подачи чернил','снпч прочистка'),('Замена абсорбера','памперс'),
  ('Настройка подключения принтера','сеть usb wifi драйвер'),
 ),
 'cartridge': (
  ('Заправка картриджа','тонер заправить'),('Замена фотобарабана','drum барабан'),
  ('Замена ракеля','лезвие'),('Замена чипа','chip'),
  ('Восстановление картриджа','ремонт восстановить'),('Проверка качества печати','тест'),
 ),
 'other': (
  ('Замена блока питания','бп'),('Замена разъёма питания','зарядка разъем'),
  ('Чистка от пыли','профилактика'),('Замена вентилятора','кулер'),
  ('Восстановление после попадания жидкости','залитие'),('Ремонт корпуса','крепление'),
 ),
}
PARTS = {
 'pc': (
  ('SSD SATA','накопитель диск'),('SSD M.2 NVMe','накопитель диск'),
  ('Жёсткий диск HDD','накопитель диск'),('Оперативная память DIMM','озу ram'),
  ('Блок питания ATX','бп'),('Вентилятор корпуса','кулер'),
  ('Термопаста','термоинтерфейс'),('Батарейка CR2032','bios cmos'),
 ),
 'laptop': (
  ('Матрица ноутбука','дисплей экран'),('Шлейф матрицы','дисплей экран'),
  ('Аккумулятор ноутбука','акб батарея'),('Клавиатура','кнопки'),
  ('Вентилятор ноутбука','кулер'),('Разъём питания','зарядка разъем'),
  ('Блок питания ноутбука','адаптер зарядка'),('Петли крышки','шарнир'),
  ('SSD M.2 NVMe','накопитель диск'),('Оперативная память SO-DIMM','озу ram'),
  ('Термопаста','термоинтерфейс'),
 ),
 'phone': (
  ('Дисплейный модуль','экран дисплей сенсор'),('Аккумулятор','акб батарея'),
  ('Нижняя плата','разъем зарядка'),('Разъём USB Type-C','usb-c зарядка'),
  ('Разъём Micro-USB','micro usb зарядка'),('Задняя крышка','стекло корпус'),
  ('Шлейф кнопок','гибкая плата'),('Динамик','звук'),('Камера','фото'),
 ),
 'tablet': (
  ('Дисплейный модуль','экран матрица'),('Сенсорное стекло','тачскрин сенсор'),
  ('Аккумулятор','акб батарея'),('Разъём зарядки','usb питание разъем'),
  ('Шлейф','flex'),('Динамик','звук'),
 ),
 'printer': (
  ('Ролик захвата бумаги','подача'),('Тормозная площадка','сепаратор'),
  ('Термоплёнка','печка фьюзер термопленка'),('Прижимной вал','печка'),
  ('Узел закрепления','фьюзер печка'),('Печатающая головка','пг'),
  ('Абсорбер отработанных чернил','памперс'),('Датчик бумаги','флажок'),
 ),
 'cartridge': (
  ('Тонер','порошок'),('Фотобарабан','drum барабан'),('Ракель','лезвие'),
  ('Дозирующее лезвие','дозатор'),('Чип картриджа','chip'),
  ('Вал первичного заряда','pcr коротрон'),('Магнитный вал','вал'),
 ),
 'other': (
  ('Блок питания','бп'),('Разъём питания','зарядка'),('Вентилятор','кулер'),
  ('Кабель питания','шнур'),
 ),
}
WORKS.update({"tv":[["Ремонт блока питания","питание"],["Замена LED-подсветки","подсветка светодиоды"],["Ремонт основной платы","main board"],["Замена разъёма HDMI","hdmi"]],"navigation":[["Замена аккумулятора","акб батарея"],["Ремонт разъёма питания","зарядка usb"],["Замена сенсорного стекла","сенсор экран"],["Восстановление программного обеспечения","прошивка"]],"monitor":[["Ремонт блока питания","питание"],["Замена подсветки","led"],["Ремонт платы управления","плата"],["Замена разъёма","hdmi displayport"]],"console":[["Чистка системы охлаждения","пыль перегрев"],["Замена разъёма HDMI","изображение"],["Ремонт геймпада","стики кнопки"],["Замена вентилятора","кулер"]],"audio":[["Ремонт питания","блок питания"],["Замена динамика","звук"],["Замена аккумулятора","батарея"],["Ремонт разъёма","зарядка"]],"network":[["Ремонт питания","блок питания"],["Восстановление прошивки","прошивка"],["Ремонт сетевого разъёма","lan ethernet"],["Настройка сети","wifi"]],"ups":[["Замена аккумулятора ИБП","акб батарея"],["Ремонт зарядной цепи","зарядка"],["Ремонт блока питания","питание"],["Проверка под нагрузкой","тест"]]})
PARTS.update({"tv":[["Комплект LED-подсветки","светодиоды"],["Блок питания телевизора","питание"],["Основная плата телевизора","main board"],["Пульт ДУ","пульт"]],"navigation":[["Аккумулятор навигатора","акб"],["Сенсорное стекло","тачскрин"],["Разъём питания","usb"],["GPS-антенна","спутники"]],"monitor":[["Блок питания монитора","питание"],["Матрица монитора","дисплей"],["LED-подсветка","светодиоды"],["Плата управления","плата"]],"console":[["Вентилятор консоли","кулер"],["Разъём HDMI","изображение"],["Модуль стика","геймпад"],["Блок питания консоли","питание"]],"audio":[["Динамик","звук"],["Аккумулятор","акб"],["Разъём зарядки","usb"],["Блок питания","питание"]],"network":[["Блок питания роутера","адаптер"],["Разъём RJ45","lan ethernet"],["Антенна Wi-Fi","wifi"],["Разъём питания","питание"]],"ups":[["Аккумулятор ИБП","акб"],["Предохранитель","питание"],["Вентилятор","кулер"],["Реле","переключение"]]})
def normalize(value):
    return ' '.join(value.casefold().replace('ё','е').split())

def reference_models(category):
    return list(v for v,_ in UNPRICED_CARTRIDGES) if category=='cartridge' else list(MODELS.get(category,()))

def model_suggestions(category,query,configured=None):
    words=normalize(query).split()
    prefixes={'laptop':{'ноутбук','ноутбуки'},'phone':{'телефон','смартфон'},'tablet':{'планшет'},'printer':{'принтер'}}
    words=[w for w in words if w not in prefixes.get(category,set())]
    matches=[v for v in (reference_models(category) if configured is None else configured) if all(w in normalize(v) for w in words)]
    return [{'value':v,'uses':0} for v in matches[:8]]

def cartridge_suggestions(query,configured=None):
    q=exact_model_key(query)
    matches=[]
    aliases_by_model=dict(UNPRICED_CARTRIDGES)
    for model in reference_models('cartridge') if configured is None else configured:
        aliases=aliases_by_model.get(model,())
        keys=[exact_model_key(x) for x in (model,*aliases)]
        if any(q in k for k in keys):
            matches.append((q not in keys,model))
    return [{'value':model,'uses':0} for _,model in sorted(matches)[:8]]

def item_templates(category,kind,query,exclude=()):
    words=normalize(query).split()[:10]
    known={normalize(x) for x in exclude}
    result=[]
    for i,(title,aliases) in enumerate((WORKS if kind=='line' else PARTS).get(category,())):
        if normalize(title) in known:continue
        if all(w in normalize(title+' '+aliases) for w in words):
            result.append({'id':i+1,'source':'starter_work' if kind=='line' else 'starter_part',
                           'title':title,'model':'','line_kind':'labor' if kind=='line' else 'part'})
    return result[:12]

# These types and intake presets are installed only on first setup. They use
# the existing organization editor, not a new hard-coded administration module.
TYPES = {
 'pc': [('desktop','Системный блок'),('all-in-one','Моноблок'),('mini-pc','Мини-ПК')],
 'laptop': [('notebook','Ноутбук'),('ultrabook','Ультрабук'),('convertible','Ноутбук-трансформер')],
 'phone': [('smartphone','Смартфон'),('feature-phone','Кнопочный телефон')],
 'tablet': [('tablet','Планшет')],
 'printer': [('laser','Лазерный принтер'),('laser-mfp','Лазерное МФУ'),('inkjet','Струйный принтер'),('inkjet-mfp','Струйное МФУ'),('thermal','Термопринтер')],
 'cartridge': [('mono-toner','Монохромный тонер-картридж'),('color-toner','Цветной тонер-картридж'),('drum','Фотобарабан / драм-юнит'),('ink','Струйный картридж'),('other','Другой расходник')],
 'other': [('monitor','Монитор'),('ups','ИБП'),('power-supply','Блок питания'),('network','Сетевое оборудование'),('other','Прочая техника')],
}
PRESETS = {
 'pc': [('power','Не включается','Не включается'),('clean','Профилактика','Чистка от пыли'),('boot','Проблема загрузки','Не загружается система')],
 'laptop': [('display','Повреждение экрана','Разбит экран'),('charge','Проблема зарядки','Не заряжается'),('clean','Профилактика','Чистка от пыли'),('liquid','Попадание жидкости','После попадания жидкости')],
 'phone': [('display','Повреждение экрана','Разбит экран'),('charge','Проблема зарядки','Не заряжается'),('battery','Быстрый разряд','Быстро разряжается'),('liquid','Попадание жидкости','После попадания жидкости')],
 'tablet': [('display','Повреждение экрана','Разбит экран'),('charge','Проблема зарядки','Не заряжается')],
 'printer': [('paper','Подача бумаги','Заминает бумагу'),('print','Дефекты печати','Полосы при печати'),('maintenance','Профилактика','Профилактика механизма')],
 'cartridge': [('refill','Заправка','Заправка'),('restore','Восстановление','Восстановление картриджа'),('quality','Проверка печати','Проверка качества печати')],
 'other': [('power','Нет питания','Не включается'),('unstable','Нестабильная работа','Работает нестабильно')],
}
TYPES.update({"tv":[["led","LED / LCD"],["oled","OLED"],["smart","Smart TV"]],"navigation":[["gps","GPS-навигатор"],["dashcam","Видеорегистратор"],["combo","Навигатор / регистратор"]],"monitor":[["lcd","ЖК-монитор"],["gaming","Игровой монитор"]],"console":[["console","Игровая консоль"],["portable","Портативная консоль"],["controller","Геймпад"]],"audio":[["speaker","Колонка / акустика"],["headphones","Наушники"],["amplifier","Усилитель / ресивер"],["soundbar","Саундбар"]],"network":[["router","Роутер / маршрутизатор"],["switch","Коммутатор"],["access-point","Точка доступа"],["modem","Модем"]],"ups":[["offline","Резервный ИБП"],["line-interactive","Линейно-интерактивный ИБП"],["online","Онлайн-ИБП"]]})
PRESETS.update({"tv":[["power","Нет питания","Не включается"],["picture","Нет изображения","Нет изображения, звук есть"]],"navigation":[["power","Нет питания","Не включается"],["gps","Проблема навигации","Не находит спутники"]],"monitor":[["power","Нет питания","Не включается"],["picture","Нет изображения","Нет изображения"]],"console":[["power","Нет питания","Не включается"],["heat","Перегрев","Перегревается"]],"audio":[["sound","Проблема звука","Нет звука"],["power","Нет питания","Не включается"]],"network":[["power","Нет питания","Не включается"],["network","Нет связи","Не работает Wi-Fi"]],"ups":[["battery","Проблема аккумулятора","Не держит нагрузку"],["power","Нет питания","Не включается"]]})
def initial_policies(items):
    diagnosis={p.category:p.id for p in items if p.title.startswith('Диагностика')}
    return {category:{'diagnosis_price_id':diagnosis.get(category),'diagnosis_conditional':True,'fields':[],
            'equipment_types':[{'key':key,'label':label,'active':True} for key,label in types],
            'templates':[{'key':key,'label':label,'issue':issue,'active':True} for key,label,issue in PRESETS.get(category,())]}
            for category,types in TYPES.items()}
