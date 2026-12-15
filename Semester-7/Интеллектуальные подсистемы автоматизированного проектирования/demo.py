"""Bundle models, class-level scores and held-out examples into an offline HTML."""
import json,base64,sys
from pathlib import Path
import numpy as np
labels='Водные млекопитающие|Рыбы|Цветы|Пищевые ёмкости|Фрукты и овощи|Электроприборы|Домашняя мебель|Насекомые|Крупные хищники|Уличные сооружения|Природные ландшафты|Крупные всеядные и травоядные|Средние млекопитающие|Люди|Рептилии|Мелкие млекопитающие|Деревья|Транспорт 1|Транспорт 2|Краб|Омар|Улитка|Паук|Червь'.split('|')
R=Path('results')
names=['MLP','CNN','CNN_W','CNN_SGD','CNN_COS','Focal','Deep']
def results():
    return [json.loads((R/(n+'.json')).read_text()) for n in names if (R/(n+'.json')).exists()]
def b64(data):return base64.b64encode(data).decode()
if __name__=='__main__':
    data=np.load(Path(sys.argv[1] if len(sys.argv)>1 else 'data')/'split.npz')
    x,y=data['xt'],data['yt']
    records=results()
    best=max(records,key=lambda r:r['val']['macro_f1'])
    weights={r['name']:b64((R/(r['name']+'.safetensors')).read_bytes()) for r in records}
    ids=[int(i) for j in range(24) for i in np.flatnonzero(y==j)[:8]]
    samples=[dict(id=i,y=int(y[i]),pixels=b64(x[i].tobytes())) for i in ids]
    for r in records:
        pred=np.load(R/(r['name']+'.npy'))
        assert np.array_equal(np.bincount(24*y+pred,minlength=576).reshape(24,24),r['test']['confusion'])
        r['examples']=pred[ids].tolist()
    bundle=dict(labels=labels,models=records,best=best['name'],weights=weights,samples=samples,
                stats=json.loads((R/'normalization.json').read_text()))
    template=Path('template.html').read_text()
    Path('demo.html').write_text(template.replace('/*INFERENCE*/',Path('infer.js').read_text()).replace('/*DATA*/',json.dumps(bundle,ensure_ascii=False,separators=(',',':'))))
