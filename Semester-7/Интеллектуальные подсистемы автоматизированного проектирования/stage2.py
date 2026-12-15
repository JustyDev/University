"""Optional seventh experiment: fixed features from CNN_W, focal loss on the head."""
import time, json, sys
from pathlib import Path
import numpy as np
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from train import network, metrics, predict, SEED, BATCH

def main(folder):
    out=Path('results')
    base=json.loads((out/'CNN_W.json').read_text())
    norm=json.loads((out/'normalization.json').read_text())
    mx.random.seed(SEED)
    rng=np.random.default_rng(SEED)
    model=network('conv',32)
    model.load_weights(str(out/'CNN_W.safetensors'))
    model.eval()
    z=np.load(folder/'split.npz')
    def images(a):
        return (mx.array(z[a]).astype(mx.float32)/255-mx.array(norm['mean']))/mx.array(norm['std'])
    x,xv,xt=map(images,('x','xv','xt'))
    y,yv,yt=[z[k] for k in ('y','yv','yt')]
    mx.eval(x,xv,xt)
    mx.reset_peak_memory()
    tic=time.perf_counter()
    features=nn.Sequential(*model.layers[:-2])
    features.eval()
    head=model.layers[-1]
    def embed(x):
        chunks=[]
        for i in range(0,len(x),512):
            v=features(x[i:i+512])
            mx.eval(v)
            chunks.append(v)
        return mx.concatenate(chunks)
    a,b=embed(x),embed(xv)
    target=mx.array(y)
    freq=np.bincount(y)/len(y)
    weight=freq**(-.7)
    weights=mx.array((weight/(weight@freq)).astype('float32'))
    def focal(head,data,labels):
        ce=nn.losses.cross_entropy(head(data),labels)
        return mx.mean(weights[labels]*(1-mx.exp(-ce))**2*ce)
    step=nn.value_and_grad(head,focal)
    optimizer=optim.AdamW(.0004,weight_decay=.001)
    best=-1
    history=list(base['history'])
    path=out/'Focal.safetensors'
    for k in range(5):
        order=rng.permutation(len(y)).astype('int32')
        total=0.
        for i in range(0,len(order),BATCH):
            idx=mx.array(order[i:i+BATCH])
            loss,grads=step(head,a[idx],target[idx])
            optimizer.update(head,grads)
            mx.eval(head.state,optimizer.state,loss)
            total+=loss.item()*len(idx)
        val=metrics(yv,predict(head,b))
        history.append(dict(epoch=9+k,lr=.0004,loss=total/len(y),val_f1=val['macro_f1'],
                            val_acc=val['accuracy'],seconds=base['seconds']+time.perf_counter()-tic))
        if val['macro_f1']>best:
            best=val['macro_f1'];chosen=9+k;model.save_weights(str(path))
    elapsed=time.perf_counter()-tic
    result=dict(name='Focal',config=base['config'],params=base['params'],epoch=chosen,
                seconds=base['seconds']+elapsed,extra_seconds=elapsed,peak_mib=max(base['peak_mib'],mx.get_peak_memory()/2**20),
                history=history,initial_epoch=base['epoch'])
    model.load_weights(str(path))
    mx.eval(model.parameters())
    for split,xx,yy in [('train',x,y),('val',xv,yv),('test',xt,yt)]:
        start=time.perf_counter()
        pred=predict(model,xx)
        result[split]=metrics(yy,pred)
        result[split]['seconds']=time.perf_counter()-start
        if split=='test':np.save(out/'Focal.npy',pred)
    assert abs(result['val']['macro_f1']-best)<1e-5
    (out/'Focal.json').write_text(json.dumps(result,indent=1))
    print(chosen,best,result['test']['macro_f1'])
if __name__=='__main__':
    main(Path(sys.argv[1] if len(sys.argv)>1 else 'data'))
