'use strict';
let studyPoll;
const statuses={pending:'等待处理',running:'正在处理',success:'已完成',failed:'处理失败'};
function stopStudyPolling(){clearTimeout(studyPoll);}
function pollStudy(callback,delayMs=3000){
  stopStudyPolling();
  const scope=viewScope();
  studyPoll=setTimeout(async()=>{
    if(!state.user||!sameView(scope))return;
    try{await callback();}
    catch(e){if(sameView(scope))toast(e.message);}
  },delayMs);
}
function renderNoCourse(){$('#workspace').innerHTML=heading('01','我的课程','')+'<section class="panel empty"><strong>暂无课程</strong><button class="btn" data-action="new-course">＋ 创建课程</button></section>';}
async function enterRoomObject(button){
  const world=button.closest('.room-world'),view=button.dataset.view;
  if(!world||world.dataset.traveling==='true')return;
  if(globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches){await navigate(view);return;}
  const bounds=world.getBoundingClientRect(),target=button.getBoundingClientRect();
  world.style.setProperty('--room-origin-x',((target.left+target.width/2-bounds.left)/bounds.width*100)+'%');
  world.style.setProperty('--room-origin-y',((target.top+target.height/2-bounds.top)/bounds.height*100)+'%');
  world.dataset.target=view;world.dataset.traveling='true';world.setAttribute('aria-busy','true');
  await new Promise(resolve=>setTimeout(resolve,view==='chat'?1900:1550));
  if(world.isConnected&&state.view==='room')await navigate(view);
}
function renderRoomHome(){
  const imageLoading=globalThis.mobileStudy?.enabled()?' loading="lazy"':'';
  $('#workspace').innerHTML=`<section class="room-home" aria-labelledby="room-home-title">
    <header class="room-home-heading"><div><span>欢迎来到你的学习空间</span><h1 id="room-home-title">${esc(state.course?.name||'我的书房')}</h1><p>点选书房中的物件，继续你的学习。</p></div></header>
    <div class="room-world" role="group" aria-label="书房互动场景">
      <div class="room-art">
      <img src="/static/study-room-illustration.png" alt="暖色木质书房：书架、书桌、画架与镜子" width="1672" height="941"${imageLoading}>
      <div class="room-open-background" aria-hidden="true"></div>
      <button type="button" class="room-hotspot hotspot-books" data-action="navigate" data-view="materials" aria-label="打开书架：课程资料"><span>课程资料</span></button>
      <button type="button" class="room-hotspot hotspot-desk" data-action="navigate" data-view="chat" aria-label="打开窗户：学习问答"><i class="room-window-leaf room-window-left" aria-hidden="true"></i><i class="room-window-leaf room-window-right" aria-hidden="true"></i><span>学习问答</span></button>
      <button type="button" class="room-hotspot hotspot-notebook" data-action="navigate" data-view="notebook" aria-label="翻开书房里的笔记：知识整理"><img src="/static/room-notebook.png" alt=""${imageLoading}><span>知识整理</span></button>
      <button type="button" class="room-hotspot hotspot-growth" data-action="navigate" data-view="growth" aria-label="查看画架上的成长记录：成长中心"><svg class="room-growth-ink" viewBox="0 0 100 100" aria-hidden="true"><path d="M15 18H72 M15 26H53 M15 79H83 M19 73V42"/><path d="M22 70 Q34 64 43 59 T60 48 T78 35"/><circle cx="22" cy="70" r="2"/><circle cx="43" cy="59" r="2"/><circle cx="60" cy="48" r="2"/><circle cx="78" cy="35" r="2"/></svg><span>成长中心</span></button>
      <button type="button" class="room-hotspot hotspot-easel" data-action="navigate" data-view="practice-center" aria-label="查看书桌上的白纸：题库练习"><span>题库练习</span></button>
      <button type="button" class="room-hotspot hotspot-mirror" data-action="navigate" data-view="history" aria-label="走近镜子：学习记忆"><i class="mirror-vortex" aria-hidden="true"></i><span>学习记忆</span></button>
      </div>
    </div>
    <div class="room-accessible-links" aria-label="书房快捷入口"><button data-action="navigate" data-view="chat">学习问答</button><button data-action="navigate" data-view="materials">课程资料</button><button data-action="navigate" data-view="notebook">知识整理</button><button data-action="navigate" data-view="growth">成长中心</button><button data-action="navigate" data-view="practice-center">题库练习</button><button data-action="navigate" data-view="history">学习记忆</button></div>
  </section>${globalThis.mobileStudy?.room()||''}`;
}
async function switchCourse(id,view='chat',params={},mode='push'){
  if(state.busy){if($('#course-select'))$('#course-select').value=state.course?.id||'';toast('请等待当前回答完成');return;}
  void globalThis.growthPresence?.stop();
  saveChatDraft();stopStudyPolling();state.courseEpoch=(state.courseEpoch||0)+1;state.historyReturnCourse=null;
  if($('#modal').open)$('#modal').close();
  state.course=state.courses.find(c=>c.id===Number(id))||null;
  globalThis.growthPresence?.start();
  try{if(state.course)sessionStorage.setItem('study:course:'+state.user.id,String(state.course.id));}catch{}
  document.body?.classList.remove('menu-open');
  Object.assign(state,{pendingMessage:null,pendingAttachments:[],cid:null,anchorId:null,points:[],messages:[],messagePage:1,messageTotal:0,conversations:[],bank:null,question:null,preview:null,draftKey:null,draftText:null,assessment:null,recommendationData:null,page:1,materialTab:'all',materialPage:1,materialItems:[]});
  state.courseLibrary=null;
  state.courseLoading=true;
  const scope=beginView(view);
  savePageHistory(view,view==='chat'?chatPage(params):params,mode);
  shell();
  $('#workspace').innerHTML='<div class="loading">正在读取课程…</div>';
  try{
    if(state.course){
      if(state.course.name==='数据库系统概论'){
        try{const library=await post(`/courses/${state.course.id}/builtin-library`,{});if(!sameView(scope))return;state.courseLibrary=library;}
        catch(error){if(!sameView(scope))return;toast('预置资料暂未加载：'+error.message);}
      }
      const points=await api('/knowledge-points');
      if(!sameView(scope))return;
      state.points=points;
      await refreshConversations();
    }
  }catch(error){
    if(sameView(scope)){state.courseLoading=false;shell();renderNavigationError(error);}
    return;
  }
  if(!sameView(scope))return;
  state.courseLoading=false;
  await navigate(view,params,'none');
}
function courseWelcome(){
  const topic=state.points[0]?.name;
  const database=state.course?.name==='数据库系统概论';
  const prompts=database?[
    ['第三范式与 BCNF','结合函数依赖举例','第三范式和 BCNF 有什么区别？请结合函数依赖和具体例子说明。'],
    ['练习 SQL 查询','连接查询与分组统计','请用学生、课程和选课关系，讲解 JOIN 与 GROUP BY 的用法。']
  ]:[
    [topic?'了解'+topic:'制定学习计划','',topic?'什么是'+topic+'？请用一个具体例子解释。':'请帮我规划这门课程的学习方法。'],
    ['举个例子','','请结合这门课程的实际例子，解释一个核心概念，并指出常见误区。']
  ];
  const chapterCount=new Set(state.points.map(p=>p.chapter).filter(Boolean)).size;
  const contents=[chapterCount?`${chapterCount} 章`:'',`${state.points.length} 个知识点`].filter(Boolean).join(' · ');
  return `<div class="course-opening">
    <div class="course-cover"><div class="course-title"><h2>${esc(state.course?.name||'课程')}</h2><button data-action="navigate" data-view="notebook" aria-label="查看课程知识点，${contents}">${contents} ${icon('arrow')}</button>${database?`<button class="schema-prompt" data-action="prompt" data-text="请用学生选课的例子解释多对多联系，以及如何把它转换成关系表。">问学生选课关系 ${icon('arrow')}</button>`:''}</div><study-demo class="course-demo" role="region" aria-label="学习助手跨课程功能演示"></study-demo></div>
    <div class="question-index">
      <h3>开始提问</h3>
      ${prompts.map(([title,hint,text])=>`<button class="question-link" data-action="prompt" data-text="${esc(text)}"><strong>${esc(title)}</strong>${hint?`<small>${esc(hint)}</small>`:''}${icon('arrow')}</button>`).join('')}
      <button class="memory-link" data-action="navigate" data-view="history">${icon('history')}搜索历史问答 ${icon('arrow')}</button>
    </div>
  </div>`;
}
function courseModal(rename=false){modal(rename?'重命名课程':'新增课程',`<form id="course-form" data-rename="${rename?'yes':''}"><label>课程名称<input name="name" value="${rename?esc(state.course.name):''}" maxlength="160" placeholder="例如：数据结构" required></label><label>课程说明（可选）<textarea name="description" maxlength="3000">${rename?esc(state.course.description):''}</textarea></label><button class="btn" type="submit">${rename?'保存名称':'创建课程'}</button></form>`);}
function materialFileUrl(value,id){
  if(typeof value!=='string'||!Number.isSafeInteger(Number(id))||Number(id)<1)return '';
  const match=value.match(/^\/api\/v1\/materials\/(\d+)\/(?:file|original)(?:\?[A-Za-z0-9_%=&+.-]+)?$/);
  return match&&Number(match[1])===Number(id)?value:'';
}
function materialFiles(m){
  const builtin=!!m.task?.parameters?.builtin;
  const original=m.original_file===undefined&&!builtin?{filename:m.filename,size:m.size,available:true,download_url:`/api/v1/materials/${m.id}/file`}:m.original_file;
  const download=original?.available?materialFileUrl(original.download_url,m.id):'';
  const extension=String(original?.filename||m.display_name||m.filename||'').split('.').pop().toLowerCase();
  const inline=download&&original.preview_url===download+'?inline=true'?materialFileUrl(original.preview_url,m.id):'';
  const readerUrl=`/api/v1/materials/${Number(m.id)}/preview`;
  const reader=download&&Number.isSafeInteger(Number(m.id))&&Number(m.id)>0&&m.preview_url===readerUrl?readerUrl:'';
  return {original,download,preview:inline||reader,text:materialFileUrl(m.text_file_url===undefined&&builtin?`/api/v1/materials/${m.id}/file`:m.text_file_url,m.id),extension};
}
function materialSize(size){const n=Number(size);return Number.isFinite(n)&&n>=0?(n>=1024*1024?(n/1024/1024).toFixed(1)+' MB':(n/1024).toFixed(1)+' KB'):'大小未知';}
function materialFileSummary(m){
  const f=materialFiles(m);
  return f.original?`${esc(f.extension.toUpperCase())} 原始附件 · ${materialSize(f.original.size)}`:f.text?`文字提取版 · ${materialSize(m.size)}`:'无可用文件';
}
function materialFileActions(m){
  const f=materialFiles(m);
  return `${f.preview?`<a class="btn secondary" href="${esc(f.preview)}" target="_blank" rel="noopener noreferrer">打开 ${esc(f.extension.toUpperCase())} ↗</a>`:''}${f.download?`<a class="btn secondary" href="${esc(f.download)}" download>下载原始附件 ↓</a>`:''}${f.text?`<a class="btn quiet" href="${esc(f.text)}" download>下载文字提取版 ↓</a>`:''}${!f.download?`<span class="small muted">${f.original?'原始附件暂不可用':f.text?'原始附件未提供':'暂无下载'}</span>`:''}`;
}
const MATERIAL_TABS=[
  {key:'all',label:'全部'},
  {key:'slides',label:'课件'},
  {key:'classwork',label:'习题'},
  {key:'lab',label:'实验'},
  {key:'textbook',label:'教材'},
  {key:'other',label:'其他'}
];
const MATERIAL_CATEGORIES=MATERIAL_TABS.slice(1);
const MATERIAL_EXTRACT_EXTENSIONS=['.pdf','.pptx','.docx','.txt','.md'];
const MATERIAL_FILE_EXTENSIONS=[...MATERIAL_EXTRACT_EXTENSIONS,'.ppt','.doc','.csv','.xlsx','.png','.jpg','.jpeg','.gif','.webp'];
function materialName(m){return m.display_name||m.original_file?.filename||m.filename||'';}
function materialCategory(m){return MATERIAL_CATEGORIES.find(c=>c.key===m.category)||MATERIAL_CATEGORIES.at(-1);}
function materialCategoryOptions(selected){
  return [{key:'auto',label:'自动归档'},...MATERIAL_CATEGORIES].map(({key,label})=>
    `<option value="${key}" ${key===selected?'selected':''}>${label}</option>`).join('');
}
function materialTabs(active,counts){
  return `<div class="sub-tabs" role="tablist" aria-label="课程资料分类">${MATERIAL_TABS.map(t=>`<button role="tab" data-action="material-tab" data-tab="${t.key}" class="${active===t.key?'active':''}" aria-selected="${active===t.key}">${esc(t.label)}<span class="tab-count">${counts[t.key]||0}</span></button>`).join('')}</div>`;
}
function materialCard(m){
  const name=materialName(m),category=materialCategory(m);
  const file=materialFiles(m);
  const title=file.extension==='pptx'&&file.preview
    ? `<a href="${esc(file.preview)}" target="_blank" rel="noopener noreferrer">${esc(name)}</a>`
    : esc(name);
  const label=m.classification_pending
    ? (category.key==='other'?'正在归档':`${category.label} · 正在归档`) : category.label;
  return `<article class="catalog-entry">
    <div class="catalog-icon">${attachmentIcon(name)}</div>
    <div class="catalog-description"><h3>${title}</h3><p>${label} · ${materialFileSummary(m)} · ${fmt(m.created_at)}</p></div>
    <button type="button" class="btn quiet danger-text catalog-delete" data-action="material-delete" data-id="${m.id}" aria-label="删除 ${esc(name)}">删除</button>
    <div class="row wrap material-actions">
      <button class="btn quiet" data-action="material-detail" data-id="${m.id}">${m.attachment_only?'查看附件详情':'查看文字'}</button>
      <button class="btn quiet" data-action="material-rename" data-id="${m.id}">更名</button>
      <button class="btn quiet" data-action="material-category" data-id="${m.id}">改分类</button>
      ${materialFileActions(m)}
    </div>
  </article>`;
}
async function loadAllMaterials(){
  const url=`/courses/${state.course.id}/materials`;
  const first=await api(`${url}?page=1`);
  const size=first.page_size||20;
  let items=[...first.items];
  const pages=Math.max(1,Math.ceil(first.total/size));
  for(let p=2;p<=pages;p++){
    const r=await api(`${url}?page=${p}`);
    items=items.concat(r.items);
  }
  return items;
}
function renderMaterials(){
  const all=state.materialItems||[];
  const tab=state.materialTab||'all';
  const matches=(m,key)=>key==='all'||(materialCategory(m).key===key&&(key!=='other'||!m.classification_pending));
  const counts={};
  for(const t of MATERIAL_TABS)counts[t.key]=all.filter(m=>matches(m,t.key)).length;
  const filtered=all.filter(m=>matches(m,tab));
  const size=20,max=Math.max(1,Math.ceil(filtered.length/size));
  const page=Math.min(state.materialPage||1,max);
  state.materialPage=page;
  const slice=filtered.slice((page-1)*size,page*size);
  const cards=slice.map(materialCard).join('')||'<div class="panel empty">该分类下还没有资料。</div>';
  $('#materials-list').innerHTML=materialTabs(tab,counts)+cards+(filtered.length>size?pagination(filtered.length,page,size,'material-list-page'):'');
}
function materialUploadLimit(attachmentOnly){const limit=Number(state.health?.limits?.[attachmentOnly?'material_attachment_bytes':'material_bytes']);return Number.isFinite(limit)&&limit>0?limit:(attachmentOnly?1024:20)*1024*1024;}
function materialLimitLabel(bytes){
  const mb=bytes/1024**2;
  return mb>=1024?`${+(mb/1024).toFixed(2)} GB`:`${+mb.toFixed(2)} MB`;
}
function materialUploadHelp(attachmentOnly){
  const attachmentLimit=materialLimitLabel(materialUploadLimit(true));
  return attachmentOnly?`支持 PDF、Office 文档、表格、文本和常见图片，单个文件最多 ${attachmentLimit}。自动归档会参考文件名。`
    :`PDF、PPTX、DOCX 和文本在 ${materialLimitLabel(materialUploadLimit(false))} 以内可整理正文，其余支持的文件保存为附件，单个文件最多 ${attachmentLimit}。`;
}
function updateMaterialUploadMode(form){
  const attachmentOnly=form.elements.attachment_only.value==='true';
  form.querySelector('[data-material-help]').textContent=materialUploadHelp(attachmentOnly);
}
function renderMaterialBatch(form){
  const entries=form.materialBatch||[];
  const saved=entries.filter(entry=>entry.status==='saved').length;
  const failed=entries.filter(entry=>entry.status==='failed').length;
  const active=form.dataset.uploading==='true';
  const button=form.querySelector('[type=submit]');
  form.querySelector('[data-material-name]').hidden=entries.length!==1;
  form.querySelector('[data-material-progress]').textContent=entries.length
    ? `${entries.length} 个文件${active||saved||failed?` · 已上传 ${saved}${failed?` · 失败 ${failed}`:''}`:''}` : '';
  form.querySelector('[data-material-files]').innerHTML=entries.map(({file,status,error,attachmentOnly})=>
    `<li><span class="material-batch-name">${esc(file.name)}</span><span class="small ${error?'error':'muted'}">${esc(error||({queued:materialSize(file.size),uploading:'上传中…',saved:attachmentOnly?'附件已保存':'已上传'})[status])}</span></li>`).join('');
  button.disabled=active||entries.length===saved;
  button.textContent=active?'上传中…':failed?'重试失败文件':'上传文件';
}
async function uploadMaterialBatch(form,scope){
  const category=form.elements.category.value;
  const attachmentsOnly=form.elements.attachment_only.value==='true';
  const displayName=form.materialBatch.length===1?form.elements.display_name.value.trim():'';
  const queue=form.materialBatch.filter(entry=>entry.status!=='saved');
  const fields=form.querySelector('fieldset');
  form.dataset.uploading='true';
  fields.disabled=true;
  queue.forEach(entry=>{entry.error='';entry.status='queued';});
  const render=()=>{if(sameView(scope))renderMaterialBatch(form);};
  render();
  let next=0;
  async function uploadFiles(){
    while(next<queue.length&&state.user?.id===scope.user){
      const entry=queue[next++],file=entry.file;
      const extension=file.name.toLowerCase().match(/\.[^.]+$/)?.[0];
      const saveAsAttachment=attachmentsOnly||!MATERIAL_EXTRACT_EXTENSIONS.includes(extension)||file.size>materialUploadLimit(false);
      entry.status='uploading';render();
      try{
        if(!MATERIAL_FILE_EXTENSIONS.includes(extension))throw new Error('暂不支持此文件格式');
        const limit=materialUploadLimit(saveAsAttachment);
        if(file.size>limit)throw new Error(`超过 ${materialLimitLabel(limit)}`);
        const data=new FormData();
        data.set('file',file);
        data.set('attachment_only',String(saveAsAttachment));
        data.set('category',category);
        if(displayName)data.set('display_name',displayName);
        const saved=await api(`/courses/${scope.course}/materials`,{method:'POST',body:data});
        entry.attachmentOnly=saved.attachment_only??saveAsAttachment;
        entry.status='saved';
      }catch(error){entry.status='failed';entry.error=error.message||'上传失败';}
      render();
    }
  }
  try{
    await Promise.all(Array.from({length:Math.min(3,queue.length)},uploadFiles));
    if(sameView(scope)&&queue.some(entry=>entry.status==='saved'))await loadMaterials();
  }finally{
    fields.disabled=false;
    delete form.dataset.uploading;
    render();
  }
}
function taskStatus(task,attachmentOnly=false){
  if(attachmentOnly||task?.parameters?.attachment_only)return '<span class="pill status-attachment">仅附件</span>';
  if(!task)return '';
  let label=task.mode==='local'?'本地文字已收录':statuses[task.status];
  if(task.status==='running'){
    label=task.kind==='quiz'?'正在生成题目…':label+' · '+task.progress+'%';
  }
  return `<span class="pill status-${task.status} ${task.mode==='mock'?'mock':''}">${label}${task.mode==='mock'?' · 离线示例':''}</span>${task.error?`<p class="error">${esc(task.error)}</p>`:''}${task.status==='failed'?`<button class="btn secondary" data-action="retry-task" data-id="${task.id}">重试</button>`:''}`;
}
function recommendationCount(value){const n=Number(value);return Number.isSafeInteger(n)&&n>=0?n:0;}
function recommendationPercent(value){const n=Number(value);return value!=null&&Number.isFinite(n)&&n>=0&&n<=1?Math.round(n*100)+'%':'暂无';}
function recommendationSnapshotHTML(task){
  const recommendation=task.recommendation||task.parameters?.recommendation;
  if(!recommendation||typeof recommendation!=='object')return '';
  const facts=recommendationMetrics(recommendation);
  const detail=[facts,recommendation.confidence==='limited'?'样本较少':''].filter(Boolean).join(' · ');
  return `<div class="recommendation-snapshot"><span class="recommendation-kicker">创建时的推荐依据</span><strong>${esc(recommendation.topic||'复习')}</strong>${detail?`<p>${detail}</p>`:''}</div>`;
}
function recommendationMetrics(recommendation){
  if(recommendation.question_count==null)return '';
  const yesterday=recommendation.yesterday;
  const recent=recommendationCount(yesterday?.question_count)?` · 昨日答错 ${recommendationCount(yesterday.incorrect_count)} / ${recommendationCount(yesterday.question_count)} 题`:'';
  return `已评分 ${recommendationCount(recommendation.question_count)} 题 · 答对 ${recommendationCount(recommendation.correct_count)} 题 · 正确率 ${recommendationPercent(recommendation.accuracy)}${recent}`;
}
function recommendationsHTML(summary){
  const recommendations=Array.isArray(summary.recommendations)?summary.recommendations.slice(0,3):[];
  const empty=summary.status==='no_scored'?'暂无已评分的单选题或判断题。':'暂无练习建议。';
  const cards=recommendations.map(recommendation=>{
    const limited=recommendation.confidence==='limited',weakness=recommendation.category==='weakness'&&!limited;
    const evidence=(Array.isArray(recommendation.evidence)?recommendation.evidence:[]).slice(0,5).filter(item=>Number.isSafeInteger(Number(item.task_id))&&Number(item.task_id)>0&&Number.isSafeInteger(Number(item.question_id))&&Number(item.question_id)>0);
    return `<article class="recommendation-card"><div class="row between wrap"><h3>${esc(recommendation.topic)}</h3><span class="pill ${limited?'recommendation-limited':''}">${limited?'样本较少':weakness?'优先复习':'错题复习'}</span></div><p class="recommendation-metrics">${recommendationMetrics(recommendation)}</p>${evidence.length?`<details class="recommendation-evidence"><summary>相关错题（${evidence.length}）</summary>${evidence.map(item=>`<div><p>${esc(item.stem)}</p><span class="small muted">${esc(fmt(item.answered_at))} · ${item.is_correct===true?'正确':item.is_correct===false?'错误':'未评分'}</span><button type="button" class="btn quiet" data-action="recommendation-evidence" data-id="${Number(item.task_id)}" data-question-id="${Number(item.question_id)}">查看这次作答 ↗</button></div>`).join('')}</details>`:''}<button type="button" class="btn secondary" data-action="recommended-practice" data-topic-key="${esc(recommendation.topic_key)}">开始练习 ↗</button></article>`;
  }).join('');
  return `<section class="panel recommendation-panel"><div class="row between wrap"><h2>近 ${recommendationCount(summary.window_days)||14} 天练习建议</h2><button type="button" class="btn quiet" data-action="refresh-recommendations">更新建议</button></div><p class="small muted">已评分 ${recommendationCount(summary.scored_question_count)} 题 · 未评分 ${recommendationCount(summary.ungraded_question_count)} 题</p>${recommendations.length?`<div class="recommendation-settings"><label for="recommendation-count">推荐练习题量<input id="recommendation-count" type="number" min="1" max="10" value="5"></label><label for="recommendation-difficulty">练习难度<select id="recommendation-difficulty"><option>基础</option><option selected>适中</option><option>进阶</option></select></label></div><div class="recommendation-grid">${cards}</div>`:`<p class="recommendation-empty">${empty}</p>`}</section>`;
}
async function loadRecommendations(){
  if(state.view!=='assessments'||!state.course)return;
  const request=viewRequest('recommendations');
  $('#practice-recommendations').innerHTML='<section class="panel recommendation-panel"><p class="small muted" role="status">正在加载练习建议…</p></section>';
  try{
    const summary=await api(`/courses/${state.course.id}/recommendations`);
    if(!currentRequest(request)||state.view!=='assessments')return;
    state.recommendationData=summary;
    $('#practice-recommendations').innerHTML=recommendationsHTML(summary);
  }catch(error){
    if(!currentRequest(request)||state.view!=='assessments')return;
    state.recommendationData=null;
    $('#practice-recommendations').innerHTML=`<section class="panel recommendation-panel"><h2>练习建议暂未加载</h2><p class="error" role="alert">${esc(error.message)}</p><button type="button" class="btn secondary" data-action="refresh-recommendations">重新读取建议</button></section>`;
  }
}
async function startRecommendedAssessment(topicKey,button){
  if(state.view!=='assessments'||state.recommendationPending&&sameView(state.recommendationPending.scope))return;
  if(!(state.recommendationData?.recommendations||[]).some(item=>item.topic_key===topicKey))throw new Error('推荐内容已更新，请重新读取建议');
  const count=Number($('#recommendation-count')?.value||5),difficulty=$('#recommendation-difficulty')?.value||'适中';
  if(!Number.isInteger(count)||count<1||count>10)throw new Error('推荐练习题量须为1～10题');
  if(!['基础','适中','进阶'].includes(difficulty))throw new Error('请选择有效难度');
  const scope=viewScope(),signature=JSON.stringify([state.user.id,state.course.id,topicKey,count,difficulty]);
  state.recommendationRequests??={};
  const requestId=state.recommendationRequests[signature]??=crypto.randomUUID();
  const pending={signature,scope};state.recommendationPending=pending;
  if(button)button.disabled=true;
  try{
    const task=await post(`/courses/${state.course.id}/recommended-assessments`,{request_id:requestId,count,difficulty,topic_key:topicKey});
    if(!Number.isSafeInteger(Number(task.id))||Number(task.id)<1)throw new Error('练习任务未能读取，请重试');
    delete state.recommendationRequests[signature];
    if(!sameView(scope))return;
    await openAssessment(Number(task.id));
  }finally{
    if(state.recommendationPending===pending)state.recommendationPending=null;
    if(button)button.disabled=false;
  }
}
function syncQuizBasis(form){
  const materials=form.elements.basis.value==='materials';
  for(const group of form.querySelectorAll('[data-quiz-history]')){
    group.hidden=materials;
    group.disabled=materials;
  }
}
function quizPayload(form){
  const params=filterParams(form);
  const payload={basis:params.get('basis'),count:Number(params.get('count')),difficulty:params.get('difficulty')};
  if(params.get('question_type'))payload.question_type=params.get('question_type');
  if(payload.basis==='history'){
    payload.knowledge_point_ids=params.getAll('knowledge_point_ids').map(Number);
    if(params.get('start_time'))payload.start_time=params.get('start_time');
    if(params.get('end_time'))payload.end_time=params.get('end_time');
  }
  return payload;
}
async function renderStudyView(view){
  if(view==='materials'){
    $('#workspace').innerHTML=heading('02','课程资料','')+`
      <section class="material-upload" aria-labelledby="material-upload-title">
        <h2 id="material-upload-title">${icon('upload')}上传课程资料</h2>
        <form id="material-form">
          <fieldset class="material-upload-fields" aria-label="上传设置">
            <label>选择文件（可多选）<input type="file" name="file" accept="${MATERIAL_FILE_EXTENSIONS.join(',')}" aria-describedby="material-upload-help" multiple required></label>
            <label>保存方式
              <select name="attachment_only"><option value="false">保存并整理正文</option><option value="true">仅保存附件</option></select>
            </label>
            <label>归档分类<select name="category">${materialCategoryOptions('auto')}</select></label>
            <label data-material-name hidden>文件名（可选）<input type="text" name="display_name" maxlength="255"></label>
          </fieldset>
          <p id="material-upload-help" class="small muted" data-material-help>${materialUploadHelp(false)}</p>
          <p class="small" data-material-progress role="status"></p>
          <ul class="material-batch" data-material-files aria-label="已选择的文件"></ul>
          <button class="btn" type="submit" disabled>上传文件</button>
        </form>
      </section>
      <div id="materials-list"></div>`;
    await loadMaterials();
  }else if(view==='notebook')await renderNotebook();
  else {
    state.recommendationData=null;
    $('#workspace').innerHTML=heading('04','题库练习','')+practiceTabs('assessments')+`
      <div id="practice-recommendations"></div>
      <section class="panel filter-panel">
        <h2 class="manual-practice-heading">自选练习</h2>
        <form id="quiz-form">
          <label class="quiz-basis">出题依据
            <select name="basis"><option value="history">本课程历史聊天</option><option value="materials">本课程课件</option></select>
          </label>
          <label>题型
            <select name="question_type"><option value="">混合题型</option>${Object.entries(types).map(([value,label])=>`<option value="${value}">${label}</option>`).join('')}</select>
          </label>
          <label>题量<input name="count" type="number" min="1" max="10" value="5" required></label>
          <div class="quiz-scope">
            <label>难度
              <select name="difficulty"><option>基础</option><option selected>适中</option><option>进阶</option></select>
            </label>
            <fieldset class="quiz-dates" data-quiz-history aria-label="历史时间范围（可选）">
              <label>开始时间<input type="datetime-local" name="start"></label>
              <label>结束时间<input type="datetime-local" name="end"></label>
            </fieldset>
          </div>
          <fieldset class="quiz-points" data-quiz-history aria-describedby="quiz-points-hint">
            <legend>知识点</legend>
            <div class="chapter-point-picker">${historyPointChapters(state.points)}</div>
            <p id="quiz-points-hint" class="small muted">展开章节后勾选，可跨章节多选。</p>
          </fieldset>
          <button class="btn" type="submit">开始考察 ↗</button>
        </form>
      </section>
      <div id="assessment-list"></div>`;
    await Promise.all([loadAssessments(),loadRecommendations()]);
  }
}
async function loadMaterials(){
  const scope=viewRequest('materials');
  const items=await loadAllMaterials();
  if(!currentRequest(scope)||state.view!=='materials')return;
  state.materialItems=items;
  renderMaterials();
  if(items.some(m=>m.classification_pending||['pending','running'].includes(m.task?.status)))pollStudy(loadMaterials);
}
function materialRenameModal(id){
  const m=state.materialItems.find(item=>item.id===id);
  if(!m)return;
  viewRequest('source-modal');
  modal('更名课程资料',`<form id="material-rename-form" data-id="${id}">
    <label>文件名<input name="display_name" value="${esc(materialName(m))}" maxlength="255" required autofocus></label>
    <p class="small muted">可省略扩展名，系统会补上原扩展名。</p>
    <button class="btn" type="submit">保存名称</button>
  </form>`);
}
function materialCategoryModal(id){
  const m=state.materialItems.find(item=>item.id===id);
  if(!m)return;
  viewRequest('source-modal');
  modal('修改资料分类',`<form id="material-category-form" data-id="${id}">
    <p class="small muted">${esc(materialName(m))}</p>
    <label>归档分类<select name="category" autofocus>${materialCategoryOptions(m.classification_pending?'auto':materialCategory(m).key)}</select></label>
    <button class="btn" type="submit">保存分类</button>
  </form>`);
}
async function materialDetail(id,page=1){
  const scope=viewRequest('source-modal');
  const m=await api(`/materials/${id}?page=${page}`);
  if(!currentRequest(scope))return;
  const attachmentOnly=!!(m.attachment_only||m.task?.parameters?.attachment_only),chunks=m.chunks||[];
  const text=attachmentOnly?'<p class="material-empty-text">未提取文字</p>':`<div class="source-summary">${(m.task?.mode==='local'?[]:m.task?.summaries||[]).map(s=>`<p>${esc(s)}</p>`).join('')}</div>${m.total?`<p class="small muted">${m.total} 个文字提取片段 · 第 ${m.page} 页</p>`:'<p class="material-empty-text">暂无文字</p>'}${chunks.map(c=>`<details class="source-chunk"><summary>${esc(c.location)}</summary><div class="message-content">${esc(c.content)}</div></details>`).join('')}${page>1?`<button class="btn secondary" data-action="material-page" data-id="${id}" data-page="${page-1}">上一页</button>`:''}${page*20<m.total?`<button class="btn secondary" data-action="material-page" data-id="${id}" data-page="${page+1}">下一页</button>`:''}`;
  modal(materialName(m),`${taskStatus(m.task,attachmentOnly)}<section class="material-files"><h3>文件</h3><p class="small muted">${materialFileSummary(m)}</p><div class="row wrap material-actions">${materialFileActions(m)}</div></section><h3>提取文字</h3>${(m.extraction_warnings||[]).map(w=>`<p class="mode-banner">${esc(w)}</p>`).join('')}${text}<div class="row wrap"><button class="btn quiet" data-action="close-modal">关闭</button></div>`);
}
async function renderNotebook(){
  const scope=viewRequest('notebook');
  const [n,points]=await Promise.all([api(`/courses/${state.course.id}/notebook`),api('/knowledge-points')]);
  if(!currentRequest(scope)||state.view!=='notebook')return;
  state.notebook=n;state.points=points;
  const preset=n.points.some(p=>p.catalog_number!=null);
  const title=preset?'课程知识点':'知识整理';
  const intro='';
  const action=preset?'':'<button class="btn" data-action="point-add">添加知识点</button>';
  const previous=$('#knowledge-list');
  const openChapters=new Set(previous?Array.from(previous.querySelectorAll('details[open]'),el=>el.dataset.chapter):[]);
  const filter=n.keywords.find(k=>k.name===previous?.dataset.keyword);
  const keywords=!n.keywords.length?'':`<section class="panel study-card"><h3>关键词</h3><div class="keyword-list">${n.keywords.map(k=>`<button class="tag" data-action="keyword" aria-pressed="${filter?.name===k.name}" data-word="${esc(k.name)}">${esc(k.name)}</button>`).join('')}</div></section>`;
  let textbook=n.textbook_outline;
  if(textbook?.status==='ready'){
    const attempt=state.textbookOutlineStart;
    if(attempt&&sameView(attempt.scope)&&attempt.id===textbook.material_id&&attempt.error){
      textbook={...textbook,status:'failed',error:attempt.error};
    }else{
      try{
        const task=await post(`/materials/${textbook.material_id}/textbook-outline`);
        if(!currentRequest(scope))return;
        state.textbookOutlineStart=null;
        textbook={...textbook,status:task.status==='success'?'pending':task.status,task_id:task.id,error:task.error};
      }catch(error){
        if(!currentRequest(scope))return;
        state.textbookOutlineStart={scope,id:textbook.material_id,error:error.message};
        textbook={...textbook,status:'failed',error:error.message};
      }
    }
  }
  if(!preset&&n.knowledge_source==='textbook'&&state.course?.name!=='数据库系统概论'&&
    textbook?.chapter_notes_enabled&&textbook.chapters?.length&&
    textbook.chapters.every(chapter=>chapter.status==='ready')){
    const id=textbook.material_id;
    let attempt=state.textbookNotesStart;
    if(Number.isSafeInteger(id)&&id>0&&(!attempt||!sameView(attempt.scope)||attempt.id!==id)){
      attempt={scope,id};
      state.textbookNotesStart=attempt;
      attempt.promise=post(`/materials/${id}/textbook-notes?retry_failed=false`).catch(error=>{
        attempt.error=error.message||'暂时无法开始整理教材';
      });
    }
    if(attempt&&attempt.id===id&&sameView(attempt.scope)){
      await attempt.promise;
      if(!currentRequest(scope))return;
      textbook=attempt.error?{...textbook,notes_start_error:attempt.error}
        :{...textbook,chapters:textbook.chapters.map(chapter=>({...chapter,status:'pending'}))};
    }
  }
  state.notebook={...n,textbook_outline:textbook};
  const {outline,pointsHTML}=notebookSections(n,textbook,filter,openChapters,openNotebookOutline(textbook));
  $('#workspace').innerHTML=heading('03',title,intro,action)+keywords+`<div id="notebook-outline-content">${outline}</div><div id="knowledge-list" data-keyword="${esc(filter?.name)}">${pointsHTML}</div>`;
  if(['pending','running'].includes(textbook?.status)||textbook?.chapters?.some(t=>['pending','running'].includes(t.status))||n.tasks.some(t=>['pending','running'].includes(t.status)))pollStudy(renderNotebook);
}
function openNotebookOutline(book){
  const previous=book?$('#notebook-textbook'):null;
  return previous?.dataset?.materialId===String(book?.material_id)
    ? new Set(Array.from(previous.querySelectorAll('details[data-outline-path][open]'),el=>el.dataset.outlinePath)) : new Set();
}
function notebookChapterKey(title){
  const normalized=(title||'').normalize('NFKC').trim().toLowerCase();
  const match=normalized.match(/^(?:chapter\s*(\d+)\b|第\s*([\d零〇一二两三四五六七八九十百]+)\s*章)/);
  const label=normalized.slice(match?.[0].length||0).replace(/[\s\p{P}的]+/gu,'');
  if(!match)return label;
  const digits='零〇一二两三四五六七八九';
  let number=0,current='';
  for(const char of match[1]||match[2]){
    if(char==='十'||char==='百'){
      number+=Number(current||1)*(char==='十'?10:100);
      current='';
    }else{
      current+=digits.includes(char)?'001223456789'[digits.indexOf(char)]:char;
    }
  }
  return `chapter${number+Number(current)}:${label}`;
}
function notebookSections(notebook,book,filter,openChapters=new Set(),openOutline=new Set()){
  const preset=notebook.points.some(p=>p.catalog_number!=null);
  if(preset && book) book={...book,chapter_notes_enabled:false,chapters:[]};
  const chapterPaths=new Map();
  for(const [index,entry] of (book?.entries||[]).entries()){
    const key=notebookChapterKey(entry.title);
    if(key)chapterPaths.set(key,chapterPaths.has(key)?null:String(index));
  }
  const matched=new Map(),remaining=[];
  for(const point of notebook.points){
    if(filter&&!filter.knowledge_point_ids.includes(point.id))continue;
    const path=point.catalog_number==null?chapterPaths.get(notebookChapterKey(point.chapter)):null;
    if(path==null){remaining.push(point);continue;}
    if(!matched.has(path))matched.set(path,[]);
    matched.get(path).push(point);
  }
  if(filter)for(const path of matched.keys())openOutline.add(path);
  const outline=book?notebookTextbookOutline(book,openOutline,matched):'';
  const label=notebook.knowledge_source==='textbook'&&remaining.every(point=>point.manually_edited)?'人工笔记':'补充知识点';
  const notes=outline&&remaining.length?`<h2 class="knowledge-part">${preset?'预置知识点':label}</h2>`:'';
  const pointsHTML=outline&&!remaining.length?'':notes+notebookPoints(remaining,openChapters,Boolean(filter));
  return {outline,pointsHTML};
}
function outlineBookUrl(book){
  const id=book?.material_id;
  const expected=`/api/v1/materials/${id}/original?inline=true`;
  return Number.isSafeInteger(id)&&id>0&&book.original_url===expected?expected:'';
}
function textbookChapterNoteCount(chapter){
  return (chapter?.units||[]).reduce((count,unit)=>count+(unit.points?.length||0),0);
}
function notebookTextbookOutline(book,open=new Set(),matched=new Map()){
  const id=book.material_id,original=outlineBookUrl(book);
  const pdf=original?`<a class="btn secondary" href="${original}" target="_blank" rel="noopener noreferrer">打开教材 ↗</a>`:'';
  const pending=['pending','running'].includes(book.status);
  const failed=book.status==='failed';
  const retry=failed&&Number.isSafeInteger(id)&&id>0?`<button class="btn secondary" data-action="retry-textbook-outline" data-id="${id}">重试整理</button>`:'';
  const entries=book.entries||[];
  const chapters=book.chapters||[];
  const byPath=new Map(chapters.map(chapter=>[chapter.path,chapter]));
  const units=new Map(chapters.flatMap(chapter=>chapter.units.map(unit=>[unit.path,unit])));
  const processingNotes=chapters.some(chapter=>['pending','running'].includes(chapter.status));
  const failedNotes=chapters.some(chapter=>chapter.status==='failed');
  const canOrganize=state.course?.name!=='数据库系统概论'&&book.chapter_notes_enabled&&
    (failedNotes||!processingNotes&&chapters.some(chapter=>chapter.status==='ready'));
  const buttonName=book.notes_start_error?'重试整理教材':failedNotes?'重试未完成章节':'逐章整理';
  const organize=canOrganize&&Number.isSafeInteger(id)&&id>0?`<button class="btn" data-action="organize-textbook" data-id="${id}">${buttonName}</button>`:'';
  const status=pending?'<p role="status" class="small muted">正在整理教材目录…</p>'
    :failed?`<p class="error">${esc(book.error||'教材目录整理失败')}</p>`
    :entries.length?'':'<p class="small muted">未读取到教材目录</p>';
  const done=chapters.filter(chapter=>chapter.status==='success').length;
  const count=chapters.reduce((total,chapter)=>total+textbookChapterNoteCount(chapter),0);
  const progress=book.notes_start_error?`<p class="error" role="alert">${esc(book.notes_start_error)}</p>`
    :processingNotes?`<p class="small muted" role="status">正在从教材提炼知识点。已整理 ${done} / ${chapters.length} 章，已有 ${count} 个知识点。</p>`
    :count?`<p class="small muted">${count} 个教材知识点</p>`
    :done===chapters.length&&done>0?'<p class="small muted">教材整理完成，未提取到知识点。</p>'
    :chapters.length&&!book.chapter_notes_enabled?'<p class="small muted">连接在线 AI 后可整理教材正文。</p>':'';
  const items=notebookOutlineEntries(entries,original,open,'',byPath,units,matched);
  return `<section id="notebook-textbook" aria-labelledby="notebook-textbook-title" data-material-id="${Number.isSafeInteger(id)?id:''}">
    <div class="panel study-card">
      <div class="row between wrap"><h2 id="notebook-textbook-title">教材目录</h2><div class="row wrap">${pdf}${retry}${organize}</div></div>
      <p class="small muted">${esc(book.title)}</p>${status}${progress}
    </div>${items}</section>`;
}
function notebookOutlineNotes(unit,original,path){
  if(!unit)return '';
  if(unit.status==='unresolved')return '<p class="small muted">正文页码待确认</p>';
  if(unit.status==='unreadable')return '<p class="small muted">这部分没有可整理的正文</p>';
  return (unit.points||[]).map(point=>{
    const pages=(point.pages||[]).filter(page=>Number.isSafeInteger(page)&&page>=unit.start&&page<=unit.end);
    const links=original?pages.map(page=>`<button type="button" class="btn quiet" data-action="outline-textbook" data-outline-path="${path}" data-note-page="${page}" aria-haspopup="dialog">教材原文 · PDF 第 ${page} 页 ↗</button>`).join(''):'';
    return `<div class="knowledge-leaf"><strong>${esc(point.name)}</strong><p class="message-content">${esc(point.description)}</p>${links}</div>`;
  }).join('');
}
function notebookOutlineEntries(entries,original,open,prefix='',chapters=new Map(),units=new Map(),matched=new Map()){
  return entries.map((entry,index)=>{
    const path=prefix+index;
    const title=esc(entry.title);
    const page=Number.isSafeInteger(entry.page)&&entry.page>0?entry.page:null;
    const sourcePage=Number.isSafeInteger(entry.source_page)&&entry.source_page>0?entry.source_page:null;
    const printedPage=Number.isSafeInteger(entry.printed_page)&&entry.printed_page>0?entry.printed_page:null;
    const destination=page||sourcePage;
    const pageLabel=printedPage?`书内第 ${printedPage} 页`:page?`PDF 第 ${page} 页`:'';
    const linkLabel=page?'教材原文 ↗':'目录原页 ↗';
    const preview=original&&destination?`type="button" class="textbook-point" data-action="outline-textbook" data-outline-path="${path}" aria-haspopup="dialog"`:'';
    const right=`<small>${linkLabel}</small>`;
    const label=preview?`<button ${preview}><span>${title}</span>${right}</button>`:`<div>${title}</div>`;
    const chapter=chapters.get(path);
    const noteCount=textbookChapterNoteCount(chapter);
    const activity=chapter?.status==='failed'?`<p class="error">${esc(chapter.error||'本章整理失败')}</p>`
      :chapter?.status==='running'?'<p class="small muted" role="status">本章正在整理</p>'
      :chapter?.status==='pending'?'<p class="small muted">等待整理</p>':'';
    const notes=activity+notebookOutlineNotes(units.get(path),original,path);
    const coursePoints=(matched.get(path)||[]).map(notebookLeaf).join('');
    if(!entry.children?.length&&!coursePoints&&!noteCount){
      return prefix?`<li class="knowledge-leaf">${label}${notes}</li>`:`<div class="panel study-card knowledge-leaf">${label}${notes}</div>`;
    }
    const source=preview?`<li class="knowledge-leaf"><button ${preview}><span>${pageLabel||'本章'}</span>${right}</button></li>`:'';
    const labelParts=[pageLabel,noteCount?`${noteCount} 个知识点`:''].filter(Boolean).join(' · ');
    const branch=`<details class="knowledge-chapter" data-outline-path="${path}"${open.has(path)?' open':''}>
      <summary><span>${title}</span>${labelParts?`<small>${labelParts}</small>`:''}</summary>
      <ul class="knowledge-branches">${source}${notes?`<li>${notes}</li>`:''}${notebookOutlineEntries(entry.children||[],original,open,path+'.',chapters,units,matched)}${coursePoints}</ul>
    </details>`;
    return prefix?`<li>${branch}</li>`:branch;
  }).join('');
}
function knowledgeChapters(points){
  const chapters=new Map();
  for(const p of points){
    const chapter=(p.catalog_number!=null?p.chapter:p.chapter?.trim().replace(/\s+/g,' '))||'未分章';
    // Only preset descriptions store the syllabus path; other descriptions are learning notes.
    const [part='',section='']=p.catalog_number!=null?p.description.split(' · '):[];
    if(!chapters.has(chapter))chapters.set(chapter,{part,sections:new Map(),count:0});
    const group=chapters.get(chapter);
    if(!group.sections.has(section))group.sections.set(section,[]);
    group.sections.get(section).push(p);
    group.count++;
  }
  return chapters;
}
function notebookPoints(points,openChapters=new Set(),expandAll=false){
  if(!points.length)return '<div class="panel empty">暂无知识点</div>';
  let html='',previousPart='';
  for(const [chapter,{part,sections,count}] of knowledgeChapters(points)){
    if(part&&part!==previousPart)html+=`<h2 class="knowledge-part">${esc(part)}</h2>`;
    previousPart=part;
    let branches='';
    for(const [section,items] of sections){
      const leaves=items.map(notebookLeaf).join('');
      branches+=section?`<li class="knowledge-section"><strong>${esc(section)}</strong><ul>${leaves}</ul></li>`:leaves;
    }
    html+=`<details class="knowledge-chapter" data-chapter="${esc(chapter)}"${expandAll||openChapters.has(chapter)?' open':''}><summary><span>${esc(chapter)}</span><small>${count} 个知识点</small></summary><ul class="knowledge-branches">${branches}</ul></details>`;
  }
  return html;
}
function notebookLeaf(p){
  const preset=p.catalog_number!=null;
  const number=preset?`<span class="knowledge-number">${String(p.catalog_number).padStart(3,'0')}</span>`:'';
  const note=!preset&&p.description?`<p class="message-content">${esc(p.description)}</p>`:'';
  const edited=p.manually_edited?' <small class="muted">人工维护</small>':'';
  const evidence=p.evidence_count?`<button class="btn quiet" data-action="point-sources" data-id="${p.id}">${preset?'关联依据':'查看来源'} ${p.evidence_count||0}</button>`:'';
  const edit=preset?'':`<button class="btn quiet" data-action="point-edit" data-id="${p.id}">修正 / 合并</button>`;
  const label=preset
    ?`<button type="button" class="textbook-point" data-action="point-textbook" data-id="${Number(p.id)}" aria-haspopup="dialog">${number}<span>${esc(p.name)}</span><small>教材原文 ↗</small></button>`
    :`${esc(p.name)}${edited}`;
  return `<li class="knowledge-leaf"><div>${label}</div>${note}${evidence}${edit}</li>`;
}
function showTextbookPage(title,source,preview){
  const viewer=preview?textbookPageViewer(preview):'<p>教材原件暂不可用。</p>';
  modal(title,source+viewer);
  const image=$('[data-textbook-image]');
  if(image){
    const error=$('[data-textbook-error]');
    image.addEventListener('error',()=>{error.hidden=false;});
    image.addEventListener('load',()=>{error.hidden=true;});
    if(image.complete&&!image.naturalWidth)error.hidden=false;
  }
}
function textbookPageViewer({start,end,url,pagePath,pdf=false}){
  const unit=pdf?'PDF':'';
  return `<div class="textbook-view" data-start="${start}" data-end="${end}" data-page="${start}"
      data-page-path="${esc(pagePath)}" data-pdf="${pdf}">
    <div class="row wrap textbook-controls">
      <button class="btn secondary" data-action="textbook-page" data-step="-1" disabled>上一页</button>
      <span data-textbook-page role="status">${unit?unit+' ':''}第 ${start} 页</span>
      <button class="btn secondary" data-action="textbook-page" data-step="1" ${start===end?'disabled':''}>下一页</button>
      <a class="btn secondary" data-textbook-original href="${esc(url)}" target="_blank" rel="noopener noreferrer">在教材 PDF 中打开 ↗</a>
    </div>
    <p class="error" data-textbook-error hidden>原页加载失败，可打开教材 PDF 阅读。</p>
    <img data-textbook-image src="${esc(pagePath)}?page=${start}" alt="教材${pdf?' PDF':'印刷'}第 ${start} 页">
  </div>`;
}
function outlinePageStarts(entries){
  return entries.flatMap(entry=>[entry.page,...outlinePageStarts(entry.children||[])])
    .filter(page=>Number.isSafeInteger(page)&&page>0);
}
function openOutlineTextbook(path,notePage=null){
  const book=state.notebook?.textbook_outline,original=outlineBookUrl(book);
  if(!original||state.view!=='notebook'||!/^\d+(?:\.\d+)*$/.test(path))return;
  let entries=book.entries,entry;
  for(const index of path.split('.')){
    entry=entries?.[Number(index)];
    entries=entry?.children;
  }
  if(!entry)return;
  if(notePage!=null){
    const chapter=book.chapters?.find(item=>item.path===path.split('.')[0]);
    const unit=chapter?.units?.find(item=>item.path===path);
    if(!Number.isSafeInteger(notePage)||notePage<unit?.start||notePage>unit?.end||!unit?.points?.some(point=>point.pages?.includes(notePage)))return;
    viewRequest('source-modal');
    showTextbookPage(entry.title,`<p class="textbook-source">${esc(book.title)} · PDF 第 ${notePage} 页</p>`,{
      start:notePage,end:notePage,pdf:true,url:`${original}#page=${notePage}`,
      pagePath:`/api/v1/materials/${book.material_id}/textbook-outline/page`});
    return;
  }
  const page=Number.isSafeInteger(entry.page)&&entry.page>0?entry.page:null;
  const start=page||entry.source_page;
  if(!Number.isSafeInteger(start)||start<1)return;
  const last=Number.isSafeInteger(book.last_page)&&book.last_page>=start?book.last_page:null;
  const following=page?outlinePageStarts(book.entries).filter(value=>value>page):[];
  const end=following.length?Math.min(...following,last??Infinity):page&&last?last:start;
  const printed=Number.isSafeInteger(entry.printed_page)&&entry.printed_page>0?entry.printed_page:null;
  const location=page?(printed?`印刷第 ${printed} 页起`:`PDF 第 ${page} 页起`):`目录原页 · PDF 第 ${start} 页`;
  const source=`<p class="textbook-source">${esc(book.title)}<br><strong>${esc(entry.title)}</strong> · ${location}</p>`;
  viewRequest('source-modal');
  showTextbookPage(entry.title,source,{start,end,pdf:true,url:`${original}#page=${start}`,
    pagePath:`/api/v1/materials/${book.material_id}/textbook-outline/page`});
}
async function openPointTextbook(pointId){
  const point=state.notebook?.points.find(p=>p.id===pointId&&p.catalog_number!=null);
  if(!point)return;
  const scope=viewRequest('source-modal');
  modal(point.name,'<p role="status">正在读取教材…</p>');
  const modalEpoch=state.modalEpoch;
  const active=()=>currentRequest(scope)&&state.modalEpoch===modalEpoch&&$('#modal').open;
  try{
    const book=await api(`/knowledge-points/${pointId}/textbook`);
    if(!active())return;
    const start=Number(book.printed_page),end=Number(book.last_preview_page);
    const url=typeof book.original_url==='string'&&/^\/api\/v1\/materials\/[1-9]\d*\/original\?inline=true#page=[1-9]\d*$/.test(book.original_url)?book.original_url:'';
    const source=`<p class="textbook-source">${esc(book.title)}<br>${book.related?'相关小节 · ':''}<strong>${esc(book.section)}</strong> · 印刷第 ${esc(book.printed_page)} 页起</p>`;
    const preview=book.available&&url&&Number.isSafeInteger(start)&&start>0&&Number.isSafeInteger(end)&&end>=start
      ?{start,end,url,pagePath:`/api/v1/knowledge-points/${pointId}/textbook/page`}:null;
    showTextbookPage(point.name,source,preview);
  }catch(error){if(active())modal(point.name,`<p class="error" role="alert">${esc(error.message)}</p>`);}
}
function turnTextbookPage(button){
  const viewer=button.closest('.textbook-view');
  const {start,end,page,pagePath,pdf}=viewer.dataset;
  const next=Number(page)+Number(button.dataset.step);
  if(!Number.isSafeInteger(next)||next<Number(start)||next>Number(end))return;
  viewer.dataset.page=String(next);
  viewer.querySelector('[data-textbook-page]').textContent=`${pdf==='true'?'PDF ':''}第 ${next} 页`;
  viewer.querySelector('[data-step="-1"]').disabled=next===Number(start);
  viewer.querySelector('[data-step="1"]').disabled=next===Number(end);
  const image=viewer.querySelector('[data-textbook-image]');
  image.alt=`教材${pdf==='true'?' PDF':'印刷'}第 ${next} 页`;
  viewer.querySelector('[data-textbook-error]').hidden=true;
  const original=viewer.querySelector('[data-textbook-original]');
  const pdfPage=Number(original.hash.slice('#page='.length))+next-Number(page);
  original.hash=`page=${pdfPage}`;
  image.src=`${pagePath}?page=${next}`;
}
async function pointSources(id,page=1){const scope=viewRequest('source-modal');const r=await api(`/knowledge-points/${id}/sources?page=${page}`);if(!currentRequest(scope))return;modal('知识点来源',r.items.map(s=>`<article class="source-chunk"><div class="small muted">${esc(s.location)} · 整理任务 #${s.task_id}</div><p class="message-content">${esc(s.content)}</p>${s.message_id?`<button class="btn quiet" data-action="open-conversation" data-id="${s.conversation_id}" data-message-id="${s.message_id}">定位原聊天 ↗</button>`:''}${s.material_id?`<button class="btn quiet" data-action="material-detail" data-id="${s.material_id}">查看课件 ↗</button>`:''}</article>`).join('')+`<p class="small muted">${r.total} 条来源 · 第 ${page} 页</p>${page>1?`<button class="btn secondary" data-action="source-page" data-id="${id}" data-page="${page-1}">上一页</button>`:''}${page*20<r.total?`<button class="btn secondary" data-action="source-page" data-id="${id}" data-page="${page+1}">下一页</button>`:''}`);}
async function loadAssessments(previousHTML=null){
  const scope=viewRequest('assessments');
  const r=await api(`/courses/${state.course.id}/assessments?page=${state.page}`);
  if(!currentRequest(scope)||state.view!=='assessments')return;
  const cards=r.items.map(t=>`<article class="panel study-card"><div class="row between wrap"><h3>${esc(t.title||'课程历史考察')}</h3>${taskStatus(t)}</div><p class="small muted">${fmt(t.created_at)} · ${t.parameters?.basis==='recommendation'?'推荐练习':t.parameters?.basis==='materials'?'根据课件':'根据历史'} · ${(t.status==='success'?t.question_count:t.parameters?.count)??0} 题</p>${recommendationSnapshotHTML(t)}<div class="row wrap"><button class="btn secondary" data-action="open-assessment" data-id="${t.id}">打开考察 ↗</button>${t.status==='success'?`<button class="btn quiet" data-export-context="assessment" data-export-id="${t.id}">导出本次考察</button>`:''}</div></article>`).join('')||'<div class="panel empty">还没有考察记录</div>';
  const html=cards+pagination(r.total,state.page,20,'study-page');
  if(html!==previousHTML)$('#assessment-list').innerHTML=html;
  if(r.items.some(t=>['pending','running'].includes(t.status)))pollStudy(()=>loadAssessments(html));
}
function openAssessment(id,index=0,questionId=null){
  return navigate('assessment',{id,index,questionId});
}
async function renderAssessment(id,index=0,questionId=null,previousStatus=null){
  const scope=viewRequest('assessment');
  if(previousStatus===null)$('#workspace').innerHTML='<div class="loading"><span class="loading-mark"></span><strong>正在读取考察…</strong></div>';
  let r;
  try{r=await api(`/assessments/${id}/questions`);}
  catch(error){
    if(currentRequest(scope)){
      $('#workspace').innerHTML=`<section class="panel empty"><strong>暂时无法读取考察</strong><p role="alert">${esc(error.message)}</p><div class="row wrap"><button class="btn secondary" data-action="open-assessment" data-id="${esc(id)}" data-index="${esc(index)}" data-question-id="${esc(questionId)}">重试</button><button class="btn quiet" data-action="navigate" data-view="assessments">返回考察列表</button></div></section>`;
    }
    return;
  }
  if(!currentRequest(scope))return;
  const evidenceIndex=questionId==null?-1:r.items.findIndex(question=>question.id===Number(questionId));
  state.assessment=r;state.quizIndex=evidenceIndex>=0?evidenceIndex:Math.min(index,Math.max(0,r.items.length-1));
  const t=r.task,q=r.items[state.quizIndex];
  const waiting=['pending','running'].includes(t.status)&&!q;
  if(waiting){
    pollStudy(()=>renderAssessment(id,index,questionId,t.status),1000);
    if(previousStatus!==null){
      if(t.status!==previousStatus)$('#assessment-wait-status').innerHTML=taskStatus(t);
      return;
    }
  }
  const showStatus=waiting||t.status==='failed';
  const exportAction=t.status==='success'&&r.items.length?`<button class="btn" data-export-context="assessment" data-export-id="${t.id}">导出本次考察</button>`:'';
  $('#workspace').innerHTML=heading('04',esc(t.title||'考察准备中'),' ',`${exportAction}<button class="btn secondary" data-action="navigate" data-view="assessments">← 考察列表</button>`)+`${showStatus||t.recommendation?`<section class="panel study-card">${waiting?`<span id="assessment-wait-status" role="status">${taskStatus(t)}</span>`:showStatus?taskStatus(t):''}${recommendationSnapshotHTML(t)}</section>`:''}`;
  if(!q){
    if(t.status==='success')$('#workspace').innerHTML+='<div class="empty">本次考察暂无题目。</div>';
    return;
  }
  if(q.question_type==='code'){
    const previous=q.attempts.at(-1);
    $('#workspace').innerHTML+=`<p class="small muted">第 ${state.quizIndex+1} / ${r.items.length} 题 · 系统出题</p>`+
      codeWorkspace(q,'assessment-answer',previous?.submitted_answer||'')+
      (previous?`<section class="panel code-history"><h3>作答记录</h3>${[...q.attempts].reverse().map(codeAttempt).join('')}
        <details class="source-chunk"><summary>参考代码与解析</summary><pre>${esc(q.answer)}</pre><p>${esc(q.explanation)}</p></details>
        ${q.sources?.length?`<details class="source-chunk"><summary>出题依据</summary>${q.sources.map(source=>`<p>${esc(source.filename||'历史消息')} · ${esc(source.location)}</p><p>${esc(source.content)}</p>`).join('')}</details>`:''}</section>`:'')+
      `<div class="row between code-nav"><button class="btn quiet" data-action="back-question-library">← 我的题库</button>
        ${state.quizIndex>0?'<button class="btn secondary" data-action="quiz-prev">上一题</button>':''}
        ${state.quizIndex<r.items.length-1?'<button class="btn secondary" data-action="quiz-next">下一题 →</button>':''}</div>`;
    return;
  }
  $('#workspace').innerHTML+=`<section class="panel study-card quiz-card"><button class="btn secondary" data-action="back-question-library">← 我的题库</button><p class="small muted">第 ${state.quizIndex+1} / ${r.items.length} 题 · ${types[q.question_type]} · 系统生成</p><h2>${esc(q.stem)}</h2><div>${tags(q.knowledge_points.map(name=>({name})))}</div><form id="assessment-answer" data-id="${q.id}" ${draftAttributes(q)}><div class="options">${practiceInputs(q,'answer')}</div><div class="row wrap"><button class="btn" type="submit">提交作答，查看解析 ↗</button>${saveDraftButton}</div></form>${q.attempts.length?`<div class="answer-block"><strong>参考答案</strong>\n${esc(q.answer)}\n\n<strong>解析</strong>\n${esc(q.explanation)}</div><h3>本题作答</h3>${q.attempts.map(a=>`<div class="attempt-item"><span class="pill">${practiceStatusLabel(a,q.question_type)}</span> ${fmt(a.answered_at)}<p>${esc(a.submitted_answer)}</p>${gradingDetails(a)}</div>`).join('')}<details class="source-chunk"><summary>出题依据（${q.sources.length}）</summary>${q.sources.map(s=>`<p class="small muted">${esc(s.filename||'历史消息')} · ${esc(s.location)} · ${esc(s.id)}</p><p class="message-content">${esc(s.content)}</p>`).join('')}</details>`:''}<div class="row between">${state.quizIndex>0?'<button class="btn secondary" data-action="quiz-prev">← 上一题</button>':'<span></span>'}${state.quizIndex<r.items.length-1?'<button class="btn secondary" data-action="quiz-next">下一题 →</button>':'<span class="small muted">已到最后一题</span>'}</div></section>`;
}
// Forms use stable request IDs so a network retry does not create duplicate work.
document.addEventListener('submit',async e=>{
  const f=e.target;if(!['course-form','material-form','material-rename-form','material-category-form','quiz-form','point-form','assessment-answer'].includes(f.id))return;
  if(f.id==='material-form'){
    e.preventDefault();
    if(f.dataset.uploading==='true'||!f.materialBatch?.length)return;
    const scope=viewScope();
    try{await uploadMaterialBatch(f,scope);}catch(error){if(sameView(scope))toast(error.message);}
    return;
  }
  e.preventDefault();const b=f.querySelector('[type=submit]');b.disabled=true;const scope=viewScope();
  try{
    if(f.id==='course-form'){
      const data=Object.fromEntries(new FormData(f));
      const c=f.dataset.rename==='yes'?await api('/courses/'+state.course.id,{method:'PATCH',body:JSON.stringify(data)}):await post('/courses',data);
      if(!sameView(scope))return;
      const courses=await api('/courses');
      if(!sameView(scope))return;
      state.courses=courses;
      await switchCourse(c.id);
    }
    if(f.id==='material-rename-form'){
      const modalEpoch=state.modalEpoch,displayName=f.elements.display_name.value.trim();
      if(!displayName)throw new Error('请输入文件名');
      await api(`/materials/${f.dataset.id}`,{method:'PATCH',body:JSON.stringify({display_name:displayName})});
      if(!sameView(scope))return;
      if(state.modalEpoch===modalEpoch)$('#modal').close();
      await loadMaterials();
      if(sameView(scope))toast('资料已更名');
    }
    if(f.id==='material-category-form'){
      const modalEpoch=state.modalEpoch,category=f.elements.category.value;
      const material=await api(`/materials/${f.dataset.id}/category`,{method:'PATCH',body:JSON.stringify({category})});
      if(!sameView(scope))return;
      if(state.modalEpoch===modalEpoch)$('#modal').close();
      await loadMaterials();
      if(sameView(scope))toast(material.classification_pending?'正在自动归档':'分类已更新');
    }
    if(f.id==='quiz-form'){const payload=quizPayload(f);const signature=JSON.stringify(payload);if(f.dataset.signature!==signature){f.dataset.requestId=crypto.randomUUID();f.dataset.signature=signature;}const t=await post(`/courses/${state.course.id}/assessments`,{...payload,request_id:f.dataset.requestId});if(!sameView(scope))return;await openAssessment(t.id);}
    if(f.id==='point-form'){
      const data=Object.fromEntries(new FormData(f));
      if(f.dataset.id){
        data.merge_into=Number(data.merge_into)||null;
        await api('/knowledge-points/'+f.dataset.id,{method:'PATCH',body:JSON.stringify(data)});
      }else{
        await post(`/courses/${state.course.id}/knowledge-points`,data);
      }
      if(!sameView(scope))return;
      $('#modal').close();await renderNotebook();
    }
    if(f.id==='assessment-answer'){
      const taskId=state.assessment.task.id,index=state.quizIndex;
      const values=new FormData(f).getAll('answer');
      const raw=values.join(',');
      const answer=f.classList?.contains('code-console')?raw:raw.trim();
      await submitPracticeAnswer(f,`/assessment-questions/${f.dataset.id}`,answer);
      if(!sameView(scope))return;
      await renderAssessment(taskId,index);
    }
  }catch(err){toast(err.message);}finally{b.disabled=false;if(f.classList?.contains('code-console'))b.textContent='提交 AI 批改 ↗';}
});
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-action]');if(!b||b.disabled||state.busy)return;const a=b.dataset.action,scope=viewScope();
  try{
    if(a==='new-course')courseModal();if(a==='rename-course')courseModal(true);
    if(a==='refresh-recommendations')await loadRecommendations();
    if(a==='recommended-practice')await startRecommendedAssessment(b.dataset.topicKey,b);
    if(a==='recommendation-evidence')await openAssessment(Number(b.dataset.id),0,Number(b.dataset.questionId));
    if(a==='material-detail'||a==='material-page')await materialDetail(Number(b.dataset.id),Number(b.dataset.page)||1);
    if(a==='material-rename')materialRenameModal(Number(b.dataset.id));
    if(a==='material-category')materialCategoryModal(Number(b.dataset.id));
    if(a==='material-delete'){
      const m=state.materialItems.find(item=>item.id===Number(b.dataset.id));
      if(!m)return;
      viewRequest('source-modal');
      modal('删除课程资料？',`<p>确认从本课程删除「${esc(materialName(m))}」？</p>
        <div class="row"><button class="btn secondary" data-action="close-modal">取消</button>
        <button class="btn danger" data-action="confirm-material-delete" data-id="${m.id}">确认删除</button></div>`);
    }
    if(a==='confirm-material-delete'){
      const epoch=state.modalEpoch;
      b.disabled=true;
      try{
        await api(`/materials/${b.dataset.id}`,{method:'DELETE'});
        if(!sameView(scope))return;
        if(state.modalEpoch===epoch)$('#modal').close();
        await loadMaterials();
        if(sameView(scope))toast('资料已删除');
      }finally{b.disabled=false;}
    }
    if(a==='retry-task'){b.disabled=true;await post(`/study-tasks/${b.dataset.id}/retry`);if(!sameView(scope))return;if(state.view==='assessment')await renderAssessment(state.assessment.task.id,state.quizIndex);else await renderStudyView(state.view);}
    if(a==='retry-textbook-outline'){
      b.disabled=true;
      await post(`/materials/${Number(b.dataset.id)}/textbook-outline`);
      if(sameView(scope))await renderNotebook();
    }
    if(a==='point-sources'||a==='source-page')await pointSources(Number(b.dataset.id),Number(b.dataset.page)||1);
    if(a==='point-textbook')await openPointTextbook(Number(b.dataset.id));
    if(a==='organize-textbook'){
      if(state.course?.name==='数据库系统概论')return;
      const scope=viewScope();
      b.disabled=true;
      try{
        await post(`/materials/${Number(b.dataset.id)}/textbook-notes`);
        if(sameView(scope)){
          state.textbookNotesStart={scope,id:Number(b.dataset.id),promise:Promise.resolve()};
          await renderNotebook();
        }
      }finally{b.disabled=false;}
    }
    if(a==='outline-textbook')openOutlineTextbook(b.dataset.outlinePath,b.dataset.notePage?Number(b.dataset.notePage):null);
    if(a==='textbook-page')turnTextbookPage(b);
    if(a==='keyword'){
      const list=$('#knowledge-list'),word=b.dataset.word;
      const filter=list.dataset.keyword===word?null:state.notebook.keywords.find(k=>k.name===word);
      list.dataset.keyword=filter?.name||'';
      const book=state.notebook.textbook_outline;
      const {outline,pointsHTML}=notebookSections(state.notebook,book,filter,new Set(),openNotebookOutline(book));
      if(book)$('#notebook-outline-content').innerHTML=outline;
      list.innerHTML=pointsHTML;
      for(const btn of b.parentElement.querySelectorAll('[data-word]'))btn.setAttribute('aria-pressed',String(btn.dataset.word===filter?.name));
    }
    if(a==='point-add'||a==='point-edit'){
      const p=a==='point-edit'?state.notebook.points.find(x=>x.id===Number(b.dataset.id)):null;
      const merge=p?`<label>合并到已有知识点（可选）<select name="merge_into"><option value="">不合并</option>${state.notebook.points.filter(x=>x.id!==p.id).map(x=>`<option value="${x.id}">${esc(x.name)}</option>`).join('')}</select></label>`:'';
      modal(p?'修正知识点':'添加知识点',`<form id="point-form" data-id="${p?.id||''}">
        <label>名称<input name="name" value="${esc(p?.name)}" maxlength="100" required></label>
        <label>章节<input name="chapter" value="${esc(p?.chapter)}" maxlength="100" required></label>
        <label>说明<textarea name="description" maxlength="3000" required>${esc(p?.description)}</textarea></label>
        ${merge}<button class="btn" type="submit">${p?'保存修正':'添加知识点'}</button></form>`);
    }
    if(a==='open-assessment')await openAssessment(Number(b.dataset.id),Number(b.dataset.index)||0,Number(b.dataset.questionId)||null);
    if(a==='quiz-prev'||a==='quiz-next')await openAssessment(state.assessment.task.id,state.quizIndex+(a==='quiz-prev'?-1:1));
    if(a==='study-page'){
      if(state.view==='materials'){state.page=Number(b.dataset.page);await loadMaterials();}
      else if(state.view==='assessments')await turnQuestionPage(Number(b.dataset.page));
    }
    if(a==='material-tab'){state.materialTab=b.dataset.tab;state.materialPage=1;renderMaterials();}
    if(a==='material-list-page'){state.materialPage=Number(b.dataset.page);renderMaterials();}
  }catch(err){toast(err.message);}finally{b.disabled=false;}
});
document.addEventListener('change',async e=>{
  const control=e.target;
  if(control.form?.id==='material-form'){
    const form=control.form;
    if(control.name==='attachment_only')updateMaterialUploadMode(form);
    if(control.name==='file'){
      form.materialBatch=Array.from(control.files,file=>({file,status:'queued',error:''}));
      form.elements.display_name.value='';
      renderMaterialBatch(form);
    }
  }
  if(control.name==='basis'&&control.form?.id==='quiz-form')syncQuizBasis(control.form);
  if(control.id!=='course-select')return;
  const value=control.value;
  if(value==='new'||value==='rename'){
    control.value=state.course?.id||'';
    if(state.busy){toast('请等待当前回答完成');return;}
    courseModal(value==='rename');
    return;
  }
  try{await switchCourse(Number(value));}catch(err){toast(err.message);}
});
