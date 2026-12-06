from test_workflows import ok,intake

def test_layouts_are_shared_and_print_does_not_change_document(env):
    make,_=env;a=make();e=make('engineer');buyer=make('buyer')
    url='/api/print-templates'
    data=ok(a.get(url+'/settings'))
    assert {t['paper'] for t in data['templates']}=={'A4','A5'}
    assert e.put(url+'/settings',json={'templates':data['templates']}).status_code==403
    assert buyer.get(url).status_code==403
    t=next(t for t in data['templates'] if t['key']=='intake-a5')
    t['number_size']=32;t['title']='Квитанция <тест>';t['fields'][0]['size']=15
    ok(a.put(url+'/settings',json={'templates':data['templates']}))
    did=intake(a)['document_id'];path='/print/'+str(did)
    before=ok(a.get('/api/documents/'+str(did)))
    a4=e.get(path,params={'template':'intake-a4'})
    a5=e.get(path,params={'template':'intake-a5'})
    assert a4.status_code==a5.status_code==200
    assert 'size:A4 portrait' in a4.text and 'size:A5 portrait' in a5.text
    assert 'font-size:32pt' in a5.text and 'Квитанция &lt;тест&gt;' in a5.text
    assert 'style="font-size:15pt"' in a5.text
    assert ok(a.get('/api/documents/'+str(did)))==before
    assert e.get(path,params={'template':'estimate-a5'}).status_code==404
    assert buyer.get(path,params={'template':'intake-a5'}).status_code==403
    assert 'size:A4' in a.get(path).text

def test_layouts_survive_intake_settings_save(env):
    make,_=env;a=make()
    data=ok(a.get('/api/print-templates/settings'))
    data['templates'][0]['name']='Мой бланк'
    ok(a.put('/api/print-templates/settings',json={'templates':data['templates']}))
    ok(a.put('/api/intake-settings',json={'categories':{},'locations':[]}))
    assert ok(a.get('/api/print-templates/settings'))['templates'][0]['name']=='Мой бланк'
    data['templates'][0]['fields'][0]['visible']=False
    assert a.put('/api/print-templates/settings',json={'templates':data['templates']}).status_code==422


def test_embedded_preview_is_only_same_origin_demo(env):
    import json
    make,_=env;a=make();e=make('engineer')
    t=ok(a.get('/api/print-templates/settings'))['templates'][0]
    params={'config':json.dumps(t),'embedded':'1'}
    r=a.get('/print/template-preview',params=params)
    assert r.status_code==200
    assert r.headers['x-frame-options']=='SAMEORIGIN'
    assert "script-src 'none'" in r.headers['content-security-policy']
    assert 'Образец бланка' in r.text
    assert e.get('/print/template-preview',params=params).status_code==403
    did=intake(a)['document_id']
    assert a.get('/print/'+str(did),params={'embedded':'1'}).headers['x-frame-options']=='DENY'


def test_free_templates_print_and_delete_without_touching_order_documents(env):
    make,_=env;a=make();e=make('engineer')
    path='/api/print-templates/settings'
    data=ok(a.get(path))
    free={'key':'new-year','kind':'free','name':'Праздничный бланк','title':'Новогодний розыгрыш','body':'С Новым годом!\nНомер: ______\n<script>alert(1)</script>','text_align':'center','fields':[]}
    saved=ok(a.put(path,json={'templates':data['templates']+[free]}))
    assert any(t['key']=='new-year' for t in saved['templates'])
    assert not any(t['key']=='new-year' for t in ok(e.get('/api/print-templates'))['templates'])
    response=a.get('/print/free-template/new-year')
    assert response.status_code==200
    assert 'Новогодний розыгрыш' in response.text and '&lt;script&gt;alert(1)&lt;/script&gt;' in response.text
    assert '<script>alert(1)</script>' not in response.text
    assert 'Номер заявки' not in response.text
    assert e.get('/print/free-template/new-year').status_code==403
    assert a.get('/print/free-template/new-year?auto=1').status_code==200
    did=intake(a)['document_id']
    before=ok(a.get('/api/documents/'+str(did)))
    kept=[t for t in data['templates'] if t['key']!='intake-a5']
    ok(a.put(path,json={'templates':kept}))
    assert a.get('/print/free-template/new-year').status_code==404
    assert ok(a.get('/api/documents/'+str(did)))==before
    assert a.put(path,json={'templates':[t for t in kept if t['kind']!='intake']}).status_code==422


def test_custom_standard_blocks_preserve_data_and_escape_text(env):
    make,_=env;a=make();e=make('engineer')
    path='/api/print-templates/settings'
    data=ok(a.get(path));t=next(x for x in data['templates'] if x['key']=='intake-a4')
    t['blocks']=[{'key':'welcome','position':'top','title':'Праздничная акция','text':'<script>alert(1)</script>','bold':True,'align':'center','border':True},{'key':'ticket','position':'before-signatures','text':'Номер участника: ______'}]
    ok(a.put(path,json={'templates':data['templates']}))
    preview=ok(a.post('/api/print-templates/preview',json=t))['html']
    assert preview.index('Праздничная акция')<preview.index('Клиент и оборудование')
    assert preview.index('Номер участника: ______')<preview.index('<div class="signatures">')
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in preview and '<script>alert(1)</script>' not in preview
    assert e.post('/api/print-templates/preview',json=t).status_code==403
    assert a.get('/print/saved-template-preview/intake-a4').status_code==200
    did=intake(a)['document_id'];before=ok(a.get('/api/documents/'+str(did)))
    page=e.get('/print/'+str(did),params={'template':'intake-a4'})
    assert page.status_code==200 and 'Номер участника: ______' in page.text
    assert ok(a.get('/api/documents/'+str(did)))==before
    t['blocks'][0]['position']='invalid'
    assert a.put(path,json={'templates':data['templates']}).status_code==422
