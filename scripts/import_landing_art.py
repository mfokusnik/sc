"""One-time import of the approved images; verify every original before conversion."""
from pathlib import Path
import hashlib, tempfile
import gdown
from PIL import Image

FILES = [["hero","1roNFGFFDqFNZjaofQkdIvWK8ZSaR4PBS","d944d9ca92de43527a5ae4c650005526085f4ed415b86fe7d57714dca0aa06b4"],["computers","1-fKp7PDAXO6-cCgUJENE25fc_x5CSa2R","3667795d7798a56c67e94dde93cb168b7d38f3e007bb4c51b9fac3565ed1250b"],["mobile","1tmj4RZw3YLVfm-fPZ27CkpN9qoarCyzo","4740fab27fd151621a9c2c7f2671e9edc83e89ecaa5f84358eee4d85e13c6b8b"],["printing","11vhQI3cIZ7NM0k01jfdnSFi2FMcKldm6","66913100c10d781e1e555eb8eaf29dda1b4533034727f03eb26b6e1d36e8d1cc"],["refills","1ollgnjeH-YCamlWAOGc_NKA7ek76sEfn","1bf4b385d04d684eb515cad27f00a6fca5b02e28e7c9d74d95d5ca40efb15bf6"],["home","1E_28_MDD_t5jFxEcq9Q7dZaCPINHpR4L","bfc9335c482758b4042e947fdbd514c7061043bc4c6dc473011371eb708f8a6e"],["network","1JHdJrzcomI5pLZp4P_5_xIJHGFf_rKIU","08ec57add77183c3c62f57994a280adf8496348d07b055322dd61ceba6f8ddde"],["diagnostics","18npn7CDVpS-hfsH9nvNjUW6y4bLlgMyC","b2cb224a5ce424babfa562e17530a0ea5ec9f65f1f11652340341e7122985945"],["tracking","15DJxl_KUd0ai3jq33Kwyg-7Ch7Z8HK74","4d7f61b81a29ab3138507cb7b25862ee9ff8ef62f0550213b0af274049a13741"]]
OUT=Path('app/static/landing')
OUT.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    for name,file_id,digest in FILES:
        source=Path(tmp)/f'{name}.png'
        if not gdown.download(id=file_id,output=str(source),quiet=False):
            raise RuntimeError(f'Download failed: {name}')
        if hashlib.sha256(source.read_bytes()).hexdigest()!=digest:
            raise RuntimeError(f'Checksum mismatch: {name}')
        with Image.open(source) as original:
            assert original.format=='PNG'
            original.load()
            for suffix,width in [('',1440 if name=='hero' else 960),('-small',640 if name=='hero' else 480)]:
                image=original.convert('RGB')
                image.thumbnail((width,2000),Image.Resampling.LANCZOS)
                path=OUT/f'{name}{suffix}.webp'
                image.save(path,'WEBP',quality=83,method=6)
                with Image.open(path) as verified:
                    verified.verify()
                print(path,path.stat().st_size)
assert len(list(OUT.glob('*.webp')))==18
