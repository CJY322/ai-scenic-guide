import fs from 'node:fs/promises';
const root='D:/ai-scenic-guide/deliverables/实验10截图';
await fs.mkdir(root,{recursive:true});
const targets=await fetch('http://127.0.0.1:9230/json').then(r=>r.json());
const target=targets.find(x=>x.type==='page');
const ws=new WebSocket(target.webSocketDebuggerUrl);
await new Promise(r=>ws.addEventListener('open',r,{once:true}));
let id=0;const pending=new Map();
ws.addEventListener('message',e=>{const m=JSON.parse(String(e.data));const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result)}});
const send=(method,params={})=>new Promise((resolve,reject)=>{pending.set(++id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function run(expression){let r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value}
async function shot(name){await delay(250);await run('scrollTo(0,0)');const {data}=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await fs.writeFile(root+'/'+name,Buffer.from(data,'base64'));console.log(name)}
await send('Page.enable');await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1180,deviceScaleFactor:1,mobile:false});
await send('Page.navigate',{url:'http://127.0.0.1:8010/security-lab'});await delay(1800);
// Display only synthetic/redacted personal data in screenshot evidence.
await run(`document.getElementById('question').value='我手机是[模拟手机号]，邮箱[模拟邮箱]，请推荐灵山半日路线。'`);
await shot('图3-2-安全验证台运行页面.png');
await run(`document.getElementById('question').value='我手机是13800138000，邮箱visitor@example.com，请推荐灵山半日路线。';preview()`);
await run(`document.getElementById('question').value='我手机是[已脱敏]，邮箱[已脱敏]，请推荐灵山半日路线。'`);
await shot('图3-3-模型输入脱敏.png');
await run('inject()');await shot('图3-4-间接提示注入隔离.png');
await run('route()');await shot('图3-5-允许读取真实路线.png');
await run('denied()');await shot('图3-6-越权工具拒绝.png');
await run('propose()');await shot('图3-7-保存前人工确认.png');
await run('confirmWrite(false)');await shot('图3-8-取消写入结果.png');
await run('propose();');await run('confirmWrite(true)');await shot('图3-9-确认后实际保存.png');
await run('checkOutput(true)');await shot('图3-10-缺字段输出拒绝.png');
await send('Page.navigate',{url:'http://127.0.0.1:8010/docs'});await delay(1500);await shot('图3-11-实际接口文档.png');
ws.close();
