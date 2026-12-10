import fs from 'node:fs';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const out='../evidence';const sleep=ms=>new Promise(r=>setTimeout(r,ms));
for(let i=0;i<70;i++){await Promise.all([fetch('http://localhost:18081/health'),fetch('http://localhost:18081/demo/fail')]);if(i%15===0)console.log('load seconds',i);await sleep(1000);}
const targets=await(await fetch('http://localhost:19090/api/v1/targets')).json();assert(targets.data.activeTargets.some(x=>x.health==='up'));
const alerts=await(await fetch('http://localhost:19090/api/v1/alerts')).json();assert(alerts.data.alerts.some(x=>x.labels.alertname==='PortalHighErrorRate'&&x.state==='firing'));
const queries={};for(const q of ['sum(rate(http_requests_total[1m]))','histogram_quantile(0.95,sum by(le)(rate(http_request_duration_seconds_bucket[1m])))','sum(rate(http_requests_total{code=~"5.."}[1m])) / sum(rate(http_requests_total[1m]))','dependency_up','app_info']){const d=await(await fetch('http://localhost:19090/api/v1/query?query='+encodeURIComponent(q))).json();assert.equal(d.status,'success');assert(d.data.result.length);queries[q]=d.data.result;}
fs.writeFileSync(out+'/monitor-results.json',JSON.stringify({executed_at:new Date().toISOString(),targets,alerts,queries},null,2));
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE||chromium.executablePath()});try{const page=await browser.newPage({viewport:{width:1440,height:1200}});await page.goto('http://localhost:13000/d/minor-portal/');await page.getByText('Запросы в секунду',{exact:true}).waitFor();await page.waitForTimeout(6000);await page.screenshot({path:out+'/05-grafana.png',fullPage:true});await page.goto('http://localhost:19090/targets');await page.waitForTimeout(1500);await page.screenshot({path:out+'/06-prometheus-targets.png',fullPage:true});await page.goto('http://localhost:19090/alerts');await page.waitForTimeout(1500);await page.screenshot({path:out+'/07-firing-alert.png',fullPage:true});}finally{await browser.close();}
console.log('Prometheus target up; all five queries nonempty; HighErrorRate firing; screenshots saved.');
