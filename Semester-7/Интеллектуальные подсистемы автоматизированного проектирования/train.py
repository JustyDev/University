"""Neural classifiers for CIFAR-100 variant 14 (Apple Silicon, MLX)."""
import sys,time,json,math,platform
from pathlib import Path
import numpy as np
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten

# type, width, optimizer, initial LR, loss weight exponent, epochs, cosine, augmentation
CONFIG={
 'MLP':('mlp',256,'adamw',.001,0,8,False,False),
 'CNN':('conv',32,'adamw',.002,0,8,False,False),
 'CNN_W':('conv',32,'adamw',.002,.7,8,False,False),
 'CNN_SGD':('conv',32,'sgd',.04,.7,8,False,False),
 'CNN_COS':('conv',32,'adamw',.002,.7,8,True,False),
 'Deep':('deep',48,'adamw',.002,.7,18,True,True)}
BATCH=256
SEED=1414

def network(kind,w):
    if kind=='mlp':
        return nn.Sequential((lambda x: x.reshape(x.shape[0], -1)),nn.Linear(3072,w),nn.ReLU(),nn.Dropout(.3),nn.Linear(w,24))
    layers=[]
    c=3
    for i,k in enumerate([w,w*2,w*4]):
        layers.extend([nn.Conv2d(c,k,3,padding=1,bias=False),nn.BatchNorm(k),nn.ReLU()])
        if kind=='deep':
            layers.extend([nn.Conv2d(k,k,3,padding=1,bias=False),nn.BatchNorm(k),nn.ReLU()])
        layers.append(nn.MaxPool2d(2,2))
        c=k
    layers.extend([nn.AvgPool2d(2,2),(lambda x: x.reshape(x.shape[0], -1)),nn.Dropout(.25),nn.Linear(4*c,24)])
    return nn.Sequential(*layers)

def metrics(y,p):
    m=np.bincount(y*24+p,minlength=576).reshape(24,24)
    tp=m.diagonal()
    f=2*tp/np.maximum(1,m.sum(0)+m.sum(1))
    return dict(accuracy=float(tp.sum()/len(y)),macro_f1=float(f.mean()),rare_f1=float(f[19:].mean()),
                confusion=m.tolist())

def predict(model,x):
    model.eval()
    return np.concatenate([np.array(mx.argmax(model(x[i:i+512]),axis=1)) for i in range(0,len(x),512)]).astype(np.int32)

def train(name,data,out):
    kind,w,opt,lr,power,epochs,cos,aug=CONFIG[name]
    mx.random.seed(SEED)
    rng=np.random.default_rng(SEED)
    mx.clear_cache()
    mx.reset_peak_memory()
    x,y,xv,yv,xt,yt=data
    model=network(kind,w)
    mx.eval(model.parameters())
    count=sum(a.size for _,a in tree_flatten(model.trainable_parameters()))
    optimizer=optim.AdamW(lr,weight_decay=.001) if opt=='adamw' else optim.SGD(lr,momentum=.9,weight_decay=.0005)
    freq=np.bincount(y)/len(y)
    weights=freq**(-power)
    weights=mx.array((weights/(weights@freq)).astype('float32'))
    def loss(model,xb,yb):
        return mx.mean(nn.losses.cross_entropy(model(xb),yb)*weights[yb])
    step=nn.value_and_grad(model,loss)
    best=-1
    history=[]
    checkpoint=out/(name+'.safetensors')
    labels=mx.array(y)
    start=time.perf_counter()
    for epoch in range(epochs):
        rate=lr*(.05+.95*(1+math.cos(math.pi*epoch/(epochs-1)))/2) if cos else lr
        optimizer.learning_rate=rate
        model.train()
        order=rng.permutation(len(y)).astype('int32')
        total=0.
        for i in range(0,len(y),BATCH):
            idx=mx.array(order[i:i+BATCH])
            xb=x[idx]
            if aug:
                xb=mx.where(mx.random.uniform(shape=(len(idx),1,1,1))<.5,xb[:,:,::-1,:],xb)
                a,b=rng.integers(0,7,2).tolist()
                xb=mx.pad(xb,[(0,0),(3,3),(3,3),(0,0)])[:,a:a+32,b:b+32,:]
            val,grads=step(model,xb,labels[idx])
            optimizer.update(model,grads)
            mx.eval(model.state,optimizer.state,val)
            total+=val.item()*len(idx)
        v=metrics(yv,predict(model,xv))
        history.append(dict(epoch=epoch+1,lr=rate,loss=total/len(y),val_f1=v['macro_f1'],val_acc=v['accuracy'],seconds=time.perf_counter()-start))
        if v['macro_f1']>best:
            best=v['macro_f1']; chosen=epoch+1;model.save_weights(str(checkpoint))
        print(name,epoch+1,round(v['macro_f1'],4),round(v['rare_f1'],4),round(history[-1]['seconds'],1),flush=True)
    elapsed=time.perf_counter()-start
    peak=mx.get_peak_memory()
    model.load_weights(str(checkpoint))
    mx.eval(model.parameters())
    result=dict(name=name,config=CONFIG[name],params=count,epoch=chosen,seconds=elapsed,peak_mib=peak/2**20,history=history)
    for split,xx,yy in [('train',x,y),('val',xv,yv),('test',xt,yt)]:
        tic=time.perf_counter()
        pred=predict(model,xx)
        result[split]=metrics(yy,pred)
        result[split]['seconds']=time.perf_counter()-tic
        if split=='test':
            np.save(out/(name+'.npy'),pred)
    assert abs(result['val']['macro_f1']-best)<1e-5
    (out/(name+'.json')).write_text(json.dumps(result,indent=1))
    print(name,'TEST',result['test']['macro_f1'],flush=True)

if __name__=='__main__':
    folder=Path(sys.argv[1] if len(sys.argv)>1 else 'data')
    out=Path('results');out.mkdir(exist_ok=True)
    with np.load(folder/'split.npz') as z:
        mean=z['x'].mean((0,1,2),dtype=np.float64)/255
        sd=z['x'].std((0,1,2),dtype=np.float64)/255
        (out/'normalization.json').write_text(json.dumps(dict(mean=mean.tolist(),std=sd.tolist())))
        def normalize(x):
            return (mx.array(x).astype(mx.float32)/255-mx.array(mean.tolist()))/mx.array(sd.tolist())
        data=normalize(z['x']),z['y'],normalize(z['xv']),z['yv'],normalize(z['xt']),z['yt']
    mx.eval(*data[::2])
    print(mx.default_device(),flush=True)
    for name in sys.argv[2:] or CONFIG:
        train(name,data,out)
