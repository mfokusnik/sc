"""Restore the known, versioned SC migration workbook during initial setup only."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo
import re

from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy import select

from .domain import CATEGORIES, event, org
from .legacy_import import cell_text, digest, money, norm
from .legacy_sd import DEFAULT, date_value, phone_values
from .models import Client, LegacyImport, Order, OrderLine, User
from .diagnostics import log_event

ROOT = Path(__file__).resolve().parent.parent
SOURCE = 'service-desk-recovered'
MAX_BYTES = 10 * 1024 * 1024
# Positional layout is deliberate: the source has two columns named "Дата".
HEADERS = {
    'Клиенты': ['ID восстановления','Имя клиента','Контакт исходный','Телефон','Все телефоны','Обращений исходно','Последнее обращение','Последнее обращение исходное','Заявок сопоставлено','Проверка','Другие ID с общим телефоном','Файл','Строка данных'],
    'Сотрудники': ['ID восстановления','Старый ID','Имя','Логин старый','Роли и функции из источников','Доступ старый','Рекомендация','Достоверность','Источники'],
    'SC_перенос': ['ID','Дата','Техника','S/N','Неисправность','Комплектация','Внешний вид','Телефоны','Статус','Приёмщик','Мастер','Выполненные работы','Дата','Дата закрытия','Сумма','ID кандидата клиента','Имя клиента','Телефон клиента','Сопоставление клиента','Кандидаты ID','ID приёмщика кандидат','ID мастеров кандидаты','Категория предложенная','Телефон HTML','Дата приёма HTML','Вторая дата HTML','Подсказка HTML','Предупреждения','Кандидат обычного импорта','Стоимость числом, ₽'],
    'Заправки': ['Внешний ID','Старый ID','ID клиента кандидат','ФИО исходное','Телефон исходный','Картриджи исходно','Количество','Статус исходный','Статус SC','Признак оплаты','Дата исходная ISO','Сумма, ₽','Сопоставление','Кандидаты ID','Предупреждения'],
    'Клиенты_заправок': ['ID восстановления','Имя клиента','Телефон исходный','Телефон нормализованный','Заправок'],
}


def seed_path():
    # Fixed server-side paths; no browser-selected filesystem access.
    for path in (ROOT / 'seed' / 'sc_seed.xlsx', ROOT / 'seed' / 'sc_seed_with_refills.xlsx', ROOT / 'sc_seed.xlsx', ROOT / 'sc_seed_with_refills.xlsx'):
        try:
            if path.is_file() and not path.is_symlink():
                return path
        except PermissionError:
            # Optional bind mount may belong to the host user; upload remains available.
            continue
    return None


def read_rows(book, name):
    expected = HEADERS[name]
    if name not in book.sheetnames:
        raise ValueError('missing sheet')
    sheet = book[name]
    if sheet.max_row is not None and sheet.max_row > 20001:
        raise ValueError('too many rows')
    if sheet.max_column is not None and sheet.max_column > len(expected):
        raise ValueError('unexpected columns')
    # Some generated workbooks omit the dimensions element.
    sheet.reset_dimensions()
    rows = sheet.iter_rows(max_col=len(expected) + 1)
    result = []
    for i, row in enumerate(rows):
        if i > 20000 or any(c.data_type in ('f', 'e') for c in row):
            raise ValueError('invalid cells')
        values = [cell_text(c.value) for c in row]
        if values[-1] or any(len(v) > 16000 for v in values):
            raise ValueError('invalid columns')
        values = values[:-1]
        if i == 0:
            if values != expected:
                raise ValueError('unexpected header')
        elif any(values):
            result.append(values)
    if not result:
        raise ValueError('empty sheet')
    ids = [r[0] for r in result]
    if any(not x or len(x) > 200 for x in ids) or len(set(ids)) != len(ids):
        raise ValueError('missing or duplicate IDs')
    return result


def read_seed(raw=None):
    stage='read'
    try:
        if raw is None:
            path = seed_path()
            if path is None:
                raise HTTPException(422, 'Файл начальной базы не найден')
            with path.open('rb') as f:
                raw = f.read(MAX_BYTES + 1)
        if not raw or len(raw) > MAX_BYTES:
            raise ValueError('size')
        stage='zip'
        with ZipFile(BytesIO(raw)) as archive:
            info = archive.infolist()
            if len(info) > 1000 or sum(i.file_size for i in info) > 80*1024*1024 or any(i.flag_bits & 1 for i in info):
                raise ValueError('archive size')
        stage='open_workbook'
        book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
        try:
            data={}
            for index,name in enumerate(HEADERS):
                stage='sheet_'+str(index+1)
                data[name]=read_rows(book,name)
        finally:
            book.close()
        stage='references'
        client_ids = [r[0] for r in data['Клиенты'] + data['Клиенты_заправок']]
        if len(set(client_ids)) != len(client_ids):
            raise ValueError('duplicate client IDs')
        cids = set(client_ids)
        staff = {r[0] for r in data['Сотрудники']}
        for r in data['SC_перенос']:
            if r[8] not in DEFAULT or r[15] and r[15] not in cids or r[20] and r[20] not in staff:
                raise ValueError('unknown repair link')
            if any(x.strip() not in staff for x in r[21].split(',') if x.strip()):
                raise ValueError('unknown staff link')
        for r in data['Заправки']:
            if r[0] != 'refill:' + r[1] or (r[2] and r[2] not in cids) or r[8] not in ('received','repair','ready','issued') or r[9] not in ('paid','unpaid'):
                raise ValueError('unknown refill link or status')
        return data, sha256(raw).hexdigest()
    except HTTPException as exc:
        log_event('seed_rejected',stage=stage,status=exc.status_code)
        raise
    except Exception as exc:
        reasons={'missing sheet':'Отсутствует обязательный лист','too many rows':'Слишком много строк','unexpected columns':'Лишние столбцы','invalid cells':'Недопустимая формула или ячейка','invalid columns':'Недопустимое значение или лишний столбец','unexpected header':'Не совпадают заголовки столбцов','empty sheet':'Обязательный лист пуст','missing or duplicate IDs':'Пропущенные или повторяющиеся ID','duplicate client IDs':'Повторяющиеся ID клиентов','unknown repair link':'Неизвестная связь ремонта или статус','unknown staff link':'Неизвестная связь с сотрудником','unknown refill link or status':'Неизвестная связь заправки или статус','size':'Недопустимый размер книги','archive size':'Недопустимый размер или структура архива'}
        key=str(exc) if type(exc) is ValueError and str(exc) in reasons else None
        log_event('seed_rejected',stage=stage,reason=key or type(exc).__name__)
        sheet=' ('+list(HEADERS)[int(stage[6:])-1]+')' if stage.startswith('sheet_') else ''
        raise HTTPException(422, 'Начальная база: '+reasons.get(key,'повреждённая или неподдерживаемая книга')+sheet) from None


def describe_seed(raw=None):
    if raw is None and seed_path() is None:
        return None
    try:
        data, token = read_seed(raw)
    except HTTPException:
        if raw is not None: raise
        return {'available':False, 'error':'Начальная база не прошла проверку'}
    return {'available':True, 'token':token, 'repairs':len(data['SC_перенос']),
            'refills':len(data['Заправки']), 'clients':len(data['Клиенты'])+len(data['Клиенты_заправок']),
            'staff':len(data['Сотрудники']), 'completed':sum(r[8]=='Выполнен' for r in data['SC_перенос'])}


def restore_seed(db, admin, token, completed_status='ready', raw=None):
    data, actual_token = read_seed(raw)
    if token != actual_token:
        log_event('seed_rejected',stage='restore',reason='token_mismatch')
        raise HTTPException(409, 'Файл начальной базы изменился. Обновите страницу.')
    # This function is never a generic merge: only a freshly created admin may invoke it.
    for model in (Client, Order, LegacyImport):
        if db.scalar(select(model.id).limit(1)) is not None:
            log_event('seed_rejected',stage='restore',reason='database_not_empty')
            raise HTTPException(409, 'Восстановление доступно только для пустой базы')
    tz = ZoneInfo(org(db).timezone)
    clients, employees = {}, {}
    warnings = Counter()
    counts = Counter()

    def track(kind, external, row, entity):
        db.add(LegacyImport(source=SOURCE, kind=kind, external_id=external,
                            fingerprint=digest(row), entity_id=entity.id, imported_by=admin.id))

    def client(name, raw_phone, external, row):
        phones = phone_values(raw_phone)
        key, display = phones[0] if len(phones)==1 else ('', raw_phone)
        # Keep questionable contacts visible without turning them into a false exact match.
        if not re.fullmatch(r'7\d{10}', key) or len(set(key[1:]))==1:
            key = ''
        c = Client(name=(name or 'Клиент без имени')[:200], phone=display[:50], phone_key=key)
        db.add(c); db.flush()
        track('clients', external, row, c)
        counts['clients'] += 1
        return c.id

    for r in data['Клиенты']:
        clients[r[0]] = client(r[1], r[3] or r[2], r[0], r)
    for r in data['Клиенты_заправок']:
        clients[r[0]] = client(r[1], r[3] or r[2], r[0], r)

    logins = set(db.scalars(select(User.login)))
    for r in data['Сотрудники']:
        roles = []
        if 'мастер' in norm(r[4]): roles.append('engineer')
        if 'приемщик' in norm(r[4]): roles.append('reception')
        if not roles: roles = ['engineer']
        base = 'legacy-' + sha256(r[0].encode()).hexdigest()[:16]
        login = base
        suffix = 1
        while login in logins:
            suffix += 1; login = base + '-' + str(suffix)
        u = User(login=login, name=(r[2] or 'Сотрудник прежней системы')[:160],
                 roles=roles, active=False, password_hash='!')
        db.add(u); db.flush()
        logins.add(login); employees[r[0]] = u.id
        track('staff', r[0], r, u); counts['staff'] += 1

    def amount_value(raw):
        try:
            return money(raw)
        except ValueError:
            warnings['unknown_amount'] += 1
            return None

    def add_order(row, external, *, client_id, device, category, status, created, attrs,
                  issue='', kit='', condition='', diagnosis='', assignee=None, receiver=None,
                  closed=None, amount=None, paid=False):
        attrs.update(legacy_source=SOURCE, legacy_number=external, legacy_no_accrual=True,
                     legacy_missing_intake=created is None, legacy_raw=row)
        if created is None: warnings['unknown_intake_date'] += 1
        if closed is not None and (created is None or closed < created):
            warnings['invalid_close_date'] += 1; closed=None
        if status == 'issued' and closed is None: warnings['unknown_close_date'] += 1
        # A historical payment flag has no timestamp: never manufacture a cash event.
        o = Order(client_id=client_id, created_by=receiver or admin.id, assignee_id=assignee,
                  category=category, device=(device or 'Оборудование не указано')[:240],
                  issue=issue[:4000], kit=kit[:2000], condition=condition[:2000], diagnosis=diagnosis[:8000],
                  attributes=attrs, status=status, created_at=created or datetime(1990,1,1),
                  issued_on=closed.replace(tzinfo=timezone.utc).astimezone(tz).date() if closed and status=='issued' else None,
                  ready_since=created if status=='ready' else None,
                  diagnosis_fee=0, diagnosis_conditional=False, paid_total=amount if paid else None)
        db.add(o); db.flush()
        if amount is not None:
            # Old refill rows can represent several different models. Preserve total
            # and quantity separately, never invent equal prices or per-unit orders.
            db.add(OrderLine(order_id=o.id, title='Стоимость по старой базе', qty=1,
                             unit_price=amount, unit_cost=0, line_kind='unclassified'))
        track('orders', external, row, o)

    categories = {label:key for key,label in CATEGORIES.items()}
    for r in data['SC_перенос']:
        cid = clients.get(r[15]) if r[18] in ('Точный контакт','Уникальный номер') else None
        if cid is None:
            warnings['unresolved_repairs'] += 1
            cid = client('', r[7], 'repair-unresolved:'+r[0], r)
        masters = [employees[x.strip()] for x in r[21].split(',') if x.strip()]
        status = completed_status if r[8]=='Выполнен' else DEFAULT[r[8]]
        add_order(r, r[0], client_id=cid, device=r[2], category=categories.get(r[22],'other'),
                  status=status, created=date_value(r[1],tz), closed=date_value(r[13],tz),
                  issue=r[4], kit=r[5], condition=r[6], diagnosis=r[11],
                  assignee=masters[0] if len(masters)==1 else None, receiver=employees.get(r[20]),
                  amount=amount_value(r[14]),
                  attrs={'serial_number':r[3][:160], 'legacy_phones':' '.join(k for k,_ in phone_values(r[7])),
                         'legacy_client_match':r[18], 'legacy_unknown_reception':not bool(r[20])})
        counts['repairs'] += 1
    for r in data['Заправки']:
        cid = clients.get(r[2]) if r[12] in ('existing_exact','new_exact_group') else None
        if cid is None:
            warnings['unresolved_refills'] += 1
            cid = client(r[3], r[4], 'refill-unresolved:'+r[1], r)
        try:
            quantity=int(r[6])
            if quantity<=0 or quantity>10000: raise ValueError()
        except ValueError:
            quantity=None; warnings['unknown_refill_quantity']+=1
        paid=r[9]=='paid'
        amount=amount_value(r[11])
        add_order(r,r[0],client_id=cid,device=r[5],category='cartridge',status=r[8],
                  created=date_value(r[10],tz),issue='Заправка картриджей',amount=amount,paid=paid,
                  attrs={'intake_kind':'refill','legacy_refill_quantity':quantity,'legacy_payment_state':r[9], 'legacy_unknown_reception':True,
                         'legacy_client_match':r[12], 'legacy_phones':' '.join(k for k,_ in phone_values(r[4]))})
        counts['refills'] += 1
    db.flush()
    summary = {**counts, 'warnings':dict(warnings)}
    event(db,admin,'legacy.seed_restored','organization',1,summary)
    return summary
