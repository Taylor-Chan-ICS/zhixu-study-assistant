'use strict';

// A receipt proves when the server last saw this visible page. Each tab keeps its own.
let presenceTimer, presenceReceipt, presenceUser, presenceEpoch=0, presenceBusy=false;
async function growthPulse(receipt, keepalive=false){
  const response=await fetch('/api/v1/growth/heartbeat',{
    method:'POST',credentials:'same-origin',keepalive,
    headers:{'X-Requested-With':'StudyAssistant','Content-Type':'application/json'},
    body:JSON.stringify({receipt:receipt||null})
  });
  if(response.ok)return response.json();
}
async function stopGrowthPresence(){
  clearTimeout(presenceTimer);
  const receipt=presenceReceipt;
  presenceEpoch++;
  presenceReceipt=null;
  presenceUser=null;
  presenceBusy=false;
  if(receipt)try{await growthPulse(receipt,true);}catch{/* The next visit starts a fresh interval. */}
}
function startGrowthPresence(){
  if(!state.user||document.visibilityState!=='visible')return;
  if(presenceUser===state.user.id)return;
  clearTimeout(presenceTimer);
  const epoch=++presenceEpoch;
  presenceUser=state.user.id;
  presenceReceipt=null;
  presenceBusy=false;
  async function tick(){
    if(epoch!==presenceEpoch||presenceBusy)return;
    if(!state.user||state.user.id!==presenceUser){void stopGrowthPresence();return;}
    presenceBusy=true;
    try{
      const result=await growthPulse(presenceReceipt);
      if(epoch!==presenceEpoch)return;
      presenceReceipt=result?.receipt;
      if(result && growthPage?.today && growthCurrent(growthPage)){
        if(result.today!==growthPage.today)void renderGrowth();
        else void refreshGrowthStats(growthPage);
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
  return `${value}<small>${unit}</small>${rest?`<span>${rest}</span><small>${smallUnit}</small>`:''}`;
}
function growthStats(data){
  const chartMax=Math.max(60,...data.daily.map(x=>x.seconds));
  const range=data.daily.map(x=>{
    const height=Math.ceil(6*x.seconds/chartMax);
    const minutes=Math.floor(x.seconds/60);
    return `<i class="growth-bar level-${height}" title="${esc(x.day)} · ${minutes} 分钟"></i>`;
  }).join('');
  const metric=(label,symbol,value,note,extra='')=>`<article class="growth-metric">
    <div class="growth-metric-label">${icon(symbol)}${label}</div><div class="growth-value">${value}</div>
    <div class="growth-metric-note">${note}</div>${extra}</article>`;
  return metric('已刷题数','banks',data.practiced+'<small>题</small>','题库与考察合计 · 按题去重')+
    metric('答题正确率','target',data.graded?Number((100*data.correct/data.graded).toFixed(1))+'<small>%</small>':'—',
      data.graded?`最近一次作答 · 已判定 ${data.graded} 题，答对 ${data.correct} 题`:'有明确对错的作答后显示')+
    metric('累计在线时长','clock',growthDuration(data.online_seconds),
      `前台在线 · 近 7 天 ${Math.floor(data.daily.reduce((n,x)=>n+x.seconds,0)/60)} 分钟`,
      `<div class="growth-bars" aria-label="近七天每日在线时长">${range}</div>`);
}
async function refreshGrowthStats(page){
  try{
    const data=await api('/growth/summary');
    if(growthCurrent(page))$('#growth-stats').innerHTML=growthStats(data);
  }catch{/* Keep the last confirmed totals while reconnecting. */}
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
  const container=$('#growth-calendar'), previous=$('#growth-new');
  const draft=previous?.dataset.day===page.selected?previous.value:'';
  const previousKey=previous?.dataset.day===page.selected?previous.dataset.requestId:'';
  const entries=page.todos.filter(t=>t.day===page.selected);
  container.innerHTML=growthCalendar(page)+`<div class="growth-agenda">
    <div class="growth-agenda-title"><h3>${growthDateLabel(page.selected,{month:'long',day:'numeric',weekday:'long'})}</h3>
    <span>${entries.filter(t=>t.done).length} / ${entries.length} 已完成</span></div>
    <ul>${entries.map(t=>`<li><label><input type="checkbox" data-growth="toggle" data-id="${t.id}" ${t.done?'checked':''}><span>${esc(t.title)}</span></label>
      <button class="growth-remove" data-growth="remove" data-id="${t.id}" title="删除待办" aria-label="删除待办：${esc(t.title)}">${icon('close')}</button></li>`).join('')}</ul>
    ${entries.length?'':'<p class="growth-empty">这一天还没有待办。</p>'}
    <form id="growth-todo-form"><input id="growth-new" data-day="${page.selected}" data-request-id="${esc(previousKey||'')}" aria-label="待办内容" placeholder="添加这一天的待办…" maxlength="140" required value="${esc(draft)}">
    <button type="submit" aria-label="添加待办">${icon('plus')}<span>添加</span></button></form></div>`;
}
function growthError(node,message,action){
  $(node).innerHTML=`<p class="growth-message" role="alert">${esc(message)} <button data-growth="${action}">重试</button></p>`;
}
async function loadGrowthMonth(page){
  const request=++page.monthRequest;
  const month=page.month;
  $('#growth-calendar').innerHTML='<p class="growth-message" role="status">正在读取日历…</p>';
  try{
    const todos=await api('/growth/todos?month='+month);
    if(!growthCurrent(page)||request!==page.monthRequest)return;
    page.todos=todos;
    if(month===growthMonthStart(page.today)){
      page.added=new Set(todos.filter(t=>t.day===page.today).map(t=>t.request_id));
    }
    paintGrowthCalendar(page);
    paintGrowthPlan(page);
  }catch(e){
    if(growthCurrent(page)&&request===page.monthRequest)growthError('#growth-calendar',e.message,'calendar-retry');
  }
}
function paintGrowthPlan(page){
  if(!growthCurrent(page)||!page.plan)return;
  const p=page.plan;
  const generated=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(p.generated_at));
  const mode={ai:'AI 生成',offline:'离线基础建议',fallback:'模型暂不可用 · 基础建议'}[p.mode];
  $('#growth-plan').innerHTML=`<div class="growth-plan-meta">${esc(mode)} · 每日更新一次</div>
    <ol>${p.items.map((item,i)=>{
      const key='daily-plan-'+p.day+'-'+i;
      const added=page.todos.some(t=>t.request_id===key)||page.added.has(key);
      return `<li><div><h3>${esc(item.title)}</h3><p>${esc(item.detail)}</p>
      <button class="growth-plan-add" data-growth="plan-add" data-index="${i}" ${added?'disabled':''}>${icon(added?'check':'plus')}${added?'已加入今日待办':'加入今日待办'}</button></div></li>`;
    }).join('')}</ol><footer>${icon('clock')} 本次生成于 <time datetime="${esc(p.generated_at)}">${esc(generated)}</time></footer>`;
}
async function loadGrowthPlan(page){
  $('#growth-plan').innerHTML='<p class="growth-message" role="status">正在根据错题和提问记录整理今日建议…</p>';
  try{
    const plan=await post('/growth/plan');
    if(!growthCurrent(page))return;
    page.plan=plan;paintGrowthPlan(page);
  }catch(e){if(growthCurrent(page))growthError('#growth-plan',e.message,'plan-retry');}
}
async function renderGrowth(){
  const page={scope:viewScope(),today:null,monthRequest:0,todos:[],added:new Set()};
  growthPage=page;
  const workspace=$('#workspace');
  workspace.innerHTML=heading('','成长中心','')+'<p class="growth-message" role="status">正在读取学习记录…</p>';
  try{
    const data=await api('/growth/summary');
    if(!growthCurrent(page))return;
    page.today=page.selected=data.today;
    page.month=growthMonthStart(data.today);
    workspace.innerHTML=`<div class="growth-board"><header class="growth-heading"><div><h1>成长中心</h1><p>全部课程的学习记录</p></div><time datetime="${data.today}">${icon('calendar')}${growthDateLabel(data.today,{year:'numeric',month:'long',day:'numeric',weekday:'long'})}</time></header>
      <section class="growth-metrics" id="growth-stats" aria-label="学习概览">${growthStats(data)}</section>
      <div class="growth-columns"><section class="growth-card"><header><span class="growth-heading-icon">${icon('calendar')}</span><h2>待办日历</h2></header><div id="growth-calendar"></div></section>
      <section class="growth-card growth-plan-card"><header><span class="growth-heading-icon">${icon('target')}</span><h2>AI 学习建议</h2></header><div id="growth-plan" aria-live="polite"></div></section></div></div>`;
    await Promise.all([loadGrowthMonth(page),loadGrowthPlan(page)]);
  }catch(e){if(growthCurrent(page))growthError('#workspace',e.message,'retry');}
}
function changeGrowthMonth(page,date){
  page.selected=date;
  const month=growthMonthStart(date);
  if(month===page.month){paintGrowthCalendar(page);return;}
  page.month=month;page.todos=[];void loadGrowthMonth(page);
}
async function saveGrowthTodo(page,body){
  const row=await post('/growth/todos',body);
  if(!growthCurrent(page))return;
  if(row.day.slice(0,7)===page.month.slice(0,7)&&!page.todos.some(t=>t.id===row.id)){
    page.todos.push(row);
  }
  return row;
}
document.addEventListener('input',e=>{
  if(e.target.id==='growth-new')delete e.target.dataset.requestId;
});
document.addEventListener('submit',async e=>{
  if(e.target.id!=='growth-todo-form')return;
  e.preventDefault();
  const page=growthPage, input=$('#growth-new'),title=input.value.trim(),button=e.target.querySelector('button');
  if(!title||button.disabled||!growthCurrent(page))return;
  button.disabled=true;input.readOnly=true;
  try{
    input.dataset.requestId||=crypto.randomUUID();
    const row=await saveGrowthTodo(page,{day:page.selected,title,request_id:input.dataset.requestId});
    if(!row)return;
    input.value='';delete input.dataset.requestId;
    paintGrowthCalendar(page);$('#growth-new')?.focus();
  }catch(e){if(growthCurrent(page))toast(e.message);}
  finally{button.disabled=false;input.readOnly=false;}
});
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-growth]'),page=growthPage;
  if(!b||b.disabled||!growthCurrent(page))return;
  const action=b.dataset.growth;
  try{
    if(action==='retry'){void renderGrowth();return;}
    if(action==='plan-retry'){void loadGrowthPlan(page);return;}
    if(action==='calendar-retry'){void loadGrowthMonth(page);return;}
    if(action==='select'||action==='today'||action==='next'||action==='prev'){
      const date=action==='select'?b.dataset.date:action==='today'?page.today:growthMonthStart(page.month,action==='next'?1:-1);
      changeGrowthMonth(page,date);
      $('#growth-calendar [aria-pressed="true"]')?.focus({preventScroll:true});
      return;
    }
    b.disabled=true;
    if(action==='plan-add'){
      const i=Number(b.dataset.index),key='daily-plan-'+page.plan.day+'-'+i;
      const row=await saveGrowthTodo(page,{day:page.plan.day,title:page.plan.items[i].title,request_id:key});
      if(row){page.added.add(key);paintGrowthCalendar(page);paintGrowthPlan(page);toast('已加入今日待办');}
      return;
    }
    const id=Number(b.dataset.id),item=page.todos.find(t=>t.id===id);
    if(!item)return;
    if(action==='toggle'){
      const updated=await api('/growth/todos/'+id,{method:'PATCH',body:JSON.stringify({done:b.checked})});
      if(growthCurrent(page))page.todos=page.todos.map(t=>t.id===id?updated:t);
    }else if(action==='remove'){
      await api('/growth/todos/'+id,{method:'DELETE'});
      if(growthCurrent(page)){page.todos=page.todos.filter(t=>t.id!==id);page.added.delete(item.request_id);}
    }
    paintGrowthCalendar(page);paintGrowthPlan(page);
  }catch(e){if(growthCurrent(page)){if(action==='toggle')b.checked=!b.checked;toast(e.message);}}
  finally{b.disabled=false;}
});
