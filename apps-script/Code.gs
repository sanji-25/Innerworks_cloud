// InnerWorks cloud scheduler. Install Advanced YouTube service. Never paste credentials into source.
// Set CHANNEL_ID in the private Script Properties.
function props_(){return PropertiesService.getScriptProperties();}
function settings_(){
  const p=props_(), base=(p.getProperty('RENDER_URL')||'').replace(/\/$/,'');
  const secret=p.getProperty('RENDER_SECRET')||'';
  if(!/^https:\/\/[a-z0-9-]+\.onrender\.com$/i.test(base)||secret.length<32)throw new Error('Set RENDER_URL and RENDER_SECRET in Script Properties.');
  return {base:base,secret:secret,auto:p.getProperty('AUTO_PUBLISH')==='true'};
}
function day_(){return Utilities.formatDate(new Date(),'Asia/Kolkata','yyyy-MM-dd');}
function fetch_(path,method,payload){
  const c=settings_(),o={method:method||'get',headers:{Authorization:'Bearer '+c.secret},muteHttpExceptions:true,followRedirects:false,timeoutSeconds:120};
  if(payload!==undefined){o.payload=JSON.stringify(payload);o.contentType='application/json';}
  return UrlFetchApp.fetch(c.base+path,o);
}
function json_(r){
  const status=r.getResponseCode();if(status<200||status>=300)throw new Error('Render service HTTP '+status);
  return JSON.parse(r.getContentText());
}
function checkChannel(){
  const out=YouTube.Channels.list('id,snippet',{mine:true});
  const id=props_().getProperty('CHANNEL_ID');
  if(!id||!/^UC[\w-]{22}$/.test(id)||!(out.items||[]).some(c=>c.id===id))throw new Error('Wrong YouTube channel. Authorize InnerWorks, not another channel.');
  console.log('Authorized channel confirmed: InnerWorks');
}
function install(){
  checkChannel();settings_();stopTriggers_();
  ScriptApp.newTrigger('startDaily').timeBased().atHour(9).everyDays(1).inTimezone('Asia/Kolkata').create();
  ScriptApp.newTrigger('pollPending').timeBased().everyMinutes(5).create();
  props_().setProperty('RUN_ENABLED','true');
  console.log('Installed daily scheduler and poller. AUTO_PUBLISH remains false unless you explicitly enable it.');
}
function stopTriggers_(){
  ScriptApp.getProjectTriggers().filter(t=>['startDaily','pollPending'].includes(t.getHandlerFunction())).forEach(t=>ScriptApp.deleteTrigger(t));
}
function stopFactory(){
  props_().setProperty('RUN_ENABLED','false');stopTriggers_();
  console.log('Paused. Existing scheduled YouTube videos are unaffected.');
}
function lock_(f){
 const l=LockService.getScriptLock();if(!l.tryLock(1000))return;
 try{return f();}finally{l.releaseLock();}
}
function startDaily(){return lock_(function(){
  const p=props_(),cfg=settings_(),day=day_();
  if(p.getProperty('RUN_ENABLED')!=='true'||p.getProperty('PENDING')||p.getProperty('UPLOAD_UNCERTAIN')||p.getProperty('LAST_ATTEMPT')===day)return;
  // Default test mode allows one private upload, then pauses until owner enables automatic public release.
  if(!cfg.auto&&p.getProperty('LAST_VIDEO'))return;
  const used=JSON.parse(p.getProperty('USED_TOPICS')||'[]');
  p.setProperties({'PENDING':JSON.stringify({day:day,started:Date.now(),attempted:false,retried:false}),LAST_ATTEMPT:day});
  const r=fetch_('/jobs/'+day,'post',{used:used.slice(-350)});
  console.log('Generation request',r.getResponseCode()); // status will be checked by poller, no blind duplicate POST
});}
function pollPending(){return lock_(function(){
  const p=props_(),cfg=settings_();
  if(p.getProperty('RUN_ENABLED')!=='true'||p.getProperty('UPLOAD_UNCERTAIN'))return;
  const raw=p.getProperty('PENDING');if(!raw)return;
  const j=JSON.parse(raw);
  if(Date.now()-j.started>30*60*1000){p.deleteProperty('PENDING');throw new Error('Render timed out; skipped today.');}
  let r=fetch_('/jobs/'+j.day);
  if(r.getResponseCode()===404&&!j.retried){
    j.retried=true;p.setProperty('PENDING',JSON.stringify(j));
    fetch_('/jobs/'+j.day,'post',{used:JSON.parse(p.getProperty('USED_TOPICS')||'[]').slice(-350)});return;
  }
  const s=json_(r);
  if(s.state==='running')return;
  if(s.state==='failed'){p.deleteProperty('PENDING');throw new Error('Quality gate or render failed; no upload.');}
  if(s.state!=='ready')return;
  const m=s.metadata;
  if(!m||!m.topic_id||!m.title||m.title.length>100||!m.description||m.description.length>5000||m.bytes>20000000||m.seconds<20||m.seconds>61)throw new Error('Bad metadata');
  const used=JSON.parse(p.getProperty('USED_TOPICS')||'[]');
  if(used.includes(m.topic_id)){p.deleteProperty('PENDING');throw new Error('Duplicate topic blocked.');}
  checkChannel();
  const video=fetch_('/jobs/'+j.day+'/video');
  if(video.getResponseCode()!==200||!/^video\/mp4/i.test(video.getHeaders()['Content-Type']||video.getHeaders()['content-type']||''))throw new Error('Video download failed.');
  let blob=video.getBlob().setName('InnerWorks-'+j.day+'.mp4').setContentType('video/mp4');
  if(blob.getBytes().length!==m.bytes)throw new Error('Video size mismatch.');
  let status={privacyStatus:'private',selfDeclaredMadeForKids:false,containsSyntheticMedia:true};
  if(cfg.auto){
    const release=new Date(j.day+'T18:30:00+05:30');
    if(release.getTime()<Date.now()+30*60*1000)release.setTime(Date.now()+60*60*1000);
    status.publishAt=release.toISOString();
  }
  const body={snippet:{title:m.title,description:m.description,categoryId:'27',defaultLanguage:'en',tags:['Shorts','Curiosity','Science','Animation']},status:status};
  // Persist an uncertainty marker BEFORE an irreversible upload so a network failure cannot duplicate a post.
  p.setProperty('UPLOAD_UNCERTAIN',JSON.stringify({day:j.day,topic:m.topic_id}));
  const result=YouTube.Videos.insert(body,'snippet,status',blob);
  if(!result||!result.id)throw new Error('No video ID; verify Studio before resuming.');
  used.push(m.topic_id);
  p.setProperties({LAST_VIDEO:result.id,USED_TOPICS:JSON.stringify(used.slice(-350)),LAST_UPLOAD:new Date().toISOString()});
  p.deleteProperty('PENDING');p.deleteProperty('UPLOAD_UNCERTAIN');
  console.log('Uploaded '+result.id+' with status '+JSON.stringify(result.status||{}));
});}
// Only use this after inspecting the first private test in Studio, accepting the quality,
// verifying that free quotas are active, and explicitly deciding to enable daily public posts.
function enableAutopublish(){checkChannel();const p=props_();if(!p.getProperty('LAST_VIDEO')||p.getProperty('UPLOAD_UNCERTAIN'))throw new Error('Complete and inspect a private test first.');p.setProperty('AUTO_PUBLISH','true');console.log('Automatic scheduling enabled.');}
function pausePublishing(){props_().setProperty('AUTO_PUBLISH','false');}
