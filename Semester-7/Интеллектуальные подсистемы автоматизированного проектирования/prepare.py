"""Reproduce the 24-class task from the two original CIFAR-100 splits."""
from pathlib import Path
import hashlib, io, sys, urllib.request
import numpy as np
from PIL import Image
import pyarrow.parquet as pq

HASH = {'train':'694865d6b990e234804f01268586c41e88bcbbb75e20858432c05ad4081aca23',
        'test':'98776c529bb146a9c791229df74a5cf076be9b43d82dbbd334b6a7788d73dc68'}
FINE = [26,45,77,79,99]  # crab, lobster, snail, spider, worm

def relabel(coarse, fine):
    assert np.array_equal(np.unique(fine[coarse==13]), FINE)
    assert np.array_equal(np.isin(fine,FINE), coarse==13)
    y = coarse.astype(np.int32) - (coarse>13)
    for k,f in enumerate(FINE):
        y[fine==f] = 19+k
    return y

def read_split(folder,split):
    file=folder/(split+'.parquet')
    if not file.exists():
        url=f'https://huggingface.co/datasets/uoft-cs/cifar100/resolve/main/cifar100/{split}-00000-of-00001.parquet'
        urllib.request.urlretrieve(url,file)
    if hashlib.sha256(file.read_bytes()).hexdigest()!=HASH[split]:
        raise ValueError(f'Unexpected SHA-256 for {file}')
    data=pq.read_table(file)
    fine=data['fine_label'].to_numpy()
    y=relabel(data['coarse_label'].to_numpy(),fine)
    x=np.stack([np.asarray(Image.open(io.BytesIO(row['bytes'])).convert('RGB')) for row in data['img'].to_pylist()])
    assert x.shape==(len(y),32,32,3)
    return x,y,fine

if __name__=='__main__':
    folder=Path(sys.argv[1] if len(sys.argv)>1 else 'data')
    folder.mkdir(exist_ok=True,parents=True)
    x,y,fine=read_split(folder,'train')
    xt,yt,_=read_split(folder,'test')
    rng=np.random.default_rng(1400)
    # 50 validation images from each of the 100 original fine classes.
    idx=np.stack([rng.permutation(np.flatnonzero(fine==i)) for i in range(100)])
    tr=rng.permutation(idx[:,50:].flatten())
    va=rng.permutation(idx[:,:50].flatten())
    assert len(np.intersect1d(tr,va))==0
    for target,n in [(y[tr],450),(y[va],50),(yt,100)]:
        assert np.array_equal(np.bincount(target), [n*5]*19+[n]*5)
        print(len(target),np.bincount(target))
    np.savez(folder/'split.npz',x=x[tr],y=y[tr],xv=x[va],yv=y[va],xt=xt,yt=yt,tr=tr,va=va)
