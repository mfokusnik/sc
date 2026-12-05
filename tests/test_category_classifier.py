from app import category_classifier as c

def test_small_classifier_and_abstention():
    rows=[(f'alpha notebook series {i}','laptop') for i in range(20)]+[(f'omega printer family {i}','printer') for i in range(20)]
    model=c.fit(rows)
    assert c.predict(model,'alpha notebook series 45')=='laptop'
    assert c.predict(model,'omega printer family 45')=='printer'
    assert c.predict(model,'xyz') is None
    assert c.predict(model,'alpha notebook omega printer') is None
    assert len(model['idf'])==c.SIZE

def test_optional_classifier_and_quality_gate(tmp_path,monkeypatch):
    monkeypatch.delenv('SC_CATEGORY_MODEL',raising=False)
    assert c.configured_prediction('anything') is None
    bad=tmp_path/'bad.json'
    bad.write_text('{"version":1}')
    monkeypatch.setenv('SC_CATEGORY_MODEL',str(bad))
    assert c.configured_prediction('anything') is None
    assert not c.accepted({'test':100,'predicted':50,'correct':40,'precision':0.8,'coverage':0.5,'per_class':{'pc':[50,40]}})

def test_csv_dedup_and_conflicts(tmp_path):
    path=tmp_path/'data.csv'
    path.write_text('device,category\nAlpha 11,laptop\nALPHA 11,laptop\nBeta 22,pc\nBeta 22,printer\npassword 123,laptop\n',encoding='utf-8')
    assert c.read_rows(path)==[('alpha 11','laptop')]
