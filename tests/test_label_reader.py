import io
from PIL import Image
from app import label_reader as reader
from fastapi.testclient import TestClient
from app.main import app

def image_data():
    b=io.BytesIO()
    Image.new('RGB',(300,120),'white').save(b,format='PNG')
    return b.getvalue()

def test_extract_only_labelled_candidates():
    data=reader.extract_candidates('HP\\nModel: LaserJet M404\\nS/N: ABC12345\\nSerial Number: abc12345\\nIMEI: 123456\\nPassword: 5555\\nМодель: M402'.replace('\\n','\n'))
    assert data=={'models':['LaserJet M404','M402'],'serials':['ABC12345']}
    assert reader.extract_candidates('random 1234567890')['serials']==[]

def test_label_reader_access_validation_and_no_storage(env,monkeypatch):
    make,factory=env;eng=make('engineer');buyer=make('buyer')
    path='/api/intake/label-reader'
    monkeypatch.setattr(reader.shutil,'which',lambda _: '/usr/bin/tesseract')
    monkeypatch.setattr(reader,'recognize',lambda image: {'models':['M404'],'serials':['ABC12345']})
    assert eng.get(path).json()=={'available':True}
    file={'file':('label.png',image_data(),'image/png')}
    assert TestClient(app).post(path,files=file).status_code==401
    assert buyer.post(path,files=file).status_code==403
    assert eng.post(path,files={'file':('bad.png',b'invalid','image/png')}).status_code==422
    r=eng.post(path,files=file)
    assert r.status_code==200,r.text
    assert r.json()=={'models':['M404'],'serials':['ABC12345']}
    from app.models import Attachment
    from sqlalchemy import select,func
    with factory() as db:assert db.scalar(select(func.count(Attachment.id)))==0
    assert reader._gate.acquire(blocking=False)
    try:assert eng.post(path,files=file).status_code==429
    finally:reader._gate.release()
