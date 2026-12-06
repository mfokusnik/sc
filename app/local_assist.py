"""Small deterministic intake and retrieval helpers. No ML runtime or network."""
import re

def normalize(text):
    return ' '.join(text.casefold().replace('ё','е').split())

# Unambiguous equipment words and product families, not generic brand names.
# Conflicting hints deliberately cause abstention.
CATEGORY_PATTERNS = {
    'pc': r'\b(?:системн(?:ый|ого)\s+блок|моноблок|десктоп|пк|desktop|all.in.one)\b',
    'laptop': r'\b(?:ноутбук(?:а|и)?|лэптоп|laptop|notebook|macbook|thinkpad|ideapad|vivobook|zenbook|chromebook)\b',
    'phone': r'\b(?:смартфон(?:а|ы)?|телефон(?:а|ы)?|iphone|smartphone|pixel\s+[0-9]+)\b',
    'tablet': r'\b(?:планшет(?:а|ы)?|tablet|ipad|galaxy\s+tab)\b',
    'printer': r'\b(?:принтер(?:а|ы)?|мфу|printer|laserjet|deskjet|pixma|ecotank)\b',
    'cartridge': r'\b(?:картридж(?:а|и)?|cartridge)\b',
    'tv': r'\b(?:телевизор(?:а|ы)?|smart\s*tv|oled\s*tv)\b',
    'navigation': r'\b(?:gps[ -]?навигатор|навигатор(?:а|ы)?|видеорегистратор(?:а|ы)?|garmin\s+nüvi)\b',
    'monitor': r'\b(?:монитор(?:а|ы)?|monitor)\b',
    'console': r'\b(?:игровая\s+приставка|игровая\s+консоль|playstation|xbox|nintendo\s+switch|геймпад|dualsense)\b',
    'audio': r'\b(?:наушники|саундбар|аудиоколонка|bluetooth[ -]?колонка|акустическая\s+система)\b',
    'network': r'\b(?:роутер(?:а|ы)?|маршрутизатор|коммутатор|router|модем)\b',
    'ups': r'\b(?:ибп|бесперебойник|источник\s+бесперебойного\s+питания|back[ -]?ups)\b',
}

def category_candidates(device):
    text = normalize(device)
    return [category for category, pattern in CATEGORY_PATTERNS.items() if re.search(pattern, text)]

# Labels describe reported symptoms, never causes or confirmed diagnoses.
# The same aliases are used in SQL retrieval; no generated text is persisted.
SYMPTOM_GROUPS = (
    ('power', 'Нет питания / запуска', ('pc','laptop','phone','tablet','printer','other'),
     ('не включ','не вкл','не запуска','нет питания','нет запуск','нет пост','no power','no post'),
     ('Нет питания / нет запуска',)),
    ('display', 'Нет изображения', ('pc','laptop','phone','tablet','other'),
     ('нет изображ','нет изо','нет картинки','черный экран','не показывает','no video'),
     ('Нет изображения',)),
    ('boot', 'Не загружается система', ('pc','laptop'),
     ('не загружа','не груз','не стартует ос','не грузит винду','no boot','boot error'),
     ('Не загружается операционная система',)),
    ('heat_noise', 'Нагрев / шум', ('pc','laptop','printer','other'),
     ('перегрев','перегрева','сильно гре','греется','шумит','гудит','кулер','вентилятор'),
     ('Перегрев / шум',)),
    ('paper_feed', 'Подача бумаги / замятие', ('printer',),
     ('не захватыва','не берет бумагу','не подает бумагу','не тянет бумагу','замина','замят','зажев','paper jam'),
     ('Подача и замятие бумаги',)),
    ('print_defect', 'Дефект печати', ('printer','cartridge'),
     ('полосит','полосы','полосами','бледная печать','бледно печатает','пачкает бумагу','серый фон','пустые лист','просыпается тонер'),
     ('Дефекты печати',)),
    ('charge', 'Проблема зарядки', ('laptop','phone','tablet'),
     ('не заряжа','не заря','нет заряд','не берет заряд','не идет заряд','не идёт заряд','не видит заряд','быстро разряжа','не держит заряд'),
     ('Проблемы зарядки и аккумулятора',)),
    ('liquid', 'Попадание жидкости', ('pc','laptop','phone','tablet','other'),
     ('после воды','залит','залили','намок','попадание жидкост','попадания жидкост','после залития'),
     ('Попадание жидкости',)),
)

def symptom_groups(category, symptom):
    value = normalize(symptom)
    return [
        {'key': key, 'label': label, 'aliases': tuple(dict.fromkeys(normalize(a) for a in aliases)),
         'references': references}
        for key, label, categories, aliases, references in SYMPTOM_GROUPS
        if category in categories and any(normalize(alias) in value for alias in aliases)
    ][:3]
