import re

BRANDS = {'hp':'HP','нр':'HP','хп':'HP','hewlett-packard':'HP',
          'canon':'Canon','samsung':'Samsung','brother':'Brother',
          'kyocera':'Kyocera','pantum':'Pantum','xerox':'Xerox',
          'ricoh':'Ricoh','oki':'OKI','epson':'Epson','lexmark':'Lexmark'}
LOOKALIKES = str.maketrans('АВЕКМНОРСТУХавекмнорстух','ABEKMHOPCTYXabekmhopctyx')


def clean_model(value):
    return ' '.join((value or '').split()).rstrip(' ,.;')


def search_key(value):
    parts = clean_model(value).casefold().split()
    return ' '.join(BRANDS.get(p, p.translate(LOOKALIKES) if any(c.isdigit() for c in p) else p).casefold()
                    for p in parts)


def model_candidate(value):
    """Only a single model, never a historical list, price or service description."""
    value = clean_model(value)
    parts = value.split()
    if len(parts)==2 and parts[0].casefold() in BRANDS:
        brand,code=BRANDS[parts[0].casefold()],parts[1]
    elif len(parts)==1:
        brand,code='',parts[0]
    else:
        return None
    code=code.translate(LOOKALIKES).upper()
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{1,23}',code) or not any(c.isdigit() for c in code):
        return None
    # Bare all-digit strings longer than model numbers can be identifiers.
    if code.isdigit() and len(code)>5 or re.search(r'\d{7,}',code):
        return None
    return (brand+' '+code).strip()


def exact_model_key(value):
    return re.sub(r'[\s-]+','',search_key(value))


def exact_tariff_model(value, model, aliases):
    key=exact_model_key(value)
    return bool(key) and key in {exact_model_key(x) for x in [model,*aliases] if x}
