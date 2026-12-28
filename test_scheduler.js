const vm = require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict');
const values={RENDER_URL:'https://innerworks-cloud.onrender.com',RENDER_SECRET:'test-key-1234567890123456789012345678',RUN_ENABLED:'true',CHANNEL_ID:'UCabcdefghijklmnopqrstuv'};
const p={getProperty:k=>values[k]||null,setProperty:(k,v)=>{values[k]=v;return p;},setProperties:o=>{Object.assign(values,o);return p;},deleteProperty:k=>delete values[k]};
let posted=0,uploads=0,failUpload=false,wrong=false;
const response=(status,obj)=>({getResponseCode:()=>status,getContentText:()=>JSON.stringify(obj),getHeaders:()=>({'Content-Type':'video/mp4'}),getBlob:()=>({setName(){return this;},setContentType(){return this;},getBytes(){return [1,2,3];}})});
const ctx={PropertiesService:{getScriptProperties:()=>p},Utilities:{formatDate:()=> '2026-12-28'},LockService:{getScriptLock:()=>({tryLock:()=>true,releaseLock(){}})},console,
UrlFetchApp:{fetch(url,o){if(o.method==='post'){posted++;return response(202,{state:'running'})}if(url.endsWith('/video'))return response(200,{});return response(200,{state:'ready',metadata:{topic_id:'test',title:'Original test video title',description:'Source-backed test',bytes:3,seconds:25}})}},
YouTube:{Channels:{list:()=>({items:[{id:wrong?'other':'UCabcdefghijklmnopqrstuv'}]})},Videos:{insert:(body)=>{assert.equal(body.status.privacyStatus,'private');assert.equal(body.status.publishAt,undefined);uploads++;if(failUpload)throw Error('network interrupted');return {id:'test-video',status:{privacyStatus:'private'}}}}}};
vm.createContext(ctx);vm.runInContext(fs.readFileSync('apps-script/Code.gs','utf8'),ctx);
ctx.startDaily();ctx.startDaily();assert.equal(posted,1);
wrong=true;assert.throws(()=>ctx.pollPending(),/Wrong YouTube channel/);assert.equal(uploads,0);wrong=false;
ctx.pollPending();assert.equal(uploads,1);assert.equal(values.LAST_VIDEO,'test-video');assert.equal(values.PENDING,undefined);assert.equal(values.UPLOAD_UNCERTAIN,undefined);
ctx.startDaily();assert.equal(posted,1);
delete values.LAST_VIDEO;delete values.LAST_ATTEMPT;delete values.USED_TOPICS;ctx.startDaily();failUpload=true;
assert.throws(()=>ctx.pollPending(),/network interrupted/);assert.ok(values.UPLOAD_UNCERTAIN);ctx.pollPending();assert.equal(uploads,2);
console.log('Scheduler tests passed: idempotent, correct channel, private first, uncertain upload stops.');
