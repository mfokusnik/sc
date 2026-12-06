"""Initial organization details, applied only when creating the organization row."""
import os
from .brand_assets import ALFA_NAME, alfa_icon

def initial_organization():
    profile=os.getenv('SC_ORGANIZATION_PROFILE','mercury').strip().lower()
    if profile=='generic':
        return {}
    if profile!='mercury':
        raise ValueError('SC_ORGANIZATION_PROFILE must be mercury or generic')
    # Public business details, verified against organization and service directories.
    # Address is the customer-facing workshop, not the registered residential address.
    # https://check.tochka.com/company/1085404015729/
    # https://asktel.ru/ob/remont_kompyuterov_noutbukov_planshetov/merkurij/
    return {
        'name':'ООО «Меркурий»',
        'brand_name':ALFA_NAME,
        'accent':'#FF9D32',
        'brand_icon':alfa_icon(),
        'inn':'5404362809',
        'ogrn':'1085404015729',
        'address':'Новосибирская область, г. Обь, ул. ЖКО Аэропорта, 25Б, 2 этаж',
        'phone':'+7 (952) 915-56-89',
        'timezone':'Asia/Novosibirsk',
    }
