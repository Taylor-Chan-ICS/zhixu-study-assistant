'use strict';

// A receipt proves when the server last saw this visible page. Each tab keeps its own.
let presenceTimer, presenceReceipt, presenceUser, presenceCourse, presenceEpoch=0, presenceBusy=false;
async function growthPulse(receipt, courseId, keepalive=false){
  const response=await fetch('/api/v1/growth/heartbeat',{
    method:'POST',credentials:'same-origin',keepalive,
    headers:{'X-Requested-With':'StudyAssistant','Content-Type':'application/json'},
    body:JSON.stringify({receipt:receipt||null,course_id:courseId})
  });
  if(response.ok)return response.json();
}
async function stopGrowthPresence(){
  clearTimeout(presenceTimer);
  const receipt=presenceReceipt, courseId=presenceCourse;
  presenceEpoch++;
  presenceReceipt=null;
  presenceUser=null;
  presenceCourse=null;
  presenceBusy=false;
  if(receipt)try{await growthPulse(receipt,courseId,true);}catch{/* The next visit starts a fresh interval. */}
}
function startGrowthPresence(){
  if(!state.user||!state.course||document.visibilityState!=='visible')return;
  if(presenceUser===state.user.id&&presenceCourse===state.course.id)return;
  clearTimeout(presenceTimer);
  const epoch=++presenceEpoch;
  presenceUser=state.user.id;
  presenceCourse=state.course.id;
  presenceReceipt=null;
  presenceBusy=false;
  async function tick(){
    if(epoch!==presenceEpoch||presenceBusy)return;
    if(!state.user||state.user.id!==presenceUser||state.course?.id!==presenceCourse){void stopGrowthPresence();return;}
    presenceBusy=true;
    try{
      const result=await growthPulse(presenceReceipt,presenceCourse);
      if(epoch!==presenceEpoch)return;
      presenceReceipt=result?.receipt;
      const page=growthPage;
      if(result && page?.today && growthCurrent(page)){
        if(result.today!==page.today)void renderGrowth();
        else if(page.trendEnd===page.today)void loadGrowthTrend(page);
      }
    }catch{/* A gap beyond the server grace period is excluded from the total. */}
    finally{
      if(epoch===presenceEpoch){
        presenceBusy=false;
        presenceTimer=setTimeout(tick,25000);
      }
    }
  }
  void tick();
}
globalThis.growthPresence={start:startGrowthPresence,stop:stopGrowthPresence};
document.addEventListener('visibilitychange',()=>{
  if(document.visibilityState==='visible')startGrowthPresence();else void stopGrowthPresence();
});
globalThis.addEventListener('pagehide',()=>{void stopGrowthPresence();});
globalThis.addEventListener('pageshow',()=>{if(document.visibilityState==='visible')startGrowthPresence();});

let growthPage=null;
const growthWeekdays=['一','二','三','四','五','六','日'];
function growthCurrent(page){return Boolean(page && page===growthPage && sameView(page.scope));}
function growthDate(iso){return new Date(iso+'T12:00:00Z');}
function growthDateLabel(iso,options){
  return new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',...options}).format(growthDate(iso));
}
function growthDayLabel(iso){return growthDateLabel(iso,{month:'long',day:'numeric',weekday:'long'});}
function growthMonthStart(iso,delta=0){
  const d=growthDate(iso);
  return new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+delta,1,12)).toISOString().slice(0,10);
}
function durationParts(seconds){
  if(seconds<60 && seconds>0)return [seconds,'秒'];
  const minutes=Math.floor(seconds/60);
  return minutes>=60?[Math.floor(minutes/60),'小时',minutes%60,'分']:[minutes,'分钟'];
}
function growthDuration(seconds){
  const [value,unit,rest,smallUnit]=durationParts(seconds);
  return `<span>${value}<small>${unit}</small></span>${rest?`<span>${rest}<small>${smallUnit}</small></span>`:''}`;
}
function growthStats(data){
  const metric=(label,symbol,value)=>`<article class="growth-metric">
    <div class="growth-metric-label">${icon(symbol)}<span>${label}</span></div><div class="growth-value">${value}</div></article>`;
  return metric('已刷题数','banks',`<span>${data.practiced}<small>题</small></span>`)+
    `<article class="growth-metric growth-ring-metric"><div class="growth-metric-label"><span>答题正确率</span></div><div class="growth-ring" style="--percent:${data.graded?Math.min(100,100*data.correct/data.graded):0}%" role="img" aria-label="${data.graded?`已判定 ${data.graded} 题，正确 ${data.correct} 题`:'当天没有已判定的作答'}"><span>${data.graded?Number((100*data.correct/data.graded).toFixed(1))+'%':'—'}</span></div><small>正确 ${data.correct} / 已判定 ${data.graded} 题</small></article>`+
    metric('累计在线时长','clock',growthDuration(data.online_seconds));
}
function growthShiftDay(day,delta){const d=growthDate(day);d.setUTCDate(d.getUTCDate()+delta);return d.toISOString().slice(0,10);}
async function loadGrowthTrend(page){
  const request=page.trendRequest=(page.trendRequest||0)+1, end=page.trendEnd||page.today;
  const start=page.trendStart||growthShiftDay(end,-13);
  const container=$('#growth-trend'); if(!container)return;
  container.innerHTML='<p class="growth-message">正在读取每日在线记录…</p>';
  try{
    const {daily:rows}=await api(`/growth/activity-range?start=${start}&end=${end}`);
    if(!growthCurrent(page)||request!==page.trendRequest)return;
    const max=Math.max(60,...rows.map(x=>x.seconds));
    const points=rows.map((r,i)=>`${rows.length===1?50:(i*100/(rows.length-1)).toFixed(2)},${(90-r.seconds/max*75).toFixed(2)}`).join(' ');
    const dots=rows.map((r,i)=>`<circle cx="${rows.length===1?50:(i*100/(rows.length-1)).toFixed(2)}" cy="${(90-r.seconds/max*75).toFixed(2)}" r="1.1" fill="#c66c3d" tabindex="0"><title>${r.day}：${Math.floor(r.seconds/3600)} 小时 ${Math.floor(r.seconds%3600/60)} 分 ${r.seconds%60} 秒</title></circle>`).join('');
    container.innerHTML=`<div class="growth-trend-summary"><div><span>区间累计 · 前台在线</span><strong>${growthDuration(rows.reduce((a,r)=>a+r.seconds,0))}</strong></div></div><div class="growth-plot"><div class="growth-yaxis"><span>${Math.ceil(max/60)} 分</span><span>0</span></div><svg class="growth-chart" viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="${start} 至 ${end} 每日在线时长"><path d="M 0 90 L ${points.replaceAll(' ',' L ')} L 100 90 Z" fill="rgba(207,121,73,.16)"/><polyline points="${points}" fill="none" stroke="#c66c3d" stroke-width="1.5" vector-effect="non-scaling-stroke"/>${dots}</svg></div><div class="growth-axis"><span>${start}</span><span>${end}</span></div><form id="growth-range-form" class="growth-range-form"><label>开始日期<input type="date" name="start" value="${start}" max="${page.today}" required></label><label>结束日期<input type="date" name="end" value="${end}" max="${page.today}" required></label><button type="submit">查看区间</button></form><p class="growth-chart-note">最多查看 366 天；将鼠标移到数据点可查看当天时长。</p>`;
  }catch(e){if(growthCurrent(page)&&request===page.trendRequest)growthError('#growth-trend',e.message,'trend-retry');}
}
async function loadGrowthDistribution(page){
  const container=$('#growth-distribution'); if(!container)return;
  try{
    const low=page.minScore??1, high=page.maxScore??99;
    const d=await api(`/growth/question-distribution?min_score=${low}&max_score=${high}`);
    if(!growthCurrent(page))return;
    const parts=[['满分',d.full,'#be6639'],['0 分',d.zero,'#d99567'],['未做',d.unanswered,'#e7c4a9'],['未评分',d.ungraded,'#b9afa6'],['其他分数',d.other,'#ede6df']];
    const selected=page.distSelection??'full', values={full:d.full,zero:d.zero,unanswered:d.unanswered,custom:d.custom,ungraded:d.ungraded,other:d.other};
    const keys=['full','zero','unanswered','ungraded','other'];
    let offset=0;const arcs=parts.map(([label,n,color])=>{const length=d.total?n/d.total*100:0;const arc=`<circle cx="50" cy="50" r="42" pathLength="100" fill="none" stroke="${color}" stroke-width="10" stroke-dasharray="${length} ${100-length}" stroke-dashoffset="${-offset}"><title>${label} ${n} 题</title></circle>`;offset+=length;return arc;}).join('');
    container.innerHTML=`<div class="growth-distribution-layout"><div class="growth-donut" role="img" aria-label="题目分布圆环图"><svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="42" fill="none" stroke="#ede6df" stroke-width="10"/>${arcs}</svg><div><strong>${values[selected]}/${d.total}</strong><span>题目 / 总题数</span></div></div><div class="growth-legend">${parts.map(([label,n,c],i)=>`<button type="button" data-dist="${keys[i]}" aria-pressed="${selected===keys[i]}"><i style="background:${c}"></i><span>${label}</span><b>${d.total?(n/d.total*100).toFixed(1):'0.0'}%</b></button>`).join('')}<button type="button" data-dist="custom" aria-pressed="${selected==='custom'}"><i class="growth-custom-dot"></i><span>自选 ${low}–${high} 分</span><b>${d.total?(d.custom/d.total*100).toFixed(1):'0.0'}%</b></button><form id="growth-score-form"><label>最低分<input name="min" type="number" min="0" max="100" value="${low}" required></label><label>最高分<input name="max" type="number" min="0" max="100" value="${high}" required></label><button type="submit">查询</button></form></div></div><p class="growth-chart-note">当前课程题目，按每题最近一次作答统计。自选区间可与其他类别重叠，不计入圆环分段。</p>`;
  }catch(e){if(growthCurrent(page))growthError('#growth-distribution',e.message,'distribution-retry');}
}
async function refreshGrowthStats(page,background=false){
  const day=page.selected,request=++page.statsRequest;
  page.statsLoading=true;
  if(!background){
    const date=$('#growth-stats-day');
    date.dateTime=day;date.textContent=growthDayLabel(day);
    $('#growth-stats').innerHTML='<p class="growth-message" role="status">正在读取当日统计…</p>';
  }
  try{
    const data=await api('/growth/daily-summary?day='+day);
    if(growthCurrent(page)&&request===page.statsRequest)$('#growth-stats').innerHTML=growthStats(data);
  }catch(e){
    if(!background&&growthCurrent(page)&&request===page.statsRequest)growthError('#growth-stats',e.message,'stats-retry');
  }finally{
    if(request===page.statsRequest)page.statsLoading=false;
  }
}
function growthCalendar(page){
  const first=growthDate(page.month);
  const numDays=new Date(Date.UTC(first.getUTCFullYear(),first.getUTCMonth()+1,0)).getUTCDate();
  const offset=(first.getUTCDay()+6)%7;
  const cells=Array.from({length:offset},()=>'<span></span>');
  const counts=new Map();
  for(const todo of page.todos)counts.set(todo.day,(counts.get(todo.day)||0)+1);
  for(let day=1;day<=numDays;day++){
    const iso=page.month.slice(0,8)+String(day).padStart(2,'0');
    const count=counts.get(iso)||0;
    cells.push(`<button type="button" class="growth-day${iso===page.today?' is-today':''}" data-growth="select" data-date="${iso}"
      aria-pressed="${iso===page.selected}" aria-label="${iso}${iso===page.today?'，今天':''}，${count} 项待办">
      ${day}${count?'<i aria-hidden="true"></i>':''}</button>`);
  }
  return `<div class="growth-month"><strong>${growthDateLabel(page.month,{year:'numeric',month:'long'})}</strong>
    <div><button class="growth-today" data-growth="today">今天</button><button class="growth-arrow prev" aria-label="上个月" data-growth="prev">${icon('chevron')}</button><button class="growth-arrow" aria-label="下个月" data-growth="next">${icon('chevron')}</button></div></div>
    <div class="growth-grid"><div class="growth-weekdays">${growthWeekdays.map(day=>`<span>${day}</span>`).join('')}</div>
    <div class="growth-days">${cells.join('')}</div></div>`;
}
function paintGrowthCalendar(page){
  if(!growthCurrent(page))return;
  const container=$('#growth-calendar'), active=document.activeElement;
  const action=container.contains(active)?active.dataset.growth:null;
  container.innerHTML=growthCalendar(page);
  if(action){
    const selector=action==='select'?'[aria-pressed="true"]':`[data-growth="${action}"]`;
    container.querySelector(selector)?.focus({preventScroll:true});
  }
}
function paintGrowthAgenda(page){
  if(!growthCurrent(page))return;
  const date=$('#growth-agenda-day'), progress=$('#growth-agenda-progress'), container=$('#growth-agenda');
  date.dateTime=page.selected;date.textContent=growthDayLabel(page.selected);
  progress.textContent='';
  if(page.monthLoading){
    container.innerHTML='<p class="growth-message" role="status">正在读取待办…</p>';
    return;
  }
  if(page.monthError){growthError('#growth-agenda',page.monthError,'calendar-retry');return;}
  const previous=$('#growth-new'), sameDay=previous?.dataset.day===page.selected;
  const draft=sameDay?previous.value:'';
  const previousKey=sameDay?previous.dataset.requestId:'';
  const refocus=sameDay&&previous===document.activeElement;
  const entries=page.todos.filter(t=>t.day===page.selected);
  if(entries.length)progress.textContent=`${entries.filter(t=>t.done).length} / ${entries.length} 已完成`;
  container.innerHTML=`
    <ul>${entries.map(t=>`<li><label><input type="checkbox" data-growth="toggle" data-id="${t.id}" ${t.done?'checked':''}><span>${esc(t.title)}</span></label>
      <button type="button" class="growth-remove" data-growth="remove" data-id="${t.id}" title="删除待办" aria-label="删除待办：${esc(t.title)}">${icon('close')}</button></li>`).join('')}</ul>
    ${entries.length?'':'<p class="growth-empty">这一天还没有待办。</p>'}
    <form id="growth-todo-form"><input id="growth-new" data-day="${page.selected}" data-request-id="${esc(previousKey||'')}" aria-label="待办内容" placeholder="添加待办…" maxlength="140" required value="${esc(draft)}" ${page.todoSaving?'readonly':''}>
    <button type="submit" aria-label="添加待办" ${page.todoSaving?'disabled':''}>${icon('plus')}<span>添加</span></button></form>`;
  if(refocus)$('#growth-new').focus({preventScroll:true});
}
function growthError(node,message,action){
  $(node).innerHTML=`<p class="growth-message" role="alert">${esc(message)} <button data-growth="${action}">重试</button></p>`;
}
async function loadGrowthMonth(page){
  const request=++page.monthRequest;
  const month=page.month;
  page.monthLoading=true;page.monthError='';
  paintGrowthCalendar(page);
  paintGrowthAgenda(page);
  try{
    const todos=await api('/growth/todos?month='+month);
    if(!growthCurrent(page)||request!==page.monthRequest)return;
    page.todos=todos;
    if(month===growthMonthStart(page.today))page.todayTodos=todos.filter(t=>t.day===page.today);
  }catch(e){
    if(growthCurrent(page)&&request===page.monthRequest)page.monthError=e.message;
  }finally{
    if(growthCurrent(page)&&request===page.monthRequest){
      page.monthLoading=false;
      paintGrowthCalendar(page);
      paintGrowthAgenda(page);
      paintGrowthPlanActions(page);
    }
  }
}
function paintGrowthPlan(page){
  const item=page.plan.items[page.planIndex];
  $('#growth-plan').innerHTML=`<article class="growth-suggestion"><h3>${esc(item.title)}</h3><p>${esc(item.detail)}</p></article>`;
}
function paintGrowthPlanActions(page){
  if(!growthCurrent(page)||!page.plan)return;
  const item=page.plan.items[page.planIndex];
  const added=page.todayTodos.some(t=>t.day===page.plan.day&&
    (t.request_id===item.request_id||(t.request_id.startsWith('daily-plan-')&&t.title===item.title)));
  const add=$('#growth-plan-add'),next=$('#growth-plan-next');
  $('#growth-plan-actions').hidden=false;
  add.disabled=added||page.planSaving||page.planLoading;
  add.innerHTML=`${icon(added?'check':'plus')}${added?'已加入今日待办':'加入今日待办'}`;
  next.setAttribute('aria-disabled',String(page.planLoading));
  next.innerHTML=page.planLoading?'正在生成…':`换一条${icon('arrow')}`;
}
async function loadGrowthPlan(page,regenerate=false){
  if(page.planLoading)return;
  const previous=page.plan?.items[page.planIndex], feedback=$('#growth-plan-feedback');
  page.planLoading=true;
  feedback.hidden=true;
  if(previous)paintGrowthPlanActions(page);
  else $('#growth-plan').innerHTML='<p class="growth-message" role="status">正在整理今日建议…</p>';
  try{
    const plan=await post(regenerate?'/growth/plan?regenerate=true':'/growth/plan');
    if(!growthCurrent(page))return;
    page.plan=plan;
    page.planIndex=previous?Math.max(0,plan.items.findIndex(item=>item.title!==previous.title||item.detail!==previous.detail)):0;
    paintGrowthPlan(page);
  }catch(e){
    if(!growthCurrent(page))return;
    if(previous){feedback.textContent=e.message;feedback.hidden=false;}
    else growthError('#growth-plan',e.message,'plan-retry');
  }finally{
    page.planLoading=false;
    paintGrowthPlanActions(page);
  }
}
async function renderGrowth(){
  const page={scope:viewScope(),today:null,monthRequest:0,statsRequest:0,todos:[],todayTodos:[],planIndex:0};
  growthPage=page;
  const workspace=$('#workspace');
  workspace.innerHTML='<div class="loading" role="status">正在读取学习记录…</div>';
  try{
    const data=await api('/growth/daily-summary');
    if(!growthCurrent(page))return;
    page.today=page.selected=data.today;
    page.month=growthMonthStart(data.today);
    workspace.innerHTML=`<div class="growth-board">
      ${heading('', '成长中心', state.course ? '当前课程：'+esc(state.course.name) : '')}
      <div class="growth-overview">
        <section class="growth-card growth-trend-card"><header><h2>在线时长</h2><span>每日趋势</span></header><div id="growth-trend" aria-live="polite"></div></section>
        <section class="growth-card growth-distribution-card"><header><h2>答题小记</h2></header><div id="growth-distribution" aria-live="polite"></div></section>
      </div>
      <div class="growth-columns">
        <section class="growth-card" aria-labelledby="growth-calendar-title">
          <header><span class="growth-heading-icon">${icon('calendar')}</span><h2 id="growth-calendar-title">日历</h2></header>
          <div class="growth-panel-body" id="growth-calendar"></div>
        </section>
        <section class="growth-card" aria-labelledby="growth-agenda-title">
          <header><span class="growth-heading-icon">${icon('assessments')}</span><h2 id="growth-agenda-title">每日待办</h2></header>
          <div class="growth-panel-body">
            <div class="growth-agenda-title"><time class="growth-panel-day" id="growth-agenda-day"></time><span id="growth-agenda-progress"></span></div>
            <div class="growth-agenda" id="growth-agenda"></div>
          </div>
        </section>
      </div>
      <section class="growth-card growth-plan-card" aria-labelledby="growth-plan-title">
        <header><span class="growth-heading-icon">${icon('target')}</span><h2 id="growth-plan-title">AI 学习建议</h2></header>
        <div class="growth-panel-body" id="growth-plan" aria-live="polite"></div>
        <div class="growth-plan-actions" id="growth-plan-actions" hidden>
          <button type="button" class="growth-plan-add" id="growth-plan-add" data-growth="plan-add"></button>
          <button type="button" class="growth-plan-switch" id="growth-plan-next" data-growth="plan-next"></button>
        </div>
        <p class="growth-message" id="growth-plan-feedback" role="alert" hidden></p>
      </section>
    </div>`;
    page.trendEnd=page.today; page.trendStart=growthShiftDay(page.today,-13);
    await Promise.all([loadGrowthMonth(page),loadGrowthPlan(page),loadGrowthTrend(page),loadGrowthDistribution(page)]);
  }catch(e){if(growthCurrent(page))growthError('#workspace',e.message,'retry');}
}
function changeGrowthDay(page,date){
  if(date===page.selected)return;
  page.selected=date;
  const month=growthMonthStart(date);
  if(month===page.month){paintGrowthCalendar(page);paintGrowthAgenda(page);}
  else{page.month=month;page.todos=[];void loadGrowthMonth(page);}
}
async function saveGrowthTodo(page,body){
  const row=await post('/growth/todos',body);
  if(!growthCurrent(page))return;
  if(row.day===page.today&&!page.todayTodos.some(t=>t.id===row.id))page.todayTodos.push(row);
  if(growthMonthStart(row.day)===page.month){
    if(page.monthLoading)void loadGrowthMonth(page);
    else if(!page.todos.some(t=>t.id===row.id))page.todos.push(row);
  }
  return row;
}
document.addEventListener('input',e=>{
  if(e.target.id==='growth-new')delete e.target.dataset.requestId;
  if(e.target.id==='growth-trend-range'&&growthCurrent(growthPage)){const page=growthPage;page.trendOffset=Number(e.target.value);page.trendEnd=growthShiftDay(page.today,-page.trendOffset);clearTimeout(page.trendTimer);page.trendTimer=setTimeout(()=>loadGrowthTrend(page),180);}
});
document.addEventListener('submit',async e=>{
  if(e.target.id==='growth-range-form'){e.preventDefault();const p=growthPage, f=e.target; if(f.elements.start.value>f.elements.end.value){toast('开始日期不能晚于结束日期');return;} if((growthDate(f.elements.end.value)-growthDate(f.elements.start.value))/86400000>365){toast('最多查看 366 天');return;} p.trendStart=f.elements.start.value;p.trendEnd=f.elements.end.value;void loadGrowthTrend(p);return;}
  if(e.target.id==='growth-score-form'){e.preventDefault();const p=growthPage,lo=Number(e.target.elements.min.value),hi=Number(e.target.elements.max.value);if(lo>hi){toast('最低分不能高于最高分');return;}p.minScore=lo;p.maxScore=hi;p.distSelection='custom';void loadGrowthDistribution(p);return;}
  if(e.target.id!=='growth-todo-form')return;
  e.preventDefault();
  const page=growthPage, input=$('#growth-new'),title=input.value.trim(),button=e.target.querySelector('button');
  if(!title||page?.todoSaving||!growthCurrent(page))return;
  page.todoSaving=true;
  button.disabled=true;input.readOnly=true;
  let saved=false;
  try{
    input.dataset.requestId||=crypto.randomUUID();
    const row=await saveGrowthTodo(page,{day:page.selected,title,request_id:input.dataset.requestId});
    if(!row)return;
    const current=$('#growth-new');
    if(current?.dataset.requestId===row.request_id){current.value='';delete current.dataset.requestId;}
    paintGrowthCalendar(page);
    saved=row.day===page.selected;
  }catch(e){if(growthCurrent(page))toast(e.message);}
  finally{
    page.todoSaving=false;
    if(growthCurrent(page)){
      paintGrowthAgenda(page);
      if(saved)$('#growth-new')?.focus({preventScroll:true});
    }
  }
});
document.addEventListener('click',async e=>{
  const dist=e.target.closest('[data-dist]');if(dist&&growthCurrent(growthPage)){growthPage.distSelection=dist.dataset.dist;void loadGrowthDistribution(growthPage);return;}
  const b=e.target.closest('[data-growth]'),page=growthPage;
  if(!b||b.disabled||b.getAttribute('aria-disabled')==='true'||!growthCurrent(page))return;
  const action=b.dataset.growth;
  try{
    if(action==='retry'){void renderGrowth();return;}
    if(action==='plan-retry'){await loadGrowthPlan(page);return;}
    if(action==='plan-next'){
      if(page.planIndex+1<page.plan.items.length){
        page.planIndex++;
        paintGrowthPlan(page);paintGrowthPlanActions(page);
      }else await loadGrowthPlan(page,true);
      return;
    }
    if(action==='calendar-retry'){void loadGrowthMonth(page);return;}
    if(action==='stats-retry'){void refreshGrowthStats(page);return;}
    if(action==='trend-retry'){void loadGrowthTrend(page);return;}
    if(action==='distribution-retry'){void loadGrowthDistribution(page);return;}
    if(action==='select'||action==='today'||action==='next'||action==='prev'){
      const date=action==='select'?b.dataset.date:action==='today'?page.today:growthMonthStart(page.month,action==='next'?1:-1);
      changeGrowthDay(page,date);
      return;
    }
    b.disabled=true;
    if(action==='plan-add'){
      const {day,items}=page.plan, {title,request_id}=items[page.planIndex];
      page.planSaving=true;
      try{
        const row=await saveGrowthTodo(page,{day,title,request_id});
        if(row){paintGrowthCalendar(page);paintGrowthAgenda(page);toast('已加入今日待办');}
      }finally{page.planSaving=false;}
      return;
    }
    const id=Number(b.dataset.id),item=page.todos.find(t=>t.id===id);
    if(!item)return;
    if(action==='toggle'){
      const updated=await api('/growth/todos/'+id,{method:'PATCH',body:JSON.stringify({done:b.checked})});
      if(growthCurrent(page))page.todos=page.todos.map(t=>t.id===id?updated:t);
    }else if(action==='remove'){
      await api('/growth/todos/'+id,{method:'DELETE'});
      if(growthCurrent(page)){
        page.todos=page.todos.filter(t=>t.id!==id);
        page.todayTodos=page.todayTodos.filter(t=>t.id!==id);
      }
    }
    if(growthCurrent(page)&&page.monthLoading&&growthMonthStart(item.day)===page.month)void loadGrowthMonth(page);
    paintGrowthCalendar(page);paintGrowthAgenda(page);
  }catch(e){if(growthCurrent(page)){if(action==='toggle')b.checked=!b.checked;toast(e.message);}}
  finally{
    if(action==='toggle'||action==='remove')b.disabled=false;
    if(action==='plan-add'||action==='remove')paintGrowthPlanActions(page);
  }
});
