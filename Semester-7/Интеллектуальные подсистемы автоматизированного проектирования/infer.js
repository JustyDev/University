// CPU inference on one RGB image. Layout: NHWC without the batch dimension.
// MLX stores convolutions as [output, kernel_y, kernel_x, input].
function unpack(b64) {
  const bytes=Uint8Array.from(atob(b64),x=>x.charCodeAt(0));
  const start=8+Number(new DataView(bytes.buffer).getBigUint64(0,true));
  const header=JSON.parse(new TextDecoder().decode(bytes.slice(8,start)));
  const params={},raw=bytes.slice(start).buffer;
  for(const [key,value] of Object.entries(header)) {
    if(key==='__metadata__') continue;
    if(value.dtype!=='F32') throw Error(value.dtype);
    params[key]=new Float32Array(raw,value.data_offsets[0],
       (value.data_offsets[1]-value.data_offsets[0])/4);
  }
  return params;
}

function infer(rgb,p,stats,kind) {
  let x=Float32Array.from(rgb,(v,i)=>(v/255-stats.mean[i%3])/stats.std[i%3]);
  const param=(n,s)=>p['layers.'+n+'.'+s];
  function dense(index,input) {
    const w=param(index,'weight'), y=param(index,'bias').slice();
    for(let i=0;i<y.length;i++) {
      let sum=y[i];
      for(let j=0;j<input.length;j++) sum+=input[j]*w[i*input.length+j];
      y[i]=sum;
    }
    return y;
  }
  let size=32,c=3,n=0;
  function pool(max) {
    const y=new Float32Array(size*size*c/4);
    let dst=0;
    for(let i=0;i<size;i+=2) for(let j=0;j<size;j+=2) for(let k=0;k<c;k++) {
      const t=(i*size+j)*c+k, b=t+c*size;
      y[dst++]=max?Math.max(x[t],x[t+c],x[b],x[b+c]):(x[t]+x[t+c]+x[b]+x[b+c])/4;
    }
    x=y;size/=2;
  }
  if(kind==='mlp') {
    x=dense(4,dense(1,x).map(v=>Math.max(0,v)));
  } else {
    for(let level=0;level<3;level++) {
      for(let block=0;block<(kind==='deep'?2:1);block++){
        const w=param(n,'weight'), b=param(n+1,'bias'), g=param(n+1,'weight'),
          m=param(n+1,'running_mean'), v=param(n+1,'running_var');
        const y=new Float32Array(size*size*b.length);
        for(let k=0;k<b.length;k++) {
          const scale=g[k]/Math.sqrt(v[k]+1e-5);
          for(let i=0;i<size;i++) for(let j=0;j<size;j++) {
            let sum=0;
            for(let u=Math.max(-i,-1);u<=Math.min(1,size-i-1);u++) {
              const first=Math.max(-1,-j);
              let a=((i+u)*size+j+first)*c;
              let h=(9*k+3*(u+1)+first+1)*c;
              const stop=a+(Math.min(1,size-j-1)-first+1)*c;
              while(a<stop) sum+=x[a++]*w[h++];
            }
            y[(i*size+j)*b.length+k]=Math.max(0,(sum-m[k])*scale+b[k]);
          }
        }
        x=y;c=b.length;n+=3;
      }
      pool(true);n++;
    }
    pool(false);x=dense(n+3,x);
  }
  const hi=Math.max(...x),exp=Array.from(x,v=>Math.exp(v-hi)),total=exp.reduce((a,b)=>a+b);
  return exp.map(v=>v/total);
}
