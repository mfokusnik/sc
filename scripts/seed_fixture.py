"""Generate a non-personal migration fixture matching the size of the real export."""
import sys
from pathlib import Path
from openpyxl import Workbook
from app.initial_seed import HEADERS


def make_seed(path, full=False):
    clients, extra, staff, repairs, refills = (3622,343,18,5487,1374) if full else (1,1,1,1,1)
    b=Workbook(write_only=True)
    for name,header in HEADERS.items():
        b.create_sheet(name).append(header)
    for i in range(1,clients+1):
        b['Клиенты'].append([f'C{i}',f'Тестовый клиент {i}','','7'+f'{9100000000+i:010d}'])
    for i in range(1,extra+1):
        b['Клиенты_заправок'].append([f'R{i}',f'Тестовый клиент заправки {i}','','7'+f'{9200000000+i:010d}',1])
    for i in range(1,staff+1):
        b['Сотрудники'].append([f'S{i}',i,f'Тестовый мастер {i}','','Мастер'])
    for i in range(1,repairs+1):
        row=['']*30
        for k,v in {0:str(i),1:'2020-01-01',2:'Ноутбук тест',8:'Выполнен' if i<=1475 else 'Закрыта',14:'500',20:'S1',21:'S1',22:'Ноутбук'}.items():
            row[k]=v
        if i<=4748:
            row[15]=f'C{(i-1)%clients+1}';row[18]='Точный контакт'
        else:row[18]='Несколько записей клиента'
        b['SC_перенос'].append(row)
    for i in range(1,refills+1):
        cid=f'R{(i-1)%extra+1}' if i<=562 else ''
        status='ready' if full and i>1372 else 'issued'
        paid='paid' if i<=1266 else 'unpaid'
        b['Заправки'].append([f'refill:{i}',str(i),cid,f'Тестовый контакт {i}',f'7{9300000000+i:010d}','HP 85A',2 if i<=1113 else 1,'Выдано & Оплачено' if paid=='paid' else 'Готово к выдаче & Не оплачено' if status=='ready' else 'Выдано & Не оплачено',status,paid,'2020-01-02',1300,'new_exact_group' if cid else 'identity_conflict'])
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);b.save(path)


if __name__=='__main__':
    make_seed(sys.argv[1],full=True)
