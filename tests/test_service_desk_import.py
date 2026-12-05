import json
from test_workflows import ok
from app.models import Order,User,Client,WageEntry
from sqlalchemy import select,func
from app.legacy_sd import HEAD,DEFAULT

def data():
    rows=[
      ['111','12-05-2020','Ноутбук A','SER-111','Экран','','','8 900 123 45 67/','Закрыта','Иван Петров','Петров Иван','Замена','2020-05-13','2020-05-14','3000'],
      ['112','','ПК','','Нет питания','','','/','Выполнен','','Иван Петров, Другой Мастер','','','', '-500'],
      ['113','2026-01-01','Телефон B','','Дисплей','','','8 900 123 45 67/8 900 111 22 33','Outsource','Иван Петров','Иван Петров','','','','1000']]
    return ('<html><table><tr>'+''.join('<th>'+h+'</th>' for h in HEAD)+'</tr>'+''.join('<tr>'+''.join('<td>'+v for v in r)+'</tr>' for r in rows)+'</table></html>').encode()
def test_migration_real_format_and_recovery_access(env):
    make,factory=env;admin=make();engineer=make('engineer')
    def post(path,config=None,commit=False,c=admin):
        return c.post('/api/import/service-desk/'+path,files={'file':('old.xls',data(),'application/vnd.ms-excel')},data={} if config is None else {'config':json.dumps(config,ensure_ascii=False),'commit':str(commit).lower()})
    assert post('inspect',c=engineer).status_code==403
    info=ok(post('inspect'));assert info['count']==3
    cfg={'source':'Старая база','statuses':DEFAULT,'staff':{x['raw']:x['suggested'] for x in info['staff_values']},'accounts':info['accounts']}
    p=ok(post('run',cfg));assert p['ready']==3 and p['warnings']['unknown_amount']==1
    assert p['new_accounts']==1
    assert ok(post('run',{**cfg,'token':p['token']},True))['imported']==3
    with factory() as db:
        u=db.scalar(select(User).where(User.name.in_(['Иван Петров','Петров Иван'])))
        assert u and not u.active and u.password_hash=='!'
        uid=u.id;login=u.login
        assert db.scalar(select(func.count(Order.id)))==3
        assert db.scalar(select(func.count(WageEntry.id)))==0
        assert db.scalar(select(func.count(Client.id)))==2
        o=db.scalar(select(Order).where(Order.attributes['legacy_number'].as_string()=='111'))
        assert o.assignee_id==uid and o.created_by==uid and o.paid_at is None and o.issued_on.isoformat()=='2020-05-14'
    assert ok(post('run',cfg))['skipped']==3
    assert len(ok(admin.get('/api/orders?q=SER-111')))==1
    assert any(o['attributes']['legacy_number']=='113' for o in ok(admin.get('/api/orders?q=89001112233')))
    assert engineer.patch('/api/staff-access/'+str(uid),json={'login':'ivan','password':'new-password-123','activate':True}).status_code==403
    ok(admin.patch('/api/staff-access/'+str(uid),json={'login':'ivan','email':'ivan@example.org','password':'new-password-123','activate':True}))
    assert admin.post('/api/login',json={'login':'ivan','password':'new-password-123'}).status_code==200
