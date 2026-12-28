"""Pin the three Android offline speech dependencies and stage only runtime files."""
import hashlib, shutil, tarfile, urllib.request

FILES = [
    ('v1.12.20/sherpa-onnx-static-link-onnxruntime-1.12.20.aar', 'C8A88A8390EA699B24C49A31C56E8B2E3515C5CD5A2A49F8555A3B3FD68D253A'),
    ('asr-models/sherpa-onnx-streaming-zipformer-small-ctc-zh-int8-2025-04-01.tar.bz2', 'B3B309F7CE4A737195FCC6963EA19B0653A7D3401580AF5AE0D3E284CBB71F0B'),
    ('tts-models/vits-piper-zh_CN-xiao_ya-medium-int8.tar.bz2', 'EAB027E194E70289233CF12308373611FA4E2E96EF2D97354EF433AB663D831F'),
]

def prepare(cache, app):
    cache.mkdir(parents=True,exist_ok=True)
    for (url,digest),group in zip(FILES,['libs','asr','tts']):
        name=url.split('/')[-1]
        src=cache/name
        if not src.exists():
            urllib.request.urlretrieve('https://github.com/k2-fsa/sherpa-onnx/releases/download/'+url,src)
        if hashlib.sha256(src.read_bytes()).hexdigest().upper()!=digest:
            raise ValueError('Unexpected speech package: '+name)
        if group=='libs':
            (app/'libs').mkdir(exist_ok=True)
            shutil.copy(src,app/'libs/speech.aar')
            continue
        dest=app/'src/main/assets'/group
        dest.mkdir(parents=True,exist_ok=True)
        with tarfile.open(src) as archive:
            for item in archive:
                filename=item.name.split('/')[-1]
                if item.isfile() and filename in ['tokens.txt','model.int8.onnx','zh_CN-xiao_ya-medium.onnx','lexicon.txt','MODEL_CARD','number.fst','date.fst','phone.fst','LICENSE']:
                    with archive.extractfile(item) as r,(dest/filename).open('wb') as w:
                        shutil.copyfileobj(r,w)
