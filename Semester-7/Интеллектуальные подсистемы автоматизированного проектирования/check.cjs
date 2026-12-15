// Test the offline demo against predictions made directly by MLX.
const fs=require('node:fs');
const html=fs.readFileSync('demo.html','utf8');
const script=html.split('<script>')[1].split('</script>')[0];
new Function(script);
const {D,infer,unpack}=new Function(script.split('const el=id')[0]+';return {D,infer,unpack}')();
for(const model of D.models){
 const p=unpack(D.weights[model.name]);
 let tested=0;
 for(let i=0;i<D.samples.length;i+=Number(process.argv[2]||8)){
   const sample=D.samples[i];
   const scores=infer(Uint8Array.from(atob(sample.pixels),c=>c.charCodeAt(0)),p,D.stats,model.config[0]);
   const id=scores.indexOf(Math.max(...scores));
   if(id!==model.examples[i])throw Error(model.name+' sample '+i+' got '+id+' expected '+model.examples[i]);
   tested++;
 }
 console.log(model.name,tested+' OK');
}
