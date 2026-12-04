"""Synthetic content for the isolated visual review database only.

The caller owns the temporary database. All writes use the normal API; this
module has no CLI and cannot silently seed a production installation.
"""

def seed_review_data(call):
    def post(path, data): return call('POST', path, data)
    def patch(path, data): return call('PATCH', path, data)
    entries=[
        ('printer','HP LaserJet Pro M404','Полосы при печати','diagnostics','Профилактическая чистка',95000),
        ('cartridge','HP 85A / CE285A','Заправка, бледная печать','ready','Заправка картриджа',65000),
        ('laptop','Lenovo ThinkPad T14','Не заряжается','waiting_parts','Замена разъёма питания',240000),
        ('phone','Samsung Galaxy A54','Разбит дисплей','approval','Замена дисплея',680000),
        ('pc','Системный блок, чёрный','Гул вентилятора','repair','Профилактика',120000),
        ('laptop','ASUS VivoBook 15','Перегревается','received','Чистка системы охлаждения',180000),
        ('printer','Canon i-SENSYS LBP6030','Не захватывает бумагу','ready','Замена ролика',150000),
        ('cartridge','Canon 725','Полосы при печати','repair','Заправка',60000),
        ('pc','Рабочая станция','Не запускается','issued','Диагностика и ремонт',310000),
        ('tablet','Планшет Samsung','Не включается','cancelled','Диагностика',50000),
        ('laptop','Ноутбук Dell Latitude','Не работает клавиатура','waiting_parts','Замена клавиатуры',290000),
        ('phone','Смартфон, модель не указана','Повреждён разъём','diagnostics','Диагностика',50000),
    ]
    ids=[]; price_ids=[]
    for i,(category,device,issue,status,title,price) in enumerate(entries,1):
        name=['Демо · Алексей','Демо · ООО «Вектор»','Демо · Мария','Демо · Ирина'][i%4]
        p=post('/api/prices',{'category':category,'model':device,'aliases':['CE285A'] if category=='cartridge' and '85A' in device else [],'title':title,'price':price,'cost':price//3})
        price_ids.append(p['id'])
        o=post('/api/orders',{'name':name,'phone':f'+7 (000) 000-10-{i:02d}','category':category,'device':device,'issue':issue,'kit':'Без дополнительных аксессуаров','diagnosis_fee':50000})['order']
        path=f'/api/orders/{o["id"]}';ids.append(o['id'])
        if status=='received':continue
        o=patch(path,{'version':o['version'],'status':'diagnostics','diagnosis':'Демонстрационное заключение инженера.'})
        if status!='cancelled':o=post(path+'/lines',{'version':o['version'],'price_item_id':p['id']})
        if status=='waiting_parts':
            o=post(path+'/parts',{'version':o['version'],'title':'Разъём питания' if i==3 else 'Клавиатура','qty':1,'estimated':80000,'note':'Проверить совместимость с моделью.'})
        if status=='issued':
            for target in ['repair','ready','issued']:o=patch(path,{'version':o['version'],'status':target})
        elif status!='diagnostics':o=patch(path,{'version':o['version'],'status':status})
    paper=post('/api/prices',{'category':'printer','model':'','title':'Бумага A4, пачка','price':20000,'cost':9000})
    post('/api/rules',{'name':'Комплект с бумагой','category':'printer','message':'Предложить клиенту бумагу к обслуживанию принтера.','item_id':paper['id'],'discount':10000,'min_total':50000,'priority':10})
    post('/api/rules',{'name':'Профилактика ноутбуков','category':'laptop','message':'При диагностике уточнить необходимость чистки системы охлаждения.','active':False})
    return ids
