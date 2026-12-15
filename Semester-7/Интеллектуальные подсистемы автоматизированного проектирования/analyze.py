"""Cross-check metrics and generate illustrations and CSVs from real predictions."""
from demo import R, labels, results
import numpy as np
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import f1_score,accuracy_score
import sys,csv
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,
                     'axes.spines.left':False,'axes.spines.bottom':False,'text.color':'#122e44',
                     'axes.labelcolor':'#122e44','axes.axisbelow':True})
out=Path('figures');out.mkdir(exist_ok=True)
def save(file):
    plt.savefig(out/file,dpi=180,bbox_inches='tight',pad_inches=.09)
    plt.close()
z=np.load(Path(sys.argv[1] if len(sys.argv)>1 else 'data')/'split.npz')
y=z['yt']
assert len(np.unique(np.r_[z['tr'],z['va']]))==50000
records=results()
best=max(records,key=lambda r:r['val']['macro_f1'])
print('Validation winner:',best['name'])
colors=['#667991','#317bbb','#da6927','#9452a1','#9a7627','#c44d72','#007966']
with (R/'summary.csv').open('w',newline='') as f,(R/'classes.csv').open('w',newline='') as g,(R/'epochs.csv').open('w',newline='') as h:
    totals,classes,epochs=map(csv.writer,(f,g,h))
    totals.writerow('model params epoch train_seconds peak_mib split accuracy macro_f1 rare_f1 prediction_seconds'.split())
    classes.writerow('model split id class support tp predicted precision recall f1'.split())
    epochs.writerow('model epoch lr loss val_f1 val_acc seconds'.split())
    for r in records:
        name=r['name']
        for e in r['history']:
            epochs.writerow([name]+[e[k] for k in ('epoch','lr','loss','val_f1','val_acc','seconds')])
        pred=np.load(R/(name+'.npy'))
        assert len(pred)==10000
        assert np.isclose(f1_score(y,pred,average='macro'),r['test']['macro_f1'])
        assert np.isclose(accuracy_score(y,pred),r['test']['accuracy'])
        assert np.isclose(f1_score(y,pred,average='macro',labels=list(range(19,24))),r['test']['rare_f1'])
        for split,n in [('train',450),('val',50),('test',100)]:
            s=r[split];m=np.array(s['confusion'])
            assert np.array_equal(m.sum(1),[5*n]*19+[n]*5)
            tp=m.diagonal();tr=m.sum(1);pr=m.sum(0);f1=2*tp/(tr+pr)
            assert np.isclose(f1.mean(),s['macro_f1'])
            assert np.isclose(tp.sum()/m.sum(),s['accuracy'])
            assert np.isclose(f1[19:].mean(),s['rare_f1'])
            totals.writerow([name,r['params'],r['epoch'],r['seconds'],r['peak_mib'],split,s['accuracy'],s['macro_f1'],s['rare_f1'],s['seconds']])
            for i,label in enumerate(labels):
                classes.writerow([name,split,i,label,tr[i],tp[i],pr[i],tp[i]/max(1,pr[i]),tp[i]/tr[i],f1[i]])
fig,ax=plt.subplots(figsize=(9,4.2))
for r,color in zip(records,colors):
    h=r['history'];e=r['epoch']
    ax.plot([v['epoch'] for v in h],[v['val_f1'] for v in h],color=color,lw=2,label=r['name'],ls='--' if r['name']=='Focal' else '-')
    ax.scatter(e,h[e-1]['val_f1'],s=42,color=color,zorder=3)
ax.set(xlabel='Эпоха',ylabel='Macro-F1',xticks=range(1,19),ylim=(.1,.8))
ax.grid(axis='y',color='#d8e2ea');ax.legend(frameon=False,ncol=4,loc='lower right',fontsize=9)
save('curves.png')
fig,ax=plt.subplots(figsize=(9,4.5))
ys=np.arange(len(records))
for k,offset,color,title in [('macro_f1',-.18,'#13597a','Все 24 класса'),('rare_f1',.18,'#dc792f','Пять беспозвоночных')]:
    bars=ax.barh(ys+offset,[r['test'][k] for r in records],.32,color=color,label=title)
    ax.bar_label(bars,fmt='%.3f',padding=4,fontsize=9)
ax.set(yticks=ys,yticklabels=[r['name'] for r in records],xlim=(0,.85),xlabel='Среднее F1 на тестовой выборке')
ax.invert_yaxis();ax.legend(loc='upper right',frameon=False,fontsize=9)
save('compare.png')
m=np.array(best['test']['confusion'])
fig,ax=plt.subplots(figsize=(10.2,8.6))
rec=100*m/m.sum(1,keepdims=True)
ax.imshow(rec,cmap='Blues',vmin=0,vmax=100)
for i,j in zip(*np.where(rec>=4)):
    ax.text(j,i,str(round(rec[i,j])),ha='center',va='center',fontsize=8,color='white' if rec[i,j]>=55 else '#163850')
ax.set(xticks=range(24),yticks=range(24),yticklabels=[f'{i}  {v}' for i,v in enumerate(labels)],xlabel='Номер предсказанного класса')
ax.tick_params(length=0,labelsize=9);ax.axhline(18.5,color='#cc742d',lw=1);ax.axvline(18.5,color='#cc742d',lw=1)
save('confusion.png')
fig,axes=plt.subplots(5,6,figsize=(9,7))
for i,row in enumerate(axes):
    ids=np.flatnonzero(y==19+i)
    for ax,j in zip(row,ids[:6]):
        ax.imshow(z['xt'][j],interpolation='nearest')
        ax.set(xticks=[],yticks=[])
    row[0].set_ylabel(labels[19+i],rotation=0,ha='right',va='center',labelpad=9)
save('data.png')
pred=np.load(R/(best['name']+'.npy'))
fig,axes=plt.subplots(5,4,figsize=(9,8.5))
short=['Водн. млекоп.','Рыбы','Цветы','Ёмкости','Фрукты, овощи','Приборы','Мебель','Насекомые','Хищники','Сооружения','Ландшафты','Травояд. и др.','Средн. млекоп.','Люди','Рептилии','Мелк. млекоп.','Деревья','Транспорт 1','Транспорт 2']+labels[19:]
x=z['xt']
for i,row in enumerate(axes):
    mask=y==19+i
    ids=np.r_[np.flatnonzero(mask&(pred==y))[:2],np.flatnonzero(mask&(pred!=y))[:2]]
    for ax,j in zip(row,ids):
        ax.imshow(x[j],interpolation='nearest');ax.set(xticks=[],yticks=[])
        ax.set_xlabel(f'{j} · {short[pred[j]]}',fontsize=9,color='#067767' if pred[j]==y[j] else '#a44317')
    row[0].set_ylabel(labels[19+i],rotation=0,ha='right',va='center',labelpad=9)
fig.subplots_adjust(hspace=.37,wspace=.04)
save('examples.png')
