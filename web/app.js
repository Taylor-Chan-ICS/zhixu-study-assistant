'use strict';
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = v => v ? new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(v)) : '';
const types = {single_choice:'单选题',multiple_choice:'多选题',true_false:'判断题',short_answer:'简答题',extended_answer:'综合题',code:'代码题'};
const answerStyles={basic:{label:'基础讲解',description:'解释概念和条件，必要时举例。'},concise:{label:'简洁回答',description:'直接给出结论和关键说明。'},detailed:{label:'详细讲解',description:'展开定义、推导步骤和常见易错点。'},guided:{label:'逐步引导',description:'通过提示分步解题。'},review:{label:'考前复习',description:'整理核心结论、易混点和复习提纲。'}};
function answerStyleInfo(value=state.user?.answer_style){return answerStyles[value]||answerStyles.basic;}
function answerStyleOptions(){return Object.entries(answerStyles).map(([value,style])=>`<option value="${value}" ${state.user?.answer_style===value?'selected':''}>${style.label}</option>`).join('');}
const iconPaths={growth:'M4 19h16 M6 15l5-5 3 3 6-8 M15 5h5v5',calendar:'M3 6h18v15H3z M3 10h18 M7 3v5 M17 3v5',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M12 6v6l4 2',target:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0 M12 12h.01',chat:'M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8z',materials:'M4 4h6l2 3h8v13H4z',notebook:'M4 4h7a3 3 0 0 1 3 3v14a4 4 0 0 0-4-2H4z M14 7a3 3 0 0 1 3-3h3v15h-2a4 4 0 0 0-4 2',history:'M3 11a9 9 0 1 1 2.7 7 M3 4v7h7 M12 7v5l3 2',assessments:'M9 4H5v17h14V4h-4 M9 3h6v4H9z M8 12l2 2 5-5 M8 18h7',banks:'M5 3h14v18H5z M8 7h8 M8 11h8 M8 15h5',menu:'M4 6h16 M4 12h16 M4 18h16',plus:'M12 5v14 M5 12h14',arrow:'M5 12h14 M13 6l6 6-6 6',upload:'M12 16V4 M7 9l5-5 5 5 M4 16v4h16v-4',copy:'M9 9h12v12H9z M5 15H3V3h12v2',dialogue:'M14 13H9l-4 3v-3H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2z M18.5 8H20a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2h-1v3l-4-3h-3a2 2 0 0 1-2-2v-1 M6.5 8.5h5',chevron:'M9 5l7 7-7 7',close:'M6 6l12 12 M6 18L18 6',check:'M5 12l4 4L19 6',search:'M21 21l-5-5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',logout:'M9 4H4v16h5 M13 8l4 4-4 4 M8 12h13','practice-center':'M9 4H5v17h14V4h-4 M9 3h6v4H9z M8 12l2 2 5-5 M8 18h7',paperclip:'M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48',file:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6',image:'M3 5h18v14H3z M8.5 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3 M21 16l-5-5L5 21',sheet:'M4 4h16v16H4z M4 10h16 M4 15h16 M10 4v16'};
Object.assign(iconPaths, {
  home: 'M3 11l9-8 9 8 M5 9v11h14V9 M10 20v-6h4v6',
  account: 'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0z M4 21v-3a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v3',
});
function attachmentIcon(name){
  const n=(name||'').toLowerCase();
  if(/\.(png|jpg|jpeg|gif|webp)$/.test(n))return icon('image');
  if(/\.(csv|xlsx)$/.test(n))return icon('sheet');
  return icon('file');
}
function icon(name,cls=''){return `<svg class="ui-icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${iconPaths[name]||iconPaths.chat}"/></svg>`;}
function modelName(){return (state.aiStatus?.mode||state.health?.ai_mode)==='mock'?'离线示例':state.user?.ai_model||state.aiStatus?.model||state.health?.model||'AI 助手';}
function modelBadgeClass(){return (state.aiStatus?.mode||state.health?.ai_mode)==='mock'?'mock':state.aiStatus?.status==='verified'?'verified':'unverified';}
function updateModelBadge(){const badge=$('.topbar [data-action="ai-info"]');if(badge){badge.className='model-badge '+modelBadgeClass();badge.innerHTML='<span class="dot"></span>'+esc(modelName());}}
function inlineMarkdown(value){
  const source=String(value),parts=source.split(/(`[^`\n]+`|\[[^\]\n]+\]\([^\s)]+\)|\\\([^\n]+?\\\)|\$(?![$\s])(?:\\.|[^\\$\n])+?\$(?![$\d]))/g);
  return parts.map((part,i)=>{
    if(i%2&&part.startsWith('`'))return '<code>'+esc(part.slice(1,-1))+'</code>';
    if(i%2&&part.startsWith('[')){const m=part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);if(m&&/^https?:\/\//i.test(m[2]))return `<a href="${esc(m[2])}" target="_blank" rel="noopener noreferrer">${esc(m[1])}</a>`;}
    if(i%2&&part.startsWith('\\('))return globalThis.studyMath?.render(part.slice(2,-2))||esc(part);
    if(i%2&&part.startsWith('$')&&!/[\\$]$/.test(parts[i-1])&&!/\s\$$/.test(part))return globalThis.studyMath?.render(part.slice(1,-1))||esc(part);
    return esc(part).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>').replace(/__([^_\n]+)__/g,'<strong>$1</strong>').replace(/\*([^*\n]+)\*/g,'<em>$1</em>').replace(/~~([^~\n]+)~~/g,'<del>$1</del>');
  }).join('');
}
function markdownFormula(lines,index){
  const line=lines[index].trim();
  const opening=line.startsWith('$$')?'$$':line.startsWith('\\[')?'\\[':'';
  if(!opening||!globalThis.studyMath)return null;
  const closing=opening==='$$'?'$$':'\\]';
  let end=index,source;
  if(line.length>4&&line.endsWith(closing))source=line.slice(2,-2);
  else if(line===opening){
    const offset=lines.slice(index+1,index+61).findIndex(value=>value.trim()===closing);
    if(offset<0)return null;
    end=index+offset+1;
    source=lines.slice(index+1,end).join('\n');
  }else return null;
  const html=globalThis.studyMath.render(source,true);
  return html?{html,end}:null;
}
// A deliberately small Markdown renderer: raw HTML and executable URLs stay text.
function markdown(value){
  const lines=String(value??'').replace(/\r\n?/g,'\n').split('\n'),out=[];
  const isBlock=s=>/^\s*(```|#{1,4}\s|[-*+]\s|\d+[.)]\s|>\s?|\$\$|\\\[)/.test(s);
  for(let i=0;i<lines.length;){const line=lines[i];
    if(!line.trim()){i++;continue;}
    const fence=line.match(/^\s*```([\w+-]*)\s*$/);
    if(fence){const code=[];i++;while(i<lines.length&&!/^\s*```\s*$/.test(lines[i]))code.push(lines[i++]);if(i<lines.length)i++;const text=code.join('\n');out.push(`<figure class="code-block"><figcaption><span>${esc(fence[1]||'代码')}</span><button type="button" data-action="copy-code" data-copy="${esc(encodeURIComponent(text))}">${icon('copy')}复制代码</button></figcaption><pre><code>${esc(text)}</code></pre></figure>`);continue;}
    const formula=markdownFormula(lines,i);
    if(formula){out.push(formula.html);i=formula.end+1;continue;}
    const heading=line.match(/^\s*(#{1,4})\s+(.+)$/);
    if(heading){const n=Math.min(4,heading[1].length+1);out.push(`<h${n}>${inlineMarkdown(heading[2])}</h${n}>`);i++;continue;}
    if(/^\s*([-*_])(?:\s*\1){2,}\s*$/.test(line)){out.push('<hr>');i++;continue;}
    if(line.includes('|')&&i+1<lines.length&&/^\s*\|?\s*:?-{3,}:?\s*\|[\s|:\-]*$/.test(lines[i+1])){const cells=s=>s.trim().replace(/^\||\|$/g,'').split('|').slice(0,12);const head=cells(line);i+=2;const rows=[];while(i<lines.length&&lines[i].includes('|')&&lines[i].trim())rows.push(cells(lines[i++]));out.push(`<div class="table-scroll"><table><thead><tr>${head.map(c=>'<th>'+inlineMarkdown(c.trim())+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(c=>'<td>'+inlineMarkdown(c.trim())+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`);continue;}
    const list=line.match(/^\s*([-*+]|\d+[.)])\s+(.+)$/);
    if(list){const ordered=/\d/.test(list[1]),tag=ordered?'ol':'ul',items=[];while(i<lines.length){const m=lines[i].match(/^\s*([-*+]|\d+[.)])\s+(.+)$/);if(!m||/\d/.test(m[1])!==ordered)break;items.push('<li>'+inlineMarkdown(m[2])+'</li>');i++;}out.push(`<${tag}>${items.join('')}</${tag}>`);continue;}
    if(/^\s*>/.test(line)){const quote=[];while(i<lines.length&&/^\s*>/.test(lines[i]))quote.push(inlineMarkdown(lines[i++].replace(/^\s*>\s?/,'')));out.push('<blockquote>'+quote.join('<br>')+'</blockquote>');continue;}
    const paragraph=[line];i++;while(i<lines.length&&lines[i].trim()&&!isBlock(lines[i])&&!(lines[i].includes('|')&&lines[i+1]?.includes('---')))paragraph.push(lines[i++]);out.push('<p>'+paragraph.map(inlineMarkdown).join('<br>')+'</p>');
  }
  return out.join('');
}
const diagramLabels=new Map([['chen_er','陈氏 ER 图'],['economics','经济模型图'],['coordinate_plot','坐标图'],['concept_graph','关系图']]);
function diagramUrl(value,id,download=false){
  const number=Number(id);
  if(typeof value!=='string'||!Number.isSafeInteger(number)||number<1)return '';
  const expected=`/api/v1/messages/${number}/diagram.svg${download?'?download=true':''}`;
  return value===expected?value:'';
}
function diagramInfo(message){
  const diagram=message.diagram,label=diagramLabels.get(diagram?.kind);
  if(message.role!=='assistant'||message.status!=='success'||!label)return null;
  const svg=diagramUrl(diagram.svg_url,message.id),download=diagramUrl(diagram.download_url,message.id,true);
  if(!svg||!download)return null;
  return {id:Number(message.id),kind:diagram.kind,label,title:String(diagram.title||label).slice(0,160),svg,download};
}
function diagramHTML(message,expanded=false){
  const diagram=diagramInfo(message);
  if(!diagram)return '';
  const chen=diagram.kind==='chen_er';
  const alt=chen?`${diagram.title}，矩形实体、菱形联系、椭圆属性的陈氏 ER 图`:diagram.title;
  const legend=chen?'<p class="chen-diagram-legend">矩形：实体 · 菱形：联系 · 椭圆：属性 · 下划线：主键 · 1 / M / N：基数</p>':'';
  return `<figure class="chen-diagram${expanded?' chen-diagram-expanded':''}"><figcaption><strong>${esc(diagram.title)}</strong><span>${diagram.label}</span></figcaption><div class="chen-diagram-viewport" tabindex="0" aria-label="${expanded?'可横向滚动查看完整图示':diagram.label}"><img class="chen-diagram-image" src="${diagram.svg}" alt="${esc(alt)}" loading="${expanded?'eager':'lazy'}"><div class="chen-diagram-error" hidden role="status"><p>图示暂未加载，请重试；登录失效时请重新登录后查看。</p><button type="button" class="btn quiet" data-action="retry-diagram" data-id="${diagram.id}" data-url="${diagram.svg}">重新加载图片</button></div></div>${legend}<div class="row wrap chen-diagram-actions">${expanded?'':`<button type="button" class="btn secondary" data-action="view-diagram" data-id="${diagram.id}">查看大图 ↗</button>`}<a class="btn quiet" href="${diagram.download}" download>下载 SVG ↓</a><button type="button" class="btn quiet" data-action="download-diagram-png" data-id="${diagram.id}" data-url="${diagram.svg}" data-kind="${diagram.kind}">下载 PNG ↓</button></div></figure>`;
}
async function openMessageDiagram(id){
  if(!Number.isSafeInteger(Number(id))||Number(id)<1)throw new Error('图示编号不正确');
  const request=viewRequest('source-modal'),message=await api('/messages/'+Number(id));
  if(!currentRequest(request))return;
  const diagram=diagramInfo(message);
  if(!diagram)throw new Error('这条回答没有可查看的图示');
  modal(diagram.title,diagramHTML(message,true));
}
function saveDiagramBlob(blob,filename){
  const url=URL.createObjectURL(blob),link=document.createElement('a');
  try{link.href=url;link.download=filename;document.body.append(link);link.click();}
  finally{link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
}
async function downloadDiagramPNG(id,value,button){
  const url=diagramUrl(value,id);
  if(!url)throw new Error('图示下载地址不正确');
  const scope=viewScope();
  if(button)button.disabled=true;
  let objectUrl;
  try{
    const response=await fetch(url,{credentials:'same-origin',headers:{'X-Requested-With':'StudyAssistant'}});
    if(!response.ok)throw new Error(response.status===401?'请重新登录后下载图示':'图示下载失败，请刷新后重试');
    if(!response.headers.get('content-type')?.toLowerCase().startsWith('image/svg+xml'))throw new Error('图示文件格式不正确，请刷新后重试');
    const svg=await response.blob();
    if(!sameView(scope))return;
    objectUrl=URL.createObjectURL(svg);
    const image=await new Promise((resolve,reject)=>{const img=new Image();img.onload=()=>resolve(img);img.onerror=()=>reject(new Error('图示无法转换为 PNG，可下载 SVG 查看'));img.src=objectUrl;});
    if(!sameView(scope))return;
    const width=image.naturalWidth,height=image.naturalHeight;
    if(!Number.isFinite(width)||!Number.isFinite(height)||width<=0||height<=0||width>8192||height>8192)throw new Error('图示尺寸不适合导出 PNG，请下载 SVG');
    const scale=Math.min(2,Math.sqrt(16000000/(width*height))),canvas=document.createElement('canvas');
    canvas.width=Math.ceil(width*scale);canvas.height=Math.ceil(height*scale);
    const context=canvas.getContext('2d');
    if(!context)throw new Error('当前浏览器无法导出 PNG，请下载 SVG');
    context.fillStyle='#fff';context.fillRect(0,0,canvas.width,canvas.height);context.drawImage(image,0,0,canvas.width,canvas.height);
    const png=await new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(new Error('PNG 导出失败，可下载 SVG 查看')),'image/png'));
    if(sameView(scope)){
      const name=(diagramLabels.get(button?.dataset?.kind)||diagramLabels.get('chen_er')).replaceAll(' ','');
      saveDiagramBlob(png,`${name}-${Number(id)}.png`);toast('PNG 图片已生成');
    }
  }finally{if(objectUrl)URL.revokeObjectURL(objectUrl);if(button)button.disabled=false;}
}
async function copyText(text){if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(text);else{const field=document.createElement('textarea');field.value=text;field.style.position='fixed';field.style.opacity='0';document.body.append(field);field.select();const ok=document.execCommand('copy');field.remove();if(!ok)throw new Error('复制失败，请选择文字手动复制');}}
const state = {view:'chat', user:null, health:null, points:[], conversations:[], cid:null, messages:[], messagePage:1, messageTotal:0, page:1, bank:null, question:null, busy:false, preview:null, anchorId:null, drafts:{}, historySearches:new Map(), historyReturnCourse:null, practiceTab:'assessments', materialTab:'all', materialPage:1, materialItems:[], pendingAttachments:[]};
let toastTimer;
let pendingHistoryNavigation=false;
function viewScope(){return {view:state.view,epoch:state.viewEpoch||0,course:state.course?.id,user:state.user?.id};}
function sameView(scope){return scope.view===state.view&&scope.epoch===(state.viewEpoch||0)&&scope.course===state.course?.id&&scope.user===state.user?.id;}
function beginView(view){state.view=view;state.viewEpoch=(state.viewEpoch||0)+1;return viewScope();}
function viewRequest(name){state.viewRequests??={};const request=(state.viewRequests[name]||0)+1;state.viewRequests[name]=request;return {...viewScope(),name,request};}
function currentRequest(scope){return sameView(scope)&&state.viewRequests?.[scope.name]===scope.request;}
function toast(text){$('#toast').textContent=text;$('#toast').classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').classList.remove('visible'),4500);}
async function api(path, {responseType, ...options}={}){
  const epoch=state.courseEpoch||0;
  if(state.course&&(/^\/(knowledge-points|conversations|history|my-questions|question-banks|questions|growth)(?:[/?]|$)/.test(path)||path.startsWith('/question-banks/preview'))) {
    path+=(path.includes('?')?'&':'?')+'course_id='+state.course.id;
  }
  const headers={'X-Requested-With':'StudyAssistant',...(options.body instanceof FormData?{}:{'Content-Type':'application/json'})};
  const res=await fetch('/api/v1'+path,{credentials:'same-origin',...options,headers:{...headers,...options.headers}})
    .catch(()=>{throw new Error('无法连接服务，请检查网络后重试。');});
  let data;
  if(res.status===204)data=null;
  else if(res.ok&&responseType==='blob')data=await res.blob();
  else if(res.ok&&responseType==='chat-stream'&&res.headers.get('content-type')?.startsWith('application/x-ndjson'))data=await readChatStream(res);
  else{try{data=await res.json();}catch{throw new Error('服务暂时不可用，请稍后重试。');}}
  if(!res.ok){if(res.status===401 && !/^\/auth\/(login|register)$/.test(path)){state.user=null;renderLogin();}throw new Error(data.error?.message || '请求失败');}
  if(epoch!==(state.courseEpoch||0) && !/^\/(health|me|auth)/.test(path))throw new Error('课程已切换。');
  return data;
}
const post=(path,data)=>api(path,{method:'POST',body:data===undefined?undefined:JSON.stringify(data)});
async function postChat(path,data){
  const stream=globalThis.mobileStudy?.enabled()&&globalThis.ReadableStream&&globalThis.TextDecoder;
  const headers={'X-Chat-Ticket':crypto.randomUUID()};
  let finished=false,timer;
  async function checkQueue(){
    try{
      const {queued}=await api('/chat-queue',{headers});
      if(finished)return;
      const label=$('.thinking strong');
      if(label)label.textContent=queued?'正在排队，等待模型响应…':'正在回答…';
      if(queued)timer=setTimeout(checkQueue,5000);
    }catch{/* A status check must not interrupt the answer. */}
  }
  timer=setTimeout(checkQueue,1500);
  try{
    return await api(path,{
      method:'POST',
      body:data===undefined?undefined:JSON.stringify(data),
      headers:stream?{...headers,Accept:'application/x-ndjson'}:headers,
      responseType:stream?'chat-stream':'json',
    });
  }finally{
    finished=true;
    clearTimeout(timer);
  }
}
async function readChatStream(response){
  const reader=response.body.getReader(),decoder=new TextDecoder();
  let buffer='';
  const interrupted='回答连接已中断，可在历史会话中查看已保存的问题。';
  try{
    while(true){
      const {value,done}=await reader.read().catch(()=>{throw new Error(interrupted);});
      if(done)throw new Error(interrupted);
      buffer+=decoder.decode(value,{stream:true});
      const lines=buffer.split('\n');
      buffer=lines.pop();
      for(const line of lines){
        if(!line.trim())continue;
        const event=JSON.parse(line);
        if(event.type==='preview')showChatPreview(event.text);
        if(event.type==='result')return event.data;
        if(event.type==='error')throw new Error(event.message);
      }
    }
  }finally{
    reader.cancel().catch(()=>{});
    reader.releaseLock();
  }
}
const tags = pts => (pts||[]).map(p=>`<span class="tag">${esc(p.name)}</span>`).join('');
function pointOptions(selected=[],counts=false){return state.points.map(p=>`<option value="${p.id}" ${selected.includes(p.id)?'selected':''}>${esc(p.name)}${counts?'（'+(p.history_count||0)+' 条）':''}</option>`).join('');}
function chatDraftKey(){return `study:draft:${state.user?.id}:course:${state.course?.id}:chat:${state.cid||'new'}`;}
function readDraft(){const key=chatDraftKey();if(key in state.drafts)return state.drafts[key];try{return sessionStorage.getItem(key)||'';}catch{return '';}}
function writeDraft(value,key=chatDraftKey()){state.drafts[key]=value;try{if(value)sessionStorage.setItem(key,value);else sessionStorage.removeItem(key);}catch{}}
function saveChatDraft(){const input=$('#chat-input');if(input)writeDraft(input.value);}
function clearUserDrafts(){const prefix=`study:draft:${state.user?.id}:`;try{for(let i=sessionStorage.length-1;i>=0;i--){const key=sessionStorage.key(i);if(key?.startsWith(prefix))sessionStorage.removeItem(key);}}catch{}state.drafts={};}

function modal(title,content){state.modalEpoch=(state.modalEpoch||0)+1;$('#modal-content').innerHTML=`<div class="modal-header"><h2>${esc(title)}</h2><button data-action="close-modal" aria-label="关闭">×</button></div>${content}`;if(!$('#modal').open)$('#modal').showModal();}
function aiInfoCurrent(panel){return !!panel&&state.aiInfo===panel&&panel.modalEpoch===state.modalEpoch&&currentRequest(panel.request)&&$('#modal').open;}
function modelSettingsHTML(panel){
  const models=panel.models||[],selected=state.user?.ai_model||panel.data?.model||'',active=models.find(model=>model.id===selected);
  const disabled=panel.loading||panel.modelsLoading||panel.checking||!!state.preferencePending||state.busy||!models.length||(models.length===1&&!!active);
  const groups=new Map();
  for(const model of models){
    const provider=model.provider||'';
    if(!groups.has(provider))groups.set(provider,[]);
    groups.get(provider).push(`<option value="${esc(model.id)}" ${model.id===selected?'selected':''}>${esc(model.label||model.id)}</option>`);
  }
  let options=Array.from(groups,([provider,items])=>provider&&groups.size>1?
    `<optgroup label="${esc(provider)}">${items.join('')}</optgroup>`:items.join('')).join('');
  if(!active)options=`<option value="${esc(selected)}" selected disabled>${esc(panel.modelsLoading?'加载模型中…':selected?selected+'（当前模型）':'暂无可选模型')}</option>`+options;
  const help=active?.supports_images===false?'该模型仅支持文字。图片答疑和扫描页整理可选 DeepSeek V4.1 Flash。':'';
  const message=panel.modelsError||[!panel.modelsLoading&&panel.modelsNotice,help].filter(Boolean).join(' ');
  const feedback=message?`<p id="ai-model-help" class="${panel.modelsError?'ai-check-error':'small muted'}" role="${panel.modelsError?'alert':'status'}">${esc(message)}</p>`:'';
  return `<section class="ai-model-settings"><label for="ai-model-select">在线模型</label><select id="ai-model-select" ${message?'aria-describedby="ai-model-help"':''} ${disabled?'disabled':''}>${options}</select>${feedback}${panel.modelsError?'<button type="button" class="btn quiet" data-action="ai-models">重试</button>':''}${state.preferencePending?'<p class="small muted" role="status">保存中…</p>':''}</section>`;
}
function aiInfoHTML(panel){
  const info=panel.data;
  const reported=['demo','not_checked','not_configured','verified'].includes(info?.status)?info.status:'not_checked';
  const status=panel.loading?'loading':panel.checking?'checking':panel.error?'failed':reported;
  const labels={loading:'加载中',checking:'检查中',demo:'离线示例',not_checked:'未检查',not_configured:'缺少 API 密钥',verified:'已连接',failed:info?'连接失败':'加载失败'};
  const online=['openai','deepseek'].includes(info?.mode);
  const configured=online&&info.key_configured;
  const verifiedAt=status==='verified'&&info.checked_at&&Number.isFinite(Date.parse(info.checked_at))?fmt(info.checked_at):'';
  const verifiedLatency=status==='verified'&&Number.isFinite(info.latency_ms)?Math.round(info.latency_ms)+' ms':'';
  const metadata=[verifiedAt,verifiedLatency].filter(Boolean).join(' · ');
  const error=panel.error?`<p class="ai-check-error" role="alert">${esc(panel.error)}</p>`:'';
  const action=configured?`<button type="button" class="btn" data-action="ai-check" ${panel.loading||panel.checking||state.preferencePending?'disabled':''}>${icon('check')}检查连接</button>`:
    !info&&panel.error?'<button type="button" class="btn" data-action="ai-info">重新加载</button>':'';
  return `<div class="ai-info">
    <div class="ai-provider"><span class="ai-provider-mark">${icon('dialogue')}</span>
      <h3>${esc(online?info.provider||'在线模型':'模型连接')}</h3>
      <span class="ai-status-pill ${status}" role="status">${labels[status]}</span>
    </div>
    ${error}
    ${status==='not_configured'?'<p class="small muted">请管理员在服务器 .env 或服务环境中配置 OPENAI_API_KEY 或 DEEPSEEK_API_KEY 后重启。</p>':''}
    ${status==='verified'?'<p class="small muted">已验证密钥和模型列表，未检查账户余额或实际生成能力。</p>':''}
    ${online&&(info.any_configured||configured)?modelSettingsHTML(panel):''}
    ${action?`<div class="ai-check-actions">${action}${metadata?`<span class="ai-check-meta">${esc(metadata)}</span>`:''}</div>`:''}
  </div>`;
}
function renderAiInfo(panel){if(aiInfoCurrent(panel))$('#modal-content').innerHTML=`<div class="modal-header"><h2>AI 设置</h2><button data-action="close-modal" aria-label="关闭">×</button></div>${aiInfoHTML(panel)}`;}
async function openAiInfo(){
  if(state.preferencePending){toast('请等待设置保存完成后再打开');return;}
  viewRequest('source-modal');
  modal('AI 设置','');
  const panel={data:null,loading:true,checking:false,error:'',models:[],modelsLoading:false,modelsError:'',request:viewRequest('ai-modal'),modalEpoch:state.modalEpoch};state.aiInfo=panel;renderAiInfo(panel);
  try{const info=await api('/ai/status');if(!aiInfoCurrent(panel))return;panel.data=info;state.aiStatus=info;if(state.user&&info.model)state.user.ai_model=info.model;updateModelBadge();}
  catch(err){if(!aiInfoCurrent(panel))return;panel.error=err.message;}
  finally{panel.loading=false;renderAiInfo(panel);}
  if(aiInfoCurrent(panel)&&panel.data)await loadAiModels(panel);
}
async function loadAiModels(panel=state.aiInfo){
  if(!panel||!aiInfoCurrent(panel)||panel.modelsLoading||state.preferencePending)return;
  if(panel.data?.mode==='mock'||!(panel.data?.any_configured||panel.data?.key_configured))return;
  panel.modelsLoading=true;panel.modelsError='';renderAiInfo(panel);
  try{const catalog=await api('/ai/models');if(!aiInfoCurrent(panel))return;panel.models=Array.isArray(catalog.models)?catalog.models.filter(model=>typeof model.id==='string'):[];panel.modelsNotice=catalog.notice||(panel.models.length?'':'暂无可选模型');}
  catch(err){if(!aiInfoCurrent(panel))return;panel.models=[];panel.modelsError=err.message;}
  finally{panel.modelsLoading=false;renderAiInfo(panel);}
}
async function checkAiConnection(){
  const panel=state.aiInfo;if(!panel||!aiInfoCurrent(panel)||panel.loading||panel.checking||state.preferencePending||!panel.data?.key_configured||panel.data.mode==='mock')return;
  panel.checking=true;panel.error='';syncPreferenceControls();renderAiInfo(panel);
  try{const info=await post('/ai/check');if(!aiInfoCurrent(panel))return;panel.data=info;state.aiStatus=info;if(state.user&&info.model)state.user.ai_model=info.model;updateModelBadge();}
  catch(err){if(!aiInfoCurrent(panel))return;panel.error=err.message;state.aiStatus={...panel.data,status:'failed'};updateModelBadge();}
  finally{panel.checking=false;syncPreferenceControls();renderAiInfo(panel);}
}
function syncPreferenceControls(){
  for(const selector of ['#style-select','#mobile-style-select']){
    const style=$(selector);
    if(!style)continue;
    style.value=state.user?.answer_style||'basic';
    style.disabled=state.busy||!!state.preferencePending||!!state.aiInfo?.checking;
    style.title=answerStyleInfo().description;
  }
}
async function savePreference(field,value,control){
  const user=state.user,panel=state.aiInfo,previous=field==='answer_style'?user?.answer_style||'basic':user?.ai_model||panel?.data?.model||'';
  if(!user)return;
  if(state.busy||state.preferencePending||panel?.checking){if(control)control.value=previous;toast(state.busy?'请等待当前回答完成':panel?.checking?'请等待连接检查完成':'请等待设置保存完成');return;}
  if(value===previous)return;
  if(field==='answer_style'&&!answerStyles[value]){if(control)control.value=previous;return;}
  if(field==='ai_model'&&(!aiInfoCurrent(panel)||!panel.models?.some(model=>model.id===value))){if(control)control.value=previous;toast('请先获取可用模型列表');return;}
  const operation={user,field};state.preferencePending=operation;syncPreferenceControls();if(panel)renderAiInfo(panel);
  try{
    const result=await api('/me/preferences',{method:'PATCH',body:JSON.stringify({[field]:value})});
    if(state.user!==user||state.preferencePending!==operation)return;
    if(result.answer_style)user.answer_style=result.answer_style;if(result.ai_model)user.ai_model=result.ai_model;
    if(field==='ai_model'){
      const selected=panel.models.find(model=>model.id===user.ai_model);
      const info=state.aiStatus||panel.data;
      const changed={...info,model:user.ai_model,provider:selected?.provider||info.provider,
        mode:selected?.mode||info.mode,key_configured:true,endpoint_host:null,
        status:'not_checked',checked_at:null,latency_ms:null};
      state.aiStatus=changed;if(panel){panel.data=changed;panel.error='';}updateModelBadge();
    }
    toast(field==='ai_model'?'模型已保存':'回答方式已保存');
  }catch(err){if(state.user!==user||state.preferencePending!==operation)return;if(control)control.value=previous;toast(err.message);}
  finally{if(state.preferencePending===operation){state.preferencePending=null;if(state.user===user){syncPreferenceControls();if(panel)renderAiInfo(panel);}}}
}
function pagination(total,page,size,action='page'){const max=Math.max(1,Math.ceil(total/size));return `<div class="pagination"><button class="btn secondary" data-action="${action}" data-page="${page-1}" ${page<=1?'disabled':''}>← 上一页</button><span>${page} / ${max} 页 · ${total} 条</span><button class="btn secondary" data-action="${action}" data-page="${page+1}" ${page>=max?'disabled':''}>下一页 →</button></div>`;}
function renderLogin(mode='login',loginName=''){
  const register=mode==='register';state.authMode=register?'register':'login';
  $('#root').innerHTML=`<main class="entry-page" data-entry-design="lamp">
    <header class="entry-brand">
      <img src="/static/book-mark.svg" width="32" height="34" alt="">
      <strong>知无不言</strong><span>个人学习助手</span>
    </header>
    <section class="entry-cover" aria-labelledby="entry-title">
      <h1 id="entry-title">以问求解，<br>以练求证。</h1>
    </section>
    <div class="entry-scene" aria-label="学习场景示意">
      <div class="lamp-scene"><div class="lamp-glow" aria-hidden="true"></div><div class="lamp-art" aria-hidden="true"><div class="lamp-shade"></div><div class="lamp-neck"></div><div class="lamp-arm"></div><div class="lamp-base"></div></div><div class="lamp-caption"><span>LIGHT FOR THOUGHT</span><strong>让每一个问题，都遇见光亮。</strong></div><study-demo class="lamp-demo" role="region" aria-label="学习助手跨课程功能演示"></study-demo><div class="desk-line" aria-hidden="true"></div></div>
    </div>
    <section class="entry-access">
      <p class="mobile-offline" role="status">网络已断开，请连接后重试。</p>
      <form class="login-form ${register?'registration-form':''}" id="${register?'register-form':'login-form'}">
        <h2>${register?'创建账号':'登录账号'}</h2>
        <label for="auth-login-name">账号</label><input id="auth-login-name" name="login_name" value="${esc(loginName)}" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="${register?32:64}" ${register?'minlength="3" pattern="[A-Za-z][A-Za-z0-9_]{2,31}" aria-describedby="auth-name-hint"':''} placeholder="${register?'例如：study_2026':'输入你的账号'}" required>${register?'<p class="auth-field-hint" id="auth-name-hint">3–32 位字母、数字或下划线，以字母开头；字母不区分大小写。</p>':''}<label for="auth-password">密码</label><div class="auth-password-field"><input id="auth-password" name="password" type="password" autocomplete="${register?'new-password':'current-password'}" maxlength="200" ${register?'minlength="8" aria-describedby="auth-password-hint"':''} placeholder="${register?'设置登录密码':'输入密码'}" required><button type="button" data-action="toggle-auth-password" data-target="auth-password" aria-label="显示密码" aria-pressed="false">显示</button></div>${register?'<p class="auth-field-hint" id="auth-password-hint">8–200 个字符，至少包含一个英文字母和一个数字。</p><label for="auth-confirm-password">确认密码</label><div class="auth-password-field"><input id="auth-confirm-password" name="confirm_password" type="password" autocomplete="new-password" maxlength="200" placeholder="再次输入密码" required><button type="button" data-action="toggle-auth-password" data-target="auth-confirm-password" aria-label="显示确认密码" aria-pressed="false">显示</button></div>':''}<div id="login-error" data-auth-error role="alert" aria-live="polite"></div><button class="btn login-submit" type="submit">${register?'注册':'登录'} ${icon('arrow')}</button>
        <div class="entry-alternate" role="group" aria-label="账号访问方式">
          <span>${register?'已有账号？':'还没有账号？'}</span>
          <button type="button" data-action="auth-mode" data-mode="${register?'login':'register'}">${register?'返回登录':'注册账号'} ${icon('arrow')}</button>
        </div>
      </form>
    </section>
  </main>`;
  globalThis.studyPwa?.mountUpdate($('.entry-access'));
}
async function enterStudySpace(){
  if(!globalThis.matchMedia || !document.createElement || globalThis.matchMedia('(prefers-reduced-motion: reduce)').matches){await initialize(true);return;}
  const overlay=document.createElement('div');
  overlay.className='entry-transition entry-transition-lamp';overlay.setAttribute('role','status');overlay.setAttribute('aria-live','polite');
  overlay.innerHTML='<div class="transition-lamp-light" aria-hidden="true"><div class="transition-lamp-shade"></div><div class="transition-lamp-stem"></div><div class="transition-lamp-base"></div></div><p>正在点亮你的学习空间</p>';
  document.body.appendChild(overlay);
  try{
    const started=performance.now();
    await initialize(true);
    await new Promise(resolve=>setTimeout(resolve,Math.max(0,1450-(performance.now()-started))));
    overlay.classList.add('is-leaving');
    await new Promise(resolve=>setTimeout(resolve,350));
  }finally{overlay.remove();}
}
function switchAuthMode(mode){
  if(state.authPending)return;
  const name=$('#auth-login-name')?.value||'';
  renderLogin(mode,name);$('#auth-login-name')?.focus();
}
function toggleAuthPassword(button){
  const input=$('#'+button.dataset.target);if(!input)return;
  const show=input.type==='password';input.type=show?'text':'password';button.textContent=show?'隐藏':'显示';button.setAttribute('aria-pressed',String(show));button.setAttribute('aria-label',(show?'隐藏':'显示')+(button.dataset.target==='auth-confirm-password'?'确认密码':'密码'));
}
async function submitAuth(form){
  if(state.authPending)return;
  const button=form.querySelector('button[type=submit]'),error=form.querySelector('[data-auth-error]'),register=form.id==='register-form';
  error.innerHTML='';
  const values=new FormData(form),password=String(values.get('password')||'');let login_name=String(values.get('login_name')||'').trim();
  try{
    if(register){
      login_name=login_name.toLowerCase();
      if(!/^[a-z][a-z0-9_]{2,31}$/.test(login_name))throw new Error('账号需为3–32位字母、数字或下划线，并以字母开头');
      if(password.length<8||password.length>200||!/[A-Za-z]/.test(password)||!/[0-9]/.test(password))throw new Error('密码需为8–200个字符，至少包含一个英文字母和一个数字');
      if(password!==String(values.get('confirm_password')||''))throw new Error('两次密码不一致');
    }
    state.authPending=true;form.setAttribute('aria-busy','true');form.querySelectorAll('button').forEach(b=>b.disabled=true);button.innerHTML=(register?'正在创建账号…':'正在登录…');
    state.user=await post(register?'/auth/register':'/auth/login',{login_name,password});
    form.querySelectorAll('input[name=password],input[name=confirm_password]').forEach(input=>input.value='');
    await enterStudySpace();
  }catch(err){error.innerHTML=`<div class="error">${esc(err.message)}</div>`;}
  finally{state.authPending=false;form.setAttribute('aria-busy','false');form.querySelectorAll('button').forEach(b=>b.disabled=false);button.innerHTML=(register?'注册':'登录')+' '+icon('arrow');}
}
function shell(){
  const courses=state.courses?.map(c=>`<option value="${c.id}" ${c.id===state.course?.id?'selected':''}>${esc(c.name)}</option>`).join('');
  $('#root').innerHTML=`<div class="study-shell${state.view==='room'?' is-room-home':''}">
    <header class="study-header">
      <div class="masthead topbar">
        <button type="button" class="masthead-brand" data-action="navigate" data-view="room" aria-label="返回学习书房"><img src="/static/book-mark.svg" width="32" height="34" alt=""><strong>知无不言</strong></button>
        ${state.view==='room'?'':'<button type="button" class="room-return" data-action="navigate" data-view="room">← 返回书房</button>'}
        <div class="masthead-course">
          <select id="course-select" aria-label="选择或管理课程">
            ${courses||'<option value="">我的课程</option>'}
            <optgroup label="课程管理"><option value="new">＋ 添加课程</option>${state.course?'<option value="rename">重命名当前课程</option>':''}</optgroup>
          </select>
        </div>
        <div class="masthead-tools">
          <div class="masthead-style-picker"><label class="style-label" for="style-select">回答方式</label>
          <select id="style-select" aria-label="回答偏好" title="${answerStyleInfo().description}" ${state.busy||state.preferencePending?'disabled':''}>${answerStyleOptions()}</select></div>
          <button data-action="ai-info" class="model-badge ${modelBadgeClass()}" title="AI 设置"><span class="dot"></span>${esc(modelName())}</button>
        </div>
        <div class="masthead-account"><span>${esc(state.user.login_name)}</span><button data-action="logout" class="icon-button" title="退出登录" aria-label="退出登录">${icon('logout')}</button></div>
        <button type="button" class="mobile-account-toggle" data-action="mobile-settings" aria-label="账号与设置">${icon('account')}</button>
      </div>
      <p class="mobile-offline" role="status">网络已断开，连接后可继续学习。</p>
    </header>
    <main class="study-main"><div class="workspace" id="workspace"></div></main>
    ${globalThis.mobileStudy?.navigation(state.view)||''}
  </div>`;
  globalThis.studyPwa?.mountUpdate($('.study-header'));
}
function heading(number,title,subtitle,extra=''){return `<div class="page-heading"><div><h1>${title}</h1>${subtitle?`<p>${subtitle}</p>`:''}</div>${extra}</div>`;}
function practiceTabs(active){
  return `<div class="sub-tabs" role="tablist" aria-label="题库练习分类"><button role="tab" data-action="practice-tab" data-tab="assessments" class="${active==='assessments'?'active':''}" aria-selected="${active==='assessments'}">${icon('assessments')}<span>考察练习</span></button><button role="tab" data-action="practice-tab" data-tab="banks" class="${active==='banks'?'active':''}" aria-selected="${active==='banks'}">${icon('banks')}<span>我的题库</span></button></div>`;
}
function directory(openBranches=new Set(),open=false){
  function branch(path,label,items,count){
    const key=JSON.stringify(path);
    return `<details data-branch="${esc(key)}"${openBranches.has(key)?' open':''}><summary><span>${esc(label)}</span><small>${count} 项</small></summary><ul>${items}</ul></details>`;
  }
  let tree='';
  for(const [chapter,{sections,count}] of knowledgeChapters(state.points)){
    let items='';
    for(const [section,points] of sections){
      const leaves=points.map(p=>{
        const number=p.catalog_number==null?'':`<span class="knowledge-number">${String(p.catalog_number).padStart(3,'0')}</span>`;
        return `<li><button type="button" class="directory-point" data-action="prompt" data-text="什么是${esc(p.name)}？">${number}${esc(p.name)}</button></li>`;
      }).join('');
      items+=section?`<li>${branch([chapter,section],section,leaves,points.length)}</li>`:leaves;
    }
    tree+=branch([chapter],chapter,items,count);
  }
  return `<aside class="right-panel" id="chat-directory-panel"${open?' data-open':''}><section class="panel directory" id="chat-directory" data-course="${state.course.id}"><div class="directory-heading">${icon('notebook')}<h3>课程知识点</h3><span>${state.points.length}</span></div>${tree?`<div class="directory-tree">${tree}</div>`:'<div class="directory-empty">暂无课程知识点。</div>'}</section></aside>`;
}
function welcome(){return courseWelcome();}
function historyBackButton(){
  return state.historyReturnCourse===state.course?.id
    ? '<button class="btn secondary" data-action="return-history">← 返回检索结果</button>' : '';
}

function fmtSize(bytes){
  const n=Number(bytes);
  if(!Number.isFinite(n)||n<1)return '';
  if(n<1024)return n+' B';
  if(n<1024*1024)return (n/1024).toFixed(1)+' KB';
  return (n/1024/1024).toFixed(1)+' MB';
}
function messageAttachmentsHTML(m){
  if(!m.attachments?.length)return '';
  return `<div class="message-attachments">${m.attachments.map(a=>
    `<a class="attachment-chip sent" href="${esc(a.download_url)}" target="_blank" rel="noopener noreferrer">${attachmentIcon(a.filename)}<div class="attachment-meta"><strong>${esc(a.filename)}</strong><span>${fmtSize(a.size)}</span></div></a>`
  ).join('')}</div>`;
}
function pendingAttachmentsHTML(){
  if(!state.pendingAttachments.length)return '';
  return `<div class="pending-attachments" id="pending-attachments">${state.pendingAttachments.map(a=>
    `<div class="attachment-chip">${attachmentIcon(a.filename)}<div class="attachment-meta"><strong>${esc(a.filename)}</strong><span>${fmtSize(a.size)}</span></div><button type="button" class="attachment-remove" data-action="remove-attachment" data-id="${a.id}" aria-label="移除附件">${icon('close')}</button></div>`
  ).join('')}</div>`;
}
async function uploadAttachment(file){
  if(!file)return;
  const scope=viewScope();
  if(!state.cid){
    const c=await post('/conversations',{title:(file.name||'附件讨论').slice(0,50),course_id:state.course.id});
    if(!sameView(scope))return;
    state.cid=c.id;state.anchorId=null;updateChatHistory();await refreshConversations();
  }
  if(!sameView(scope))return;
  if(file.size>state.health.limits.upload_bytes)throw new Error('文件超过当前上传大小限制');
  const data=new FormData();data.set('file',file);
  const cid=state.cid;
  const a=await api(`/conversations/${cid}/attachments`,{method:'POST',body:data});
  if(sameView(scope)&&state.cid===cid)state.pendingAttachments.push(a);
}
async function removeAttachment(id){
  const aid=Number(id);
  if(state.cid){await api(`/conversations/${state.cid}/attachments/${aid}`,{method:'DELETE'});}
  state.pendingAttachments=state.pendingAttachments.filter(a=>a.id!==aid);
}
function messageHTML(m){const local=m.status==='sending';return `<article class="message ${m.role} ${local?'optimistic':''}" id="message-${m.id}"><div class="avatar">${m.role==='assistant'?icon('dialogue'):'我'}</div><div class="message-body"><div class="message-name"><strong>${m.role==='assistant'?'知无不言':'你'}</strong><time>${local?'正在发送':fmt(m.created_at)}</time>${m.mode==='mock'&&m.role==='assistant'?'<span class="pill mock">离线示例</span>':''}${m.role==='assistant'?`<button class="message-copy" data-action="copy-message" data-id="${m.id}" title="复制回答" aria-label="复制回答">${icon('copy')}</button>`:''}</div><div class="message-content ${m.role==='assistant'?'markdown':''}">${m.role==='assistant'?markdown(m.content)+diagramHTML(m):esc(m.content)}</div>${messageAttachmentsHTML(m)}${m.status==='failed'?`<div class="error" role="alert"><strong>这次回答未能完成</strong><br>${esc(m.error)} <button class="btn quiet" data-action="retry" data-id="${m.id}">重新尝试</button></div>`:''}${m.status==='pending'?`<div class="pending-notice">${icon('history')}问题已保存，回答正在生成或上次请求中断。<button class="btn quiet" data-action="retry" data-id="${m.id}">刷新 / 恢复</button></div>`:''}${!local?`<div class="message-footer">${tags(m.knowledge_points)}<button class="tag-edit" data-action="edit-tags" data-id="${m.id}">编辑标签</button></div>`:''}${(m.reference_ids?.length||m.material_references?.length)?`<div class="source-list"><span class="source-label">回答依据</span>${(m.reference_ids||[]).map(id=>`<button class="reference" data-action="reference" data-id="${id}">${icon('history')}历史消息 #${id}</button>`).join('')}${(m.material_references||[]).map(r=>`<button class="reference" data-action="material-detail" data-id="${r.material_id}">${icon('materials')}${esc(r.filename)}<span>${esc(r.location)}</span></button>`).join('')}</div>`:''}${m.assessment_task_id?`<button class="btn secondary assessment-entry" data-action="open-assessment" data-id="${m.assessment_task_id}">${icon('assessments')}打开本次考察 ${icon('arrow')}</button>`:''}${m.tool_trace?.some(t=>t.tool==='search_history')?`<details class="retrieval-detail"><summary>查看本次历史检索范围</summary>${m.tool_trace.filter(t=>t.tool==='search_history').map(t=>`<p>${esc(JSON.stringify(t.arguments||t.error))}</p>`).join('')}</details>`:''}</div></article>`;}
function chatHistory(open){
  const conversations=state.conversations.map(c=>`<li><button type="button" class="chat-history-item" data-action="open-conversation" data-id="${c.id}" title="${esc(c.title)}"${c.id===state.cid?' aria-current="true"':''}${state.busy?' disabled':''}>${esc(c.title)}</button></li>`).join('');
  return `<aside class="chat-history" id="chat-history" aria-labelledby="chat-history-title" data-course="${state.course.id}"${open?' data-open':''}>
    <div class="chat-history-heading">
      <h2 id="chat-history-title">历史会话</h2>
      <button type="button" class="chat-history-close" id="chat-history-close" data-action="toggle-chat-history" aria-label="收起历史会话">${icon('close')}</button>
    </div>
    <button type="button" class="chat-new" data-action="new-chat" ${state.busy?'disabled':''}>${icon('plus')}新讨论</button>
    <button type="button" class="mobile-history-search" data-action="navigate" data-view="history">${icon('search')}搜索学习记忆</button>
    <div class="chat-history-scroll" id="chat-history-scroll">${conversations?`<ul>${conversations}</ul>`:'<p class="small muted">暂无历史会话</p>'}</div>
  </aside>`;
}
function setChatHistoryOpen(open){
  const toggle=$('#chat-history-toggle');
  if(open&&$('#chat-directory-panel')?.hasAttribute('data-open'))setChatDirectoryOpen(false);
  $('#chat-history').toggleAttribute('data-open',open);
  toggle.setAttribute('aria-expanded',String(open));
  (open?$('#chat-history-close'):toggle).focus({preventScroll:true});
}
function setChatDirectoryOpen(open){
  if(open&&$('#chat-history')?.hasAttribute('data-open'))setChatHistoryOpen(false);
  $('#chat-directory-panel').toggleAttribute('data-open',open);
  const toggle=$('#chat-directory-toggle');
  toggle.setAttribute('aria-expanded',String(open));
  toggle.focus({preventScroll:true});
}
function nearChatEnd(messages){
  return messages.scrollHeight-messages.clientHeight-messages.scrollTop<64;
}
function showChatPreview(text){
  const preview=$('#chat-preview'),messages=$('#chat-messages');
  if(!preview||!messages)return;
  const stickToEnd=nearChatEnd(messages);
  preview.querySelector('.stream-preview').textContent=text;
  preview.hidden=!text;
  if(stickToEnd)messages.scrollTop=messages.scrollHeight;
}
function renderChat({loading=false,error=''}={}){
  syncPreferenceControls();
  const previous=$('#chat-directory');
  const sameDirectory=previous?.dataset?.course===String(state.course.id);
  const openBranches=new Set(sameDirectory?Array.from(previous.querySelectorAll('details[open]'),el=>el.dataset.branch):[]);
  const directoryScroll=sameDirectory?previous.scrollTop:0;
  const directoryOpen=sameDirectory&&$('#chat-directory-panel')?.hasAttribute('data-open');
  const mobile=globalThis.mobileStudy?.enabled();
  const priorMessages=mobile&&$('#chat-messages');
  const priorScroll=priorMessages&&!nearChatEnd(priorMessages)?priorMessages.scrollTop:null;
  const previousHistory=$('#chat-history');
  const sameHistory=previousHistory?.dataset?.course===String(state.course.id);
  const historyOpen=sameHistory&&previousHistory.hasAttribute('data-open');
  const historyScroll=sameHistory?$('#chat-history-scroll').scrollTop:0;
  const historyFocused=sameHistory&&previousHistory.contains(document.activeElement);
  const toggleFocused=document.activeElement?.id==='chat-history-toggle';
  const currentTitle=state.conversations.find(c=>c.id===state.cid)?.title||'当前讨论';
  const unavailable=state.busy||loading||Boolean(error);
  const pending=state.pendingMessage?messageHTML(state.pendingMessage):'';
  const preview=state.busy&&mobile?'<article class="message assistant" id="chat-preview" hidden aria-hidden="true"><div class="avatar">'+icon('dialogue')+'</div><div class="message-body"><div class="message-name"><strong>知无不言</strong></div><div class="message-content stream-preview"></div></div></article>':'';
  const thinking=state.busy?`<div class="thinking" role="status" aria-live="polite"><span class="thinking-symbol">${icon('dialogue')}</span><div><strong>正在回答…</strong></div><span class="thinking-dots"><i></i><i></i><i></i></span></div>`:'';
  const notice=loading?`<p class="loading" role="status">${state.anchorId?'正在定位原消息…':'正在读取讨论…'}</p>`:error?`<p class="error" role="alert">${esc(error)}</p>`:'';
  const messages=notice||`${state.messages.length?state.messages.map(messageHTML).join(''):state.busy?'':welcome()}${pending}${preview}${thinking}${state.messageTotal>50?pagination(state.messageTotal,state.messagePage,50,'message-page'):''}`;
  $('#workspace').innerHTML=heading('01','学习问答','',historyBackButton())+`
    <div class="chat-layout">
      ${chatHistory(historyOpen)}
      <section class="panel chat-panel" aria-label="学习对话">
        <div class="chat-toolbar${state.cid?'':' chat-toolbar-empty'}">
          <button type="button" class="chat-history-toggle" id="chat-history-toggle" data-action="toggle-chat-history" aria-expanded="${historyOpen}" aria-controls="chat-history">${icon('menu')}历史会话</button>
          ${state.cid?`<span class="chat-current-title" title="${esc(currentTitle)}">${esc(currentTitle)}</span><button type="button" class="btn quiet muted" data-action="delete-chat" aria-label="删除当前讨论" ${unavailable?'disabled':''}>删除</button>`:''}
          <button type="button" class="mobile-directory-toggle" id="chat-directory-toggle" data-action="toggle-chat-directory" aria-expanded="${Boolean(directoryOpen)}" aria-controls="chat-directory-panel">${icon('notebook')}知识点</button>
        </div>
        <div class="chat-messages" id="chat-messages" aria-busy="${state.busy||loading}">${messages}</div>
        <form id="chat-form" class="composer">
          ${pendingAttachmentsHTML()}
          <textarea id="chat-input" placeholder="输入课程问题" maxlength="12000" aria-label="问题" ${unavailable?'disabled':''} required></textarea>
          <div class="composer-bottom">
            <button type="button" class="btn quiet attach-button" data-action="attach-file" ${unavailable?'disabled':''} aria-label="添加附件">${icon('paperclip')}<span>附件</span></button>
            <input type="file" id="chat-file-input" accept=".pdf,.pptx,.docx,.txt,.md,.csv,.xlsx,.png,.jpg,.jpeg,.gif,.webp" multiple hidden>
            <small class="composer-shortcut">⌘ / Ctrl + Enter 发送</small>
            <button type="submit" class="btn send-button" ${unavailable?'disabled':''} aria-label="${state.busy?'正在生成回答':'发送问题'}">${state.busy?'生成中':icon('arrow')}</button>
          </div>
        </form>
      </section>
      ${directory(openBranches,directoryOpen)}
    </div>`;
  $('#chat-directory').scrollTop=directoryScroll;
  $('#chat-history-scroll').scrollTop=historyScroll;
  $('#chat-input').value=state.busy?'':readDraft();
  if(toggleFocused)$('#chat-history-toggle').focus({preventScroll:true});
  if(historyFocused){
    const button=historyOpen?$('#chat-history-close'):$('#chat-history [aria-current]')||$('#chat-history .chat-new');
    button?.focus({preventScroll:true});
  }
  if(state.anchorId&&!notice){const target=$('#message-'+state.anchorId);if(target){target.classList.add('message-target');target.scrollIntoView({block:'center'});}}
  else if(mobile&&!notice&&(state.messages.length||state.pendingMessage)){const messages=$('#chat-messages');messages.scrollTop=priorScroll??messages.scrollHeight;}
}

async function loadMessages(last=true){
  const scope=viewRequest('messages'),cid=state.cid;
  if(!cid){state.messages=[];state.messageTotal=0;return true;}
  const anchor=state.anchorId;
  let r=await api(`/conversations/${cid}/messages?page=${state.messagePage}${anchor?'&anchor_id='+anchor:''}`);
  if(!currentRequest(scope)||cid!==state.cid)return false;
  if(last&&!anchor&&r.total>50){const page=Math.ceil(r.total/50);r=await api(`/conversations/${cid}/messages?page=${page}`);}
  if(!currentRequest(scope)||cid!==state.cid)return false;
  state.messages=r.items;state.messageTotal=r.total;state.messagePage=r.page;
  return true;
}
function chatPage(params={}){
  return {cid:state.cid,anchorId:state.anchorId,fromHistory:false,...params};
}
function savePageHistory(view,params,mode){
  if(mode==='none'||!globalThis.history||!state.user)return;
  const page={userId:state.user.id,courseId:state.course?.id??null,view,params};
  const location=globalThis.location;
  const url=location&&(view==='growth'||location.hash==='#growth')
    ? location.pathname+location.search+(view==='growth'?'#growth':'') : undefined;
  if(mode==='replace')history.replaceState({studyPage:page},'',url);
  else if(JSON.stringify(page)!==JSON.stringify(history.state?.studyPage))history.pushState({studyPage:page},'',url);
}
function updateChatHistory(){
  const page=globalThis.history?.state?.studyPage;
  if(pendingHistoryNavigation||state.view!=='chat'||page?.view!=='chat'||page.userId!==state.user?.id||page.courseId!==state.course?.id)return;
  savePageHistory('chat',chatPage({fromHistory:state.historyReturnCourse===state.course.id}),'replace');
}
function renderNavigationError(error){
  $('#workspace').innerHTML=`<section class="panel empty"><strong>暂时无法打开此页面</strong><p role="alert">${esc(error.message)}</p></section>`;
}
async function openChatDiscussion({cid,anchorId,fromHistory},mode){
  const stayingInChat=state.view==='chat';
  if(stayingInChat)saveChatDraft();
  state.historyReturnCourse=fromHistory?state.course.id:null;
  const panel=stayingInChat?$('#chat-history'):null;
  const keepHistory=panel?.dataset?.course===String(state.course?.id);
  if(keepHistory&&panel.hasAttribute('data-open'))setChatHistoryOpen(false);
  if(state.cid!==cid||cid===null)state.pendingAttachments=[];
  state.cid=cid;
  state.anchorId=anchorId;
  state.messagePage=1;
  state.page=1;
  const scope=beginView('chat');
  savePageHistory('chat',{cid,anchorId,fromHistory},mode);
  if(keepHistory){
    if(cid!==null)renderChat({loading:true});
  }else{
    shell();
    $('#workspace').innerHTML=heading('01','学习问答',anchorId?'正在定位原消息…':'正在读取讨论…',historyBackButton());
  }
  try{
    if(await loadMessages()!==false&&sameView(scope))renderChat();
  }catch(error){
    if(sameView(scope))renderChat({error:error.message||'暂时无法读取讨论'});
  }
}

// Keep the list snapshot on both history entries. Browser Back uses the list
// entry; the in-page return button (including after a refresh) uses the detail.
function questionNavigation(view,params,mode){
  if(mode!=='push')return params;
  const current=globalThis.history?.state?.studyPage;
  if(current?.view!==state.view||current.userId!==state.user?.id||current.courseId!==state.course?.id)return params;
  const detail=view==='assessment'||view==='practice';
  if(detail&&['banks','questions','assessments'].includes(state.view)){
    const filters=state.view==='banks'&&state.myQuestionFilterCourse===state.course.id?state.myQuestionFilters:
      state.view==='questions'?state.questionFilters:'';
    const position={page:state.page,top:$('.study-main')?.scrollTop||globalThis.scrollY||0,left:$('.bank-table-scroll')?.scrollLeft||0,filters:filters||''};
    const list={...current.params,position};
    if(position.top||position.left||position.page>1||position.filters||current.params.position){
      savePageHistory(state.view,list,'replace');
    }
    return {...params,returnList:{view:state.view,params:list}};
  }
  const previous=current.params?.returnList;
  if(previous&&view===previous.view&&params.id===previous.params.id)return previous.params;
  if(previous&&detail&&view===state.view&&params.id===current.params.id)return {...params,returnList:previous};
  return params;
}
function scrollWorkspace(top=0){
  // In the installed mobile layout the main pane scrolls, not the window.
  const main=$('.study-main');
  const pane=main&&['auto','scroll'].includes(globalThis.getComputedStyle?.(main).overflowY);
  if(pane)main.scrollTop=top;
  globalThis.scrollTo?.({top:pane?0:top,left:0,behavior:'instant'});
}
async function turnQuestionPage(page){
  const lists={
    banks:[renderBanks,'.bank-table-scroll'],
    questions:[loadQuestions,'#question-results'],
    'uploaded-banks':[renderUploadedBanks,'.bank-grid'],
    assessments:[loadAssessments,'#assessment-list']
  };
  const [load,selector]=lists[state.view];
  const scope=viewScope(),before=state.page;
  state.page=page;
  const pending=load();
  const name=state.view==='uploaded-banks'?'banks':state.view;
  const request=state.viewRequests?.[name];
  const latest=()=>sameView(scope)&&state.viewRequests?.[name]===request;
  try{await pending;}
  catch(error){
    if(!latest())return;
    state.page=before;
    throw error;
  }
  if(!latest())return;
  const target=$(selector)||$('#workspace');
  target?.scrollIntoView?.({block:'start',behavior:'instant'});
}
async function navigate(view,params={},mode='push'){
  if(view==='practice-center')view=state.practiceTab||'assessments';
  params=questionNavigation(view,params,mode);
  if(view!=='chat'||state.view!=='chat')scrollWorkspace();
  stopStudyPolling();
  document.body?.classList.remove('menu-open');
  if($('#modal')?.open)$('#modal').close();
  if(view==='chat'){
    params=chatPage(params);
    if(state.course)return openChatDiscussion(params,mode);
  }
  if(state.view==='chat')saveChatDraft();
  const scope=beginView(view);
  const position=params.position;
  state.page=position?.page||1;
  if(position&&view==='banks'){
    state.myQuestionFilterCourse=state.course.id;
    state.myQuestionFilters=position.filters;
  }
  state.historyReturnCourse=null;
  if(view==='assessments'||view==='banks')state.practiceTab=view;
  savePageHistory(view,params,mode);
  shell();
  try{
    if(view==='growth')return await renderGrowth();
    if(!state.course)return renderNoCourse();
    if(view==='room')return renderRoomHome();
    $('#workspace').innerHTML='<div class="loading">正在整理记录…</div>';
    if(['materials','notebook','assessments'].includes(view))await renderStudyView(view);
    else if(view==='history')await renderHistory();
    else if(view==='banks')await renderBanks();
    else if(view==='uploaded-banks')await renderUploadedBanks();
    else if(view==='questions')await renderBank(params.id,position?.filters);
    else if(view==='practice')await renderPractice(params.id,params.bankId);
    else if(view==='assessment')await renderAssessment(params.id,params.index,params.questionId);
    if(position&&sameView(scope)&&state.page===position.page){
      const table=$('.bank-table-scroll');
      if(table)table.scrollLeft=position.left;
      scrollWorkspace(position.top);
    }
  }catch(error){if(sameView(scope))renderNavigationError(error);}
}
function historyPointCount(count,selected){
  return selected?`已选 ${selected} / ${count}`:`${count} 项`;
}
function historyPointChapters(points,selected=new Set(),opened=new Set(),showCounts=true){
  let html='';
  for(const [chapter,{sections,count}] of knowledgeChapters(points)){
    let controls='',selectedCount=0;
    for(const [section,items] of sections){
      const rows=items.map(p=>{
        const chosen=selected.has(String(p.id));
        if(chosen)selectedCount++;
        const number=p.catalog_number==null?'':String(p.catalog_number).padStart(3,'0')+' · ';
        return `<label class="history-point-option" data-point-name="${esc(p.name)}"><input type="checkbox" name="knowledge_point_ids" value="${p.id}"${chosen?' checked':''}><span>${number}${esc(p.name)}${showCounts?`（${p.history_count||0} 条）`:''}</span></label>`;
      }).join('');
      controls+=section?`<div role="group" aria-label="${esc(section)}"><p class="history-point-section">${esc(section)}</p>${rows}</div>`:rows;
    }
    html+=`<details data-chapter="${esc(chapter)}"${opened.has(chapter)?' open':''}><summary>${esc(chapter)}<small>${historyPointCount(count,selectedCount)}</small></summary>${controls}</details>`;
  }
  return html||'<span class="muted">本课程暂无知识点</span>';
}
function topicPicker(context,ids){
  const selected=new Set(ids);
  const chosen=state.points.filter(p=>selected.has(String(p.id)));
  const opened=new Set(chosen.map(p=>p.chapter||'未分章'));
  return `<fieldset class="topic-field"><legend>知识点</legend><details class="topic-picker">
    <summary class="quiz-select" aria-labelledby="${context}-topic-label ${context}-topic-value ${context}-topic-count">
      <span id="${context}-topic-label" class="topic-sr">知识点</span>
      <span class="topic-value" id="${context}-topic-value">${chosen.length?esc(chosen.map(p=>p.name).join('、')):'全部知识点'}</span>
      <small class="topic-count" id="${context}-topic-count" ${chosen.length?'':'hidden'}>已选 ${chosen.length}</small>${icon('chevron')}
    </summary>
    <div class="topic-menu">
      <label class="topic-search">${icon('search')}<input type="search" aria-label="搜索知识点" placeholder="搜索知识点或章节" autocomplete="off"></label>
      <div id="${context}-points" class="topic-options chapter-point-picker">${historyPointChapters(state.points,selected,opened,context==='history')}</div>
      <p class="topic-no-match" hidden>没有匹配的知识点</p>
      <div class="topic-footer"><button type="button" data-topic-action="clear" ${chosen.length?'':'disabled'}>清空选择</button>
      <button type="button" data-topic-action="done">完成</button></div>
    </div></details></fieldset>`;
}
function syncTopicSelection(picker){
  const checked=Array.from(picker.querySelectorAll('.topic-options input:checked'));
  picker.querySelector('.topic-value').textContent=checked.map(input=>input.closest('label').dataset.pointName).join('、')||'全部知识点';
  const count=picker.querySelector('.topic-count');
  count.hidden=!checked.length;
  count.textContent=`已选 ${checked.length}`;
  picker.querySelector('[data-topic-action="clear"]').disabled=!checked.length;
}
function searchTopicOptions(picker){
  const query=picker.querySelector('input[type=search]').value.trim().toLocaleLowerCase();
  let matches=0;
  for(const chapter of picker.querySelectorAll('details[data-chapter]')){
    let count=0;
    for(const row of chapter.querySelectorAll('.history-point-option')){
      const section=row.closest('[role=group]')?.getAttribute('aria-label')||'';
      row.hidden=!!query&&![chapter.dataset.chapter,section,row.textContent].some(text=>text.toLocaleLowerCase().includes(query));
      if(!row.hidden)count++;
    }
    for(const group of chapter.querySelectorAll('[role=group]'))group.hidden=!group.querySelector('label:not([hidden])');
    if(query){
      if(!chapter.hasAttribute('data-before-search'))chapter.dataset.beforeSearch=String(chapter.open);
      chapter.open=count>0;
    }else if(chapter.hasAttribute('data-before-search')){
      chapter.open=chapter.dataset.beforeSearch==='true';
      delete chapter.dataset.beforeSearch;
    }
    chapter.hidden=!!query&&!count;
    matches+=count;
  }
  picker.querySelector('.topic-no-match').hidden=!query||matches>0;
}
function closeTopicPicker(picker){
  picker.open=false;
  picker.querySelector('summary').focus();
}
document.addEventListener('click',e=>{
  const action=e.target.closest('[data-topic-action]')?.dataset.topicAction;
  if(!action)return;
  const picker=e.target.closest('.topic-picker');
  if(action==='done')closeTopicPicker(picker);
  if(action==='clear'){
    for(const input of picker.querySelectorAll('input:checked'))input.checked=false;
    for(const chapter of picker.querySelectorAll('[data-chapter]')){
      chapter.querySelector('summary small').textContent=historyPointCount(chapter.querySelectorAll('input').length,0);
    }
    syncTopicSelection(picker);
    picker.querySelector('input[type=search]').focus();
  }
});
for(const eventName of ['pointerdown','focusin']){
  document.addEventListener(eventName,e=>{
    const picker=document.querySelector('.topic-picker[open]');
    if(picker&&!picker.contains(e.target))picker.open=false;
  });
}
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'&&e.key!=='Enter')return;
  const picker=e.target.closest?.('.topic-picker[open]');
  if(!picker)return;
  if(e.key==='Escape'){e.preventDefault();closeTopicPicker(picker);}
  else if(e.target.type==='search')e.preventDefault();
});
function historySearchKey(){return `${state.user?.id}:${state.course?.id}`;}
function historyFilters(params=new URLSearchParams()){
  const start=(params.get('start_time')||'').slice(0,16);
  const end=(params.get('end_time')||'').slice(0,16);
  const role=params.get('role');
  return `<section class="panel filter-panel"><form id="history-form">
    <div class="history-search-controls">
      <div class="history-keyword">
        <label for="history-keyword">关键词（问答正文）</label>
        <input id="history-keyword" name="keyword" type="search" maxlength="200" value="${esc(params.get('keyword'))}" placeholder="例如：索引 范围" aria-describedby="history-keyword-hint">
        <span id="history-keyword-hint" class="small muted">如需输入多个词，用空格分开。</span>
      </div>
      <label class="history-select">问答类型<select name="role"><option value="">全部问答</option><option value="user"${role==='user'?' selected':''}>仅提问</option><option value="assistant"${role==='assistant'?' selected':''}>仅回答</option></select></label>
    </div>
    <label>开始时间<input name="start" type="datetime-local" value="${esc(start)}"${start?' data-filled':''}></label>
    <label>结束时间<input name="end" type="datetime-local" value="${esc(end)}"${end?' data-filled':''}></label>
    ${topicPicker('history',params.getAll('knowledge_point_ids'))}
    <div class="row wrap"><button type="button" class="btn secondary" data-action="last-week">上周</button><button class="btn" type="submit">搜索问答 ↗</button><button type="button" class="btn quiet" data-action="clear-history">清空条件</button></div>
  </form></section>`;
}
function renderHistory(){
  const params=new URLSearchParams(state.historySearches.get(historySearchKey()));
  state.page=Number(params.get('page'))||1;
  $('#workspace').innerHTML=heading('02','学习记忆','')+historyFilters(params)+`
    <p id="history-summary" class="small muted filter-summary" hidden></p>
    <div class="results-head history-results-head">
      <span id="history-count" aria-live="polite"></span>
      <select id="history-sort" aria-label="按时间排序">
        <option value="recent">从近到远</option>
        <option value="oldest"${params.get('sort')==='oldest'?' selected':''}>从远到近</option>
      </select>
    </div>
    <div id="history-results"></div>`;
  return loadHistory({keepFilters:true});
}
function syncDateTimeField(input){
  input.toggleAttribute('data-filled',Boolean(input.value));
}
function filterParams(form){
  const params=new URLSearchParams();
  for(const [k,value] of new FormData(form)){
    const v=form.id==='history-form'&&k==='keyword'?value.trim():value;
    if(!v)continue;
    if(k==='start'||k==='end'){
      if(form.id==='quiz-form'&&k==='end'){
        // History assessments use an exclusive end. Advance to the next Beijing minute.
        const nextMinute=new Date(Date.parse(v+'Z')+60000).toISOString().slice(0,19);
        params.set('end_time',nextMinute+'+08:00');
        continue;
      }
      const seconds=form.id==='history-form'&&k==='end'?':59.999999':':00';
      params.set(k+'_time',v+seconds+'+08:00');
    }else params.append(form.id==='my-question-filter'&&k==='knowledge_point_ids'?'knowledge_point_id':k,v);
  }
  return params;
}
function lastWeekInputs(now=new Date()){
  // Use Beijing calendar dates regardless of the browser's system timezone.
  const monday=new Date(now.getTime()+8*3600000);
  monday.setUTCHours(0,0,0,0);
  monday.setUTCDate(monday.getUTCDate()-(monday.getUTCDay()+6)%7);
  return {start:new Date(monday.getTime()-7*86400000).toISOString().slice(0,16),
          end:new Date(monday.getTime()-60000).toISOString().slice(0,16)};
}
function historyItem(message){
  const isAnswer=message.role==='assistant';
  const full=`<div class="message-content ${isAnswer?'markdown':''}">${isAnswer?markdown(message.content)+diagramHTML(message):esc(message.content)}</div>`;
  let body=full;
  if(Array.isArray(message.search_excerpt)&&message.search_excerpt.length){
    const excerpt=message.search_excerpt.map(part=>part.match===true?`<mark>${esc(part.text)}</mark>`:esc(part.text)).join('');
    body=`<p class="history-excerpt">${excerpt}</p><details class="history-full"><summary>展开全文</summary>${full}</details>`;
  }
  return `<article class="panel history-item">
    <div class="row"><span class="pill">${isAnswer?'助手回答':'我的提问'}</span><span class="muted">${fmt(message.created_at)}</span>
      <div class="spacer"></div><button class="btn quiet" data-action="open-conversation" data-id="${message.conversation_id}" data-message-id="${message.id}">定位原消息 ↗</button>
    </div>
    ${body}
    <div class="message-footer">${tags(message.knowledge_points)}<button class="tag-edit" data-action="edit-tags" data-id="${message.id}">编辑知识点</button></div>
  </article>`;
}
async function loadHistory({keepFilters=false,sort}={}){
  const request=viewRequest('history-search');
  const key=historySearchKey(),saved=new URLSearchParams(state.historySearches.get(key));
  const params=keepFilters?saved:filterParams($('#history-form'));
  params.set('sort',(sort??saved.get('sort'))==='oldest'?'oldest':'recent');
  params.set('page',state.page);
  state.historySearches.set(key,params.toString());
  const results=$('#history-results');
  if(!results.innerHTML)results.innerHTML='<p class="loading" role="status">正在搜索问答…</p>';
  let r,points;
  try{
    [r,points]=await Promise.all([api('/history?'+params),api('/knowledge-points')]);
  }catch(error){
    if(currentRequest(request)){
      $('#history-summary').hidden=true;
      $('#history-count').textContent='';
      results.innerHTML=`<div class="panel empty"><strong>暂时无法加载搜索结果</strong><p role="alert">${esc(error.message)}</p><div class="row wrap"><button class="btn secondary" data-action="retry-history">重试搜索</button><button class="btn quiet" data-action="clear-history">清空所有条件</button></div></div>`;
    }
    return;
  }
  if(!currentRequest(request))return;
  if(JSON.stringify(state.points)!==JSON.stringify(points)){
    const picker=$('#history-points'),scroll=picker.scrollTop;
    const selected=new Set(Array.from(picker.querySelectorAll('input:checked'),o=>o.value));
    const opened=new Set(Array.from(picker.querySelectorAll('details')).filter(d=>d.dataset.beforeSearch==='true'||(d.dataset.beforeSearch===undefined&&d.open)).map(d=>d.dataset.chapter));
    picker.innerHTML=historyPointChapters(points,selected,opened);
    const control=picker.closest('.topic-picker');
    searchTopicOptions(control);
    syncTopicSelection(control);
    picker.scrollTop=scroll;
  }
  state.points=points;
  const f=r.filters,ids=f.knowledge_point_ids||[],names=points.filter(p=>ids.includes(p.id)).map(p=>p.name);
  const localMinute=value=>new Date(value).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
  const range=(f.start_time||f.end_time)?`${f.start_time?localMinute(f.start_time):'不限开始'} 至 ${f.end_time?localMinute(f.end_time):'不限结束'}`:'全部时间';
  let reason='';
  if(ids.length&&!points.some(p=>ids.includes(p.id)&&p.history_count>0)){
    reason='所选知识点暂无问答。';
  }else if(f.keyword){
    reason='试试更短的关键词，或减少筛选条件。';
  }else if(ids.length||f.start_time||f.end_time||f.role){
    reason='试试减少筛选条件。';
  }
  const roleLabel=f.role==='user'?' · 仅提问':f.role==='assistant'?' · 仅回答':'';
  const suggestion=r.suggested_keyword?`<button class="btn secondary" data-action="history-suggestion" data-word="${esc(r.suggested_keyword)}">试搜「${esc(r.suggested_keyword)}」</button>`:'';
  const items=r.items.length?r.items.map(historyItem).join(''):`<div class="panel empty"><strong>未找到记录</strong>${reason?`<p>${esc(reason)}</p>`:''}<div class="row wrap">${suggestion}<button class="btn quiet" data-action="clear-history">清空所有条件</button></div></div>`;
  const summary=$('#history-summary');
  summary.hidden=!(f.start_time||f.end_time||f.keyword||names.length||f.role);
  summary.textContent=`${range} · ${f.keyword?'正文关键词：'+f.keyword:'不限关键词'} · ${names.length?'任一知识点：'+names.join('、'):'不限知识点'}${roleLabel}`;
  $('#history-count').innerHTML=`检索结果 <strong>${r.total}</strong>`;
  results.innerHTML=items+pagination(r.total,state.page,r.page_size||20);
}
function isSqlCourse(){
  return /数据库|\bsql\b|database/i.test(state.course?.name||'');
}
const sqlKeywords=new Set(('select distinct from where join left right inner outer full cross natural on using as and or not exists in is null true false '+
  'group by having order asc desc nulls first last limit offset fetch next rows only union all intersect except with recursive case when then else end '+
  'over partition range unbounded preceding following current row between like ilike escape any some insert into values update set delete returning '+
  'create alter drop truncate table view index unique primary foreign key references constraint check default cascade add column if '+
  'begin commit rollback transaction grant revoke to explain analyze window filter').split(' '));
const sqlTypes=new Set('int integer smallint bigint serial bigserial decimal numeric real float double precision money char character varchar varying text boolean bool date time timestamp interval json jsonb uuid bytea'.split(' '));
const sqlFunctions=new Set(('count avg sum min max round abs floor ceil coalesce nullif cast extract lower upper length substring trim concat replace '+
  'now date_trunc row_number rank dense_rank lag lead first_value last_value string_agg array_agg greatest least').split(' '));
const sqlTokens=/--[^\r\n]*|\/\*[\s\S]*?(?:\*\/|$)|'(?:''|[^'])*(?:'|$)|"(?:""|[^"])*(?:"|$)|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|[\p{L}_][\p{L}\p{M}\p{N}_$]*/gu;
function sqlHighlight(source){
  let markup='',start=0;
  for(const match of source.matchAll(sqlTokens)){
    const value=match[0],word=value.toLowerCase();
    let kind;
    if(value.startsWith('--')||value.startsWith('/*'))kind='comment';
    else if(value.startsWith("'"))kind='string';
    else if(/^[.\d]/.test(value))kind='number';
    else if(sqlTypes.has(word))kind='type';
    else if(sqlKeywords.has(word))kind='keyword';
    else if(sqlFunctions.has(word)&&/^\s*\(/.test(source.slice(match.index+value.length)))kind='function';
    if(!kind)continue;
    markup+=esc(source.slice(start,match.index))+'<span class="sql-'+kind+'">'+esc(value)+'</span>';
    start=match.index+value.length;
  }
  return markup+esc(source.slice(start))+'\n';
}
function codeEditor(formId,question,initial=''){
  const sql=isSqlCourse(),lang=sql?'SQL':'代码';
  return `<form id="${formId}" data-id="${question.id}" class="code-console" ${draftAttributes(question)}>
    <div class="code-tab"><span aria-hidden="true">〈/〉</span><strong>${sql?'answer.sql':'我的代码'}</strong><small>${sql?'SQL':'CODE'}</small></div>
    <div class="code-buffer${sql?' is-sql':''}"><div class="code-gutter" aria-hidden="true">${lineNumbers(initial)}</div>
      ${sql?'<pre class="sql-ink" aria-hidden="true">'+sqlHighlight(initial)+'</pre>':''}
      <textarea name="answer" aria-label="${lang} 代码编辑器" aria-describedby="code-review-note" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" wrap="off" maxlength="12000" required placeholder="${sql?'-- 在这里编写 SQL 查询':'在这里编写你的代码'}">${esc(initial)}</textarea></div>
    <div class="code-submit"><small id="code-review-note">AI 静态审阅 · 不运行代码</small>${saveDraftButton}<button class="btn" type="submit">提交 AI 批改 ↗</button></div>
  </form>`;
}
function lineNumbers(code){
  return Array.from({length:code.split('\n').length},(_,index)=>index+1).join('\n');
}
function syncCodeGutter(input){
  const gutter=input.parentElement.querySelector('.code-gutter');
  const ink=input.parentElement.querySelector('.sql-ink');
  if(ink){ink.innerHTML=sqlHighlight(input.value);ink.scrollTop=input.scrollTop;ink.scrollLeft=input.scrollLeft;}
  gutter.textContent=lineNumbers(input.value);
  gutter.scrollTop=input.scrollTop;
}
document.addEventListener('input',event=>{
  if(event.target.matches?.('.code-buffer textarea'))syncCodeGutter(event.target);
});
document.addEventListener('scroll',event=>{
  const input=event.target;
  if(!input.matches?.('.code-buffer textarea'))return;
  input.parentElement.querySelector('.code-gutter').scrollTop=input.scrollTop;
  const ink=input.parentElement.querySelector('.sql-ink');
  if(ink){ink.scrollTop=input.scrollTop;ink.scrollLeft=input.scrollLeft;}
},true);
document.addEventListener('keydown',event=>{
  const input=event.target;
  if(!input.matches?.('.code-buffer textarea')||event.isComposing)return;
  if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)){
    event.preventDefault();
    if(!input.form.querySelector('[type=submit]').disabled)input.form.requestSubmit();
  }else if(event.key==='Enter'&&!event.shiftKey&&!event.altKey){
    const indent=(input.value.slice(0,input.selectionStart).split('\n').pop().match(/^[ \t]+/)||[])[0];
    if(indent&&input.value.length-input.selectionEnd+input.selectionStart+indent.length+1<=input.maxLength){
      event.preventDefault();input.setRangeText('\n'+indent,input.selectionStart,input.selectionEnd,'end');syncCodeGutter(input);
    }
  }
});
function codeWorkspace(question,formId,initial=''){
  const points=(question.knowledge_points||[]).map(point=>typeof point==='string'?{name:point}:point);
  return `<div class="code-workspace"><section class="panel code-brief">
    <span class="pill">代码题</span><h2>题目要求</h2><p>${esc(question.stem)}</p><div>${tags(points)}</div>
    ${formId==='attempt-form'?'<button class="btn quiet" type="button" data-action="show-reference">展开参考答案</button><div id="reference-answer"></div>':''}
    </section>${codeEditor(formId,question,question.draft?.answer??initial)}</div>`;
}
function codeAttempt(attempt){
  return `<article class="attempt-item code-feedback"><div class="row between"><strong>${Number.isInteger(attempt.grading?.score)?'AI 批改反馈':'未评分'}</strong><time>${fmt(attempt.answered_at)}</time></div>
    ${gradingDetails(attempt)}<details><summary>查看提交的代码</summary><pre><code>${esc(attempt.submitted_answer)}</code></pre></details></article>`;
}
const answerAttachment = '<label>作答附件（可选，最多 5 MB）<input type="file" name="attachment" accept=".png,.jpg,.jpeg,.txt,.md,.pdf,.docx,.pptx"></label>';
const saveDraftButton='<button type="button" class="btn secondary save-answer-draft" data-action="save-answer-draft">暂存作答</button>';
const questionActions={unanswered:'开始作答',draft:'继续作答',answered:'再次作答'};
function draftAttributes(q){
  return `data-draft-revision="${esc(q.draft?.revision)}" data-draft-filename="${esc(q.draft?.filename)}"`;
}
function practiceInputs(q,name){
  const answer=q.draft?.answer||'';
  const multiple=q.question_type==='multiple_choice';
  const options=q.options||(q.question_type==='true_false'?{'正确':'正确','错误':'错误'}:null);
  if(options){
    const checked=new Set(multiple?answer.split(','):[answer]);
    return Object.entries(options).map(([key,label])=>`<label class="option">
      <input type="${multiple?'checkbox':'radio'}" name="${name}" value="${esc(key)}"${checked.has(key)?' checked':''}>
      <span>${q.options?esc(key)+'. ':''}${esc(label)}</span></label>`).join('');
  }
  return `<label>你的作答<textarea name="answer" maxlength="12000" placeholder="输入答案">${esc(answer)}</textarea></label>`+
    answerAttachment+`<div class="draft-attachment" ${q.draft?.filename?'':'hidden'}><span>暂存附件：<strong>${esc(q.draft?.filename)}</strong></span>
    <button type="button" class="btn quiet" data-action="remove-draft-file">移除附件</button></div>`;
}
function draftPath(form){
  return `/my-questions/${form.id==='attempt-form'?'upload':'system'}/${form.dataset.id}/draft`;
}
function syncDraftInfo(form,draft){
  form.dataset.draftRevision=draft?.revision||'';
  form.dataset.draftFilename=draft?.filename||'';
  const row=form.querySelector('.draft-attachment');
  if(row){row.hidden=!draft?.filename;row.querySelector('strong').textContent=draft?.filename||'';}
}
async function savePracticeDraft(form,button){
  const submit=form.querySelector('[type=submit]');
  if(submit.disabled||form.dataset.savingDraft)return;
  const scope=viewScope(),fields=new FormData(form);
  const answer=fields.has('choice')?fields.getAll('choice').join(','):fields.getAll('answer').join(',');
  const file=form.elements.attachment?.files[0];
  if(!answer.trim()&&!file&&!form.dataset.draftFilename)throw new Error('请先填写作答或添加附件');
  if(file?.size>5*1024*1024)throw new Error('附件不能超过 5 MB');
  const data=new FormData();
  data.set('answer',answer);
  if(form.dataset.draftRevision)data.set('revision',form.dataset.draftRevision);
  if(file)data.set('attachment',file);
  else if(form.dataset.draftFilename)data.set('keep_attachment','true');
  button.disabled=submit.disabled=true;form.dataset.savingDraft='true';
  try{
    const draft=await api(draftPath(form),{method:'PUT',body:data});
    if(!sameView(scope)||!form.isConnected)return;
    if(file&&form.elements.attachment.files[0]===file)form.elements.attachment.value='';
    if(file)form.savedFile=file;
    syncDraftInfo(form,draft);
    toast('作答已暂存');
  }finally{button.disabled=submit.disabled=false;delete form.dataset.savingDraft;}
}
async function restoreDraftFile(form){
  if(form.savedFile)return form.savedFile;
  const url='/api/v1'+draftPath(form)+'/file?revision='+encodeURIComponent(form.dataset.draftRevision);
  const response=await fetch(url,{credentials:'same-origin'});
  if(!response.ok)throw new Error('暂存附件读取失败，请重新打开题目');
  form.savedFile=new File([await response.blob()],form.dataset.draftFilename);
  return form.savedFile;
}
function practiceStatusLabel(attempt,questionType){
  if(['short_answer','extended_answer','code'].includes(questionType)&&Number.isInteger(attempt.grading?.score))return '已评分';
  return attempt.is_correct==null?'未评分':attempt.is_correct?'正确':'错误';
}
function gradingDetails(attempt){
  const result=attempt.grading;
  if(!result)return '';
  return `<p>${Number.isInteger(result.score)?`得分 ${result.score}/100 · `:''}${esc(result.feedback||'')}</p>${result.attachment?`<p class="small muted">附件 ${esc(result.attachment.filename)}</p>`:''}`;
}
async function submitPracticeAnswer(form,path,answer){
  if(form.dataset.savingDraft)throw new Error('请等待暂存完成');
  const file=form.elements?.attachment?.files[0]||(form.dataset.draftFilename?await restoreDraftFile(form):undefined);
  if(!answer.trim()&&form.classList?.contains('code-console'))throw new Error('请先输入代码');
  if(!answer&&!file)throw new Error('请填写答案或添加附件');
  if(file?.size>5*1024*1024)throw new Error('附件不能超过 5 MB');
  if(!form.dataset.requestId||form.dataset.answer!==answer||form.answerAttachment!==file){
    form.dataset.requestId=crypto.randomUUID();
    form.dataset.answer=answer;
    form.answerAttachment=file;
  }
  if(form.classList?.contains('code-console'))form.querySelector('[type=submit]').textContent='正在批改…';
  const request_id=form.dataset.requestId;
  const draft_revision=form.dataset.draftRevision||'no-draft';
  if(!file)return post(path+'/attempts',{submitted_answer:answer,request_id,draft_revision});
  const data=new FormData();
  data.set('request_id',request_id);
  data.set('draft_revision',draft_revision);
  data.set('submitted_answer',answer);
  data.set('attachment',file);
  return api(path+'/attachment-attempts',{method:'POST',body:data});
}
const questionTopicRequests = new Map();
const questionStatuses={answered:'已完成',draft:'已作答未提交',unanswered:'未完成'};
async function fillQuestionTopics(items, scope){
  if(!['openai','deepseek'].includes(state.health?.ai_mode)||!state.points?.length)return;
  for(const question of items){
    if(!currentRequest(scope))return;
    if(question.knowledge_points?.length)continue;
    const key=`${scope.user}/${scope.course}/${question.source}/${question.id}`;
    let request=questionTopicRequests.get(key);
    if(!request){
      request=post(`/my-questions/${question.source}/${question.id}/knowledge-points`)
        .then(result=>result.knowledge_points||[])
        .catch(()=>{questionTopicRequests.delete(key);return [];});
      questionTopicRequests.set(key,request);
    }
    const names=await request;
    if(!currentRequest(scope))return;
    const cell=$(`[data-bank-topics="${question.source}-${question.id}"]`);
    if(cell&&names.length)cell.textContent=names.join('、');
  }
}
async function renderBanks(){
  const scope=viewRequest('banks');
  const params=new URLSearchParams(state.myQuestionFilterCourse===state.course.id?state.myQuestionFilters:undefined);
  const hasFilters=params.size>0;
  params.set('page',state.page);
  const filters=Object.fromEntries(params);
  const r=await api('/my-questions?'+params);
  if(!currentRequest(scope))return;
  if(!r.items.length&&state.page>1){
    state.page=Math.max(1,Math.ceil(r.total/r.page_size));
    return renderBanks();
  }
  const choices=(name,options)=>Object.entries(options).map(([value,label])=>`<option value="${value}" ${filters[name]===value?'selected':''}>${label}</option>`).join('');
  const scoreDisabled=filters.status==='answered'?'':'disabled';
  const rows=r.items.map(q=>{
    const points=(q.knowledge_points||[]).map(name=>esc(name)).join('、');
    return `<tr><td class="bank-table-stem"><div class="bank-stem-preview" id="bank-stem-${q.source}-${q.id}">${esc(q.stem)}</div><button type="button" class="bank-stem-toggle" data-action="toggle-bank-stem" aria-controls="bank-stem-${q.source}-${q.id}" aria-expanded="false" hidden>展开全文</button></td>
      <td class="bank-table-points" data-bank-topics="${q.source}-${q.id}">${points||'<span class="muted">—</span>'}</td>
      <td>${types[q.question_type]||esc(q.question_type)}</td>
      <td>${q.source==='system'?'系统出题':'用户上传'}</td>
      <td class="bank-table-status">${questionStatuses[q.status]||'—'}</td>
      <td class="bank-table-score">${Number.isInteger(q.score)?q.score+' 分':'<span class="muted">暂无得分</span>'}</td>
      <td><div class="bank-question-actions"><button class="btn secondary" data-action="bank-question" data-source="${q.source}" data-id="${q.id}" data-task="${q.task_id||''}">${questionActions[q.status]||'开始作答'}</button>
        <button class="btn quiet danger-text" data-action="delete-question" data-source="${q.source}" data-id="${q.id}">删除</button></div></td></tr>`;
  }).join('');
  const table=rows?`<div class="panel bank-table-scroll" role="region" aria-label="我的题库" tabindex="0"><table class="bank-table">
    <thead><tr><th scope="col">题目</th><th scope="col">知识点</th><th scope="col">题型</th><th scope="col">来源</th><th scope="col">作答状态</th><th scope="col">得分</th><th scope="col">操作</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`:'<div class="empty">没有符合条件的题目。</div>';
    $('#workspace').innerHTML=heading('03','题库练习','','<button class="btn secondary" data-export-context="library-all">导出题库</button><button class="btn" data-action="upload">＋ 导入题库</button><button class="btn secondary" data-action="uploaded-banks">管理上传题库</button>')+practiceTabs('banks')+
    `<section class="panel filter-panel"><form id="my-question-filter"><div class="filter-grid">
      <label>题型<span class="quiz-select"><select name="question_type"><option value="">全部</option>${choices('question_type',types)}</select>${icon('chevron')}</span></label>
      <label>来源<span class="quiz-select"><select name="source"><option value="">全部</option>${choices('source',{upload:'用户上传',system:'系统出题'})}</select>${icon('chevron')}</span></label>
      <label>作答状态<span class="quiz-select"><select name="status"><option value="">全部</option>${choices('status',questionStatuses)}</select>${icon('chevron')}</span></label>
      ${topicPicker('bank',params.getAll('knowledge_point_id'))}
      <fieldset class="bank-score-range"><legend>得分区间</legend><div>
        <input aria-label="得分下界" name="min_score" type="number" min="0" max="100" step="1" placeholder="最低分" value="${esc(filters.min_score)}" ${scoreDisabled}>
        <span aria-hidden="true">—</span>
        <input aria-label="得分上界" name="max_score" type="number" min="0" max="100" step="1" placeholder="最高分" value="${esc(filters.max_score)}" ${scoreDisabled}>
      </div></fieldset>
      </div><button class="btn" type="submit">筛选</button></form></section>`+
      `<div class="question-export-results"><p class="small muted">共 ${r.total} 道题</p>${hasFilters?'<button class="btn secondary" data-export-context="library-filtered">导出筛选结果</button>':''}</div>`+
      table+pagination(r.total,state.page,r.page_size);
  updateBankStemToggles();
  void fillQuestionTopics(r.items,scope);
}
function updateBankStemToggles(){
  document.querySelectorAll?.('.bank-table-stem').forEach(cell=>{
    const preview=cell.querySelector('.bank-stem-preview'),button=cell.querySelector('.bank-stem-toggle');
    if(!preview||!button)return;
    const mobile=globalThis.matchMedia('(max-width: 800px), (max-width: 1024px) and (hover: none) and (pointer: coarse)').matches;
    if(!mobile){button.hidden=true;return;}
    if(button.getAttribute('aria-expanded')==='true'){button.hidden=false;return;}
    button.hidden=preview.scrollHeight<=preview.clientHeight+1;
  });
}
globalThis.addEventListener?.('resize',updateBankStemToggles);
async function renderUploadedBanks(){const scope=viewRequest('banks');const r=await api(`/question-banks?page=${state.page}`);if(!currentRequest(scope))return;$('#workspace').innerHTML=heading('03','我的题库','','<button class="btn" data-action="upload">＋ 导入题库</button>')+`<div class="results-head"><span>个人题库 · ${r.total} 个</span></div><div class="bank-grid">${r.items.map(b=>`<button class="panel bank" data-action="open-bank" data-id="${b.id}"><div class="bank-icon">▤</div><h3>${esc(b.name)}</h3><p>来源 · ${esc(b.source_filename)}</p><div class="bank-bottom"><span>${b.question_count} 道题 · ${fmt(b.created_at)}</span><span>开始练习 ↗</span></div></button>`).join('')}</div>${!r.items.length?'<div class="empty">暂无题库</div>':''}${pagination(r.total,state.page,20)}<div class="upload-guide"><div><strong>题库模板</strong><p>支持 CSV / JSON · 最大 ${state.health.limits.upload_bytes/1024/1024} MB · 每次最多 ${state.health.limits.questions} 题</p></div><div class="row wrap"><a class="btn secondary" href="/samples/question_bank_template.csv" download>CSV 模板 ↓</a><a class="btn secondary" href="/samples/question_bank_sample.json" download>示例题库 ↓</a></div></div>`;}
function openBank(id){return navigate('questions',{id});}
async function renderBank(id,filters){
  const scope=viewRequest('bank'),bank=await api('/question-banks/'+id);
  if(!currentRequest(scope))return;
  state.bank=bank;$('#workspace').innerHTML=heading('03',esc(state.bank.name),'',`<button class="btn secondary" data-export-context="bank" data-export-id="${bank.id}">导出本题库</button><button class="btn secondary" data-action="navigate" data-view="banks">← 返回题库</button>`)+`<section class="panel filter-panel"><form id="question-filter"><div class="filter-grid"><label>题干关键词<input name="keyword" placeholder="找一道题…"></label><label>题型<select name="question_type"><option value="">全部题型</option>${Object.entries(types).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label><label>知识点（可多选）<select name="knowledge_point_ids" multiple>${pointOptions()}</select></label></div><div class="filter-footer"><button class="btn" type="submit">筛选题目 ↗</button><span class="hint">知识点匹配任一项</span><div class="spacer"></div><button type="button" class="btn quiet danger-text" data-action="delete-bank">删除题库</button></div></form></section><div id="question-results"></div>`;
  if(filters){
    const values=new URLSearchParams(filters),fields=$('#question-filter').elements;
    fields.keyword.value=values.get('keyword')||'';
    fields.question_type.value=values.get('question_type')||'';
    const selected=new Set(values.getAll('knowledge_point_ids'));
    for(const option of fields.knowledge_point_ids.options)option.selected=selected.has(option.value);
  }
  await loadQuestions();
}
async function loadQuestions(){const scope=viewRequest('questions');const p=filterParams($('#question-filter'));state.questionFilters=p.toString();p.set('bank_id',state.bank.id);p.set('page',state.page);const r=await api('/questions?'+p);if(!currentRequest(scope))return;$('#question-results').innerHTML=`<div class="results-head"><span>找到 ${r.total} 道题</span></div><div class="question-list">${r.items.map(q=>`<article class="panel question-card"><div class="row between"><span class="pill">${types[q.question_type]}</span><span class="small muted">#${q.id}</span></div><h3>${esc(q.stem)}</h3><div class="row wrap">${tags(q.knowledge_points)}<div class="spacer"></div><button class="btn secondary" data-action="practice" data-id="${q.id}">开始作答 ↗</button></div></article>`).join('')||'<div class="empty">未找到题目，请调整条件。</div>'}</div>${pagination(r.total,state.page,12)}`;}
function practice(id){
  return navigate('practice',{id,bankId:state.view==='questions'?state.bank?.id??null:null});
}
async function renderPractice(id,bankId){
  const scope=viewRequest('practice'),question=await api('/questions/'+id);
  if(!currentRequest(scope))return;
  state.question=question;state.practiceBankId=bankId;state.attemptKey=null;state.referenceOpen=false;
  const q=state.question;
  if(q.question_type==='code'){
    $('#workspace').innerHTML=heading('03','代码练习','','<button class="btn secondary" data-action="back-bank">← 返回题目</button>')+codeWorkspace(q,'attempt-form')+'<section class="panel code-history"><h3>作答记录</h3><div id="attempts-list"></div></section>';
    await loadAttempts();return;
  }
  $('#workspace').innerHTML=heading('03','题目练习','','<button class="btn secondary" data-action="back-bank">← 返回题目</button>')+`<div class="practice-grid"><section class="panel practice-panel"><div class="row between"><span class="pill">${types[q.question_type]}</span><span class="small muted">题目 #${q.id}</span></div><h2>${esc(q.stem)}</h2><div class="row wrap">${tags(q.knowledge_points)}</div><form id="attempt-form" data-id="${q.id}" ${draftAttributes(q)}><div class="options">${practiceInputs(q,'choice')}</div><div class="row wrap"><button class="btn" type="submit">提交批改 ↗</button>${saveDraftButton}<button class="btn secondary" type="button" data-action="show-reference">展开参考答案</button></div></form><div id="reference-answer"></div></section><section class="panel practice-panel"><h3>作答记录</h3><div id="attempts-list"></div></section></div>`;await loadAttempts();}
async function loadAttempts(){const scope=viewRequest('attempts');const r=await api(`/questions/${state.question.id}/attempts?page=${state.page}`);if(!currentRequest(scope))return;$('#attempts-list').innerHTML=r.items.map(a=>state.question.question_type==='code'?codeAttempt(a):`<article class="attempt-item"><div class="row between"><time>${fmt(a.answered_at)}</time><span class="status-neutral">${practiceStatusLabel(a,state.question.question_type)}</span></div><p>${esc(a.submitted_answer)}</p>${gradingDetails(a)}</article>`).join('')||'<div class="empty">还没有作答记录。</div>';$('#attempts-list').innerHTML+=pagination(r.total,state.page,20);}
function uploadModal(){state.preview=null;modal('导入个人题库',`<form id="upload-form"><label>题库名称<input name="name" value="${esc(state.course.name)}题库" maxlength="160" required></label><label>选择 CSV / JSON 文件<input name="file" type="file" accept=".csv,.json" required></label><div class="row wrap"><a href="/samples/question_bank_template.csv" download>下载 CSV 模板 ↓</a><a href="/samples/question_bank_sample.json" download>下载 JSON 示例 ↓</a><a href="/samples/question_bank_invalid.json" download>错误示例 ↓</a><a href="/samples/sql_code_sample.json" download>SQL 代码题示例 ↓</a></div><div class="row wrap">${isSqlCourse()?'<button class="btn secondary" type="button" data-action="use-sql-sample">使用 SQL 示例题</button>':''}</div><p class="small muted">CSV 知识点用 | 分隔，JSON 使用数组。</p><button class="btn" type="submit">检查并预览 ↗</button></form><div id="upload-preview"></div>`);}
async function refreshConversations(){let p=1,all=[],r;do{r=await api(`/conversations?page=${p++}&page_size=100`);all.push(...r.items);}while(all.length<r.total);state.conversations=all;}
async function send(text){
  if(state.busy)return;
  if(state.preferencePending){toast('请等待设置保存完成');return;}
  const originalKey=chatDraftKey(),scope=viewScope();
  let accepted=false;
  state.busy=true;state.pendingMessage={id:'sending',role:'user',content:text,status:'sending',knowledge_points:[]};writeDraft(text);renderChat();
  $('#chat-messages').scrollTop=$('#chat-messages').scrollHeight;
  try{
    if(!state.cid){const c=await post('/conversations',{title:text.slice(0,50),course_id:state.course.id});state.cid=c.id;state.anchorId=null;updateChatHistory();writeDraft(text);writeDraft('',originalKey);await refreshConversations();}
    if(state.draftText!==text){state.draftText=text;state.draftKey=crypto.randomUUID();}
    const messageBody={content:text,request_id:state.draftKey};
    if(state.pendingAttachments.length)messageBody.attachment_ids=state.pendingAttachments.map(a=>a.id);
    const result=await postChat(`/conversations/${state.cid}/messages`,messageBody);
    accepted=true;
    state.draftKey=null;state.draftText=null;state.pendingAttachments=[];writeDraft('');state.anchorId=null;state.messagePage=1;updateChatHistory();
    await loadMessages();state.busy=false;state.pendingMessage=null;if(!sameView(scope))return;renderChat();
    if(!globalThis.mobileStudy?.enabled())$('#chat-messages').scrollTop=$('#chat-messages').scrollHeight;
    if(result.question.status==='failed')toast('问题已保存。回答未完成，可在消息下方重试。');
    else if(!globalThis.mobileStudy?.enabled())$('#chat-input').focus();
  }catch(e){state.busy=false;state.pendingMessage=null;if(!accepted)writeDraft(text);if(sameView(scope)){renderChat();toast(e.message);}}
  finally{await resumePageNavigation();}
}

document.addEventListener('submit',async e=>{
  const form=e.target;e.preventDefault();if(form.id==='login-form'||form.id==='register-form'){await submitAuth(form);return;}const button=form.querySelector('button[type=submit]'),scope=viewScope();
  try{
    if(form.id==='chat-form'){const text=$('#chat-input').value.trim();if(text)await send(text);}
    if(form.id==='history-form'){state.page=1;await loadHistory();}
    if(form.id==='question-filter'){state.page=1;await loadQuestions();}
    if(form.id==='upload-form'){
      button.disabled=true;const file=form.elements.file.files[0];if(!file)return;if(file.size>state.health.limits.upload_bytes)throw new Error('文件超过当前上传大小限制');const data=new FormData();data.set('file',file);const r=await api('/question-banks/preview',{method:'POST',body:data});if(!sameView(scope)||form.elements.file.files[0]!==file)return;state.preview=r.preview_id;state.importName=form.elements.name.value.trim();$('#upload-preview').innerHTML=`<div class="results-head"><strong>${r.valid_count} 道题校验通过</strong><span>${r.errors.length} 行错误</span></div>${r.errors.map(x=>`<div class="error">第 ${x.row} 题：${esc(x.error)}</div>`).join('')}<div class="preview-list">${r.items.map((q,i)=>`<div class="preview-row">${i+1}. [${types[q.question_type]}] ${esc(q.stem)}</div>`).join('')}</div>${r.preview_id?'<p class="small muted">预览有效期 15 分钟。仅展示前 20 道题。</p><button class="btn" data-action="confirm-import">确认导入 ↗</button>':'<p class="small muted">修正后重新上传。</p>'}`;
    }
    if(form.id==='tags-form'){button.disabled=true;const ids=new FormData(form).getAll('point').map(Number);await api(`/messages/${form.dataset.id}/knowledge-points`,{method:'PUT',body:JSON.stringify({knowledge_point_ids:ids})});if(!sameView(scope))return;$('#modal').close();toast('知识点已更新');if(state.view==='chat'){if(await loadMessages(false)!==false&&state.view==='chat')renderChat();}else if(state.view==='history')await loadHistory({keepFilters:true});}
    if(form.id==='my-question-filter'){
      const params=filterParams(form),filters=Object.fromEntries(params);
      if(filters.min_score&&filters.max_score&&Number(filters.min_score)>Number(filters.max_score)){
        form.elements.min_score.focus();
        throw new Error('得分下界不能高于上界');
      }
      state.myQuestionFilterCourse=state.course.id;state.myQuestionFilters=params.toString();
      state.page=1;await renderBanks();
    }
    if(form.id==='attempt-form'){
      button.disabled=true;
      const fd=new FormData(form);
      const answer=state.question.question_type==='code'?String(fd.get('answer')||''):['short_answer','extended_answer'].includes(state.question.question_type)?String(fd.get('answer')||'').trim():fd.getAll('choice').join(',');
      const result=await submitPracticeAnswer(form,`/questions/${state.question.id}`,answer);
      if(!sameView(scope))return;
      syncDraftInfo(form,null);form.savedFile=null;
      delete form.dataset.requestId;
      delete form.dataset.answer;
      state.page=1;
      await loadAttempts();
      toast(practiceStatusLabel(result,state.question.question_type)==='未评分'?'作答已保存，查看批改状态':'批改完成');

    }
  }catch(err){if(form.id==='login-form')$('#login-error').innerHTML=`<div class="error">${esc(err.message)}</div>`;else toast(err.message);}
  finally{if(button){button.disabled=false;if(form.classList?.contains('code-console'))button.textContent='提交 AI 批改 ↗';}}
});
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-action]');if(!b||b.disabled)return;const a=b.dataset.action,scope=viewScope();
  if(state.busy && !['close-modal','copy-message','copy-code','ai-info','ai-check','view-diagram','download-diagram-png','retry-diagram','toggle-chat-history','toggle-chat-directory','mobile-settings'].includes(a)){toast('请等待当前回答完成');return;}
  try{
    if(a==='auth-mode')switchAuthMode(b.dataset.mode);
    if(a==='toggle-auth-password')toggleAuthPassword(b);
    if(a==='copy-message'){const m=state.messages.find(m=>String(m.id)===b.dataset.id);if(m){await copyText(m.content);toast('回答已复制');}}
    if(a==='copy-code'){await copyText(decodeURIComponent(b.dataset.copy));toast('代码已复制');}
    if(a==='view-diagram')await openMessageDiagram(b.dataset.id);
    if(a==='download-diagram-png')await downloadDiagramPNG(b.dataset.id,b.dataset.url,b);
    if(a==='retry-diagram'){
      const url=diagramUrl(b.dataset.url,b.dataset.id),figure=b.closest('.chen-diagram');
      if(!url||!figure)throw new Error('图示地址不正确，请刷新后重试');
      const image=figure.querySelector('.chen-diagram-image');
      figure.querySelector('.chen-diagram-error').hidden=true;image.hidden=false;image.src=url+'?reload='+Date.now();
    }
    if(a==='ai-info')await openAiInfo();
    if(a==='mobile-settings')globalThis.mobileStudy?.settings();
    if(a==='ai-check')await checkAiConnection();
    if(a==='ai-models')await loadAiModels();
    if(a==='navigate'){if(state.busy){toast('请等待当前回答完成');return;}if(b.classList?.contains('room-hotspot')){await enterRoomObject(b);return;}await navigate(b.dataset.view);}
    if(a==='close-modal'){viewRequest('source-modal');viewRequest('ai-modal');$('#modal').close();}
    if(a==='logout'){stopStudyPolling();await globalThis.growthPresence?.stop();await post('/auth/logout');clearUserDrafts();state.historySearches.clear();state.historyReturnCourse=null;state.user=null;state.aiStatus=null;state.aiInfo=null;state.preferencePending=null;state.cid=null;state.anchorId=null;state.messages=[];state.course=null;state.courses=[];state.courseEpoch=(state.courseEpoch||0)+1;if($('#modal')?.open)$('#modal').close();renderLogin();}
    if(a==='toggle-chat-history')setChatHistoryOpen(!$('#chat-history').hasAttribute('data-open'));
    if(a==='toggle-chat-directory')setChatDirectoryOpen(!$('#chat-directory-panel').hasAttribute('data-open'));
    if(a==='new-chat')await navigate('chat',{
      cid:null,anchorId:null,fromHistory:state.historyReturnCourse===state.course?.id
    },'replace');
    if(a==='practice-tab'&&state.practiceTab!==b.dataset.tab)await navigate(b.dataset.tab);
    if(a==='remove-attachment'){b.disabled=true;await removeAttachment(b.dataset.id);if(state.view==='chat')renderChat();}
    if(a==='attach-file'){$('#chat-file-input').click();}
    if(a==='prompt'){$('#chat-input').value=b.dataset.text;saveChatDraft();$('#chat-input').focus();}
    if(a==='delete-chat')modal('删除这次讨论？','<p>将删除讨论和其中的消息。</p><br><button class="btn danger" data-action="confirm-delete-chat">确认删除</button>');
    if(a==='confirm-delete-chat'){await api('/conversations/'+state.cid,{method:'DELETE'});if(!sameView(scope))return;state.cid=null;state.anchorId=null;state.messages=[];state.messageTotal=0;updateChatHistory();await refreshConversations();if(sameView(scope)){$('#modal').close();renderChat();}}
    if(a==='retry'){
      state.busy=true;b.disabled=true;saveChatDraft();
      if(globalThis.mobileStudy?.enabled())renderChat();
      try{
        const m=await api('/messages/'+b.dataset.id);
        if(m.status==='pending'&&m.retry_after_seconds>0)toast('回答仍在生成。');
        else await postChat(`/messages/${b.dataset.id}/retry`);
        await loadMessages(false);
      }finally{
        state.busy=false;
        if(state.user&&state.view==='chat')renderChat();
        await resumePageNavigation();
      }
    }
    if(a==='reference'){const request=viewRequest('source-modal');const m=await api('/messages/'+b.dataset.id);if(!currentRequest(request))return;modal('历史消息 #'+m.id,`<p class="small muted">${fmt(m.created_at)} · ${m.role==='user'?'我的提问':'助手回答'}</p><div class="message-content ${m.role==='assistant'?'markdown':''}">${m.role==='assistant'?markdown(m.content)+diagramHTML(m):esc(m.content)}</div><div class="message-footer">${tags(m.knowledge_points)}</div><br><button class="btn" data-action="open-conversation" data-id="${m.conversation_id}" data-message-id="${m.id}">打开原讨论 ↗</button>`);}
    if(a==='open-conversation'){
      const anchorId=Number(b.dataset.messageId)||null;
      const mode=state.view==='chat'&&!anchorId?'replace':'push';
      const fromHistory=state.view==='history'||state.historyReturnCourse===state.course?.id;
      await navigate('chat',{cid:Number(b.dataset.id),anchorId,fromHistory},mode);
    }
    if(a==='return-history'&&state.historyReturnCourse===state.course?.id)await navigate('history');
    if(a==='edit-tags'){const request=viewRequest('source-modal');const m=await api('/messages/'+b.dataset.id);if(!currentRequest(request))return;modal('修正知识点',`<form id="tags-form" data-id="${m.id}"><p class="small muted">可多选或清空。</p><label>知识点<select name="point" multiple>${pointOptions(m.knowledge_points.map(x=>x.id))}</select></label><button class="btn" type="submit">保存修改</button></form>`);}
    if(a==='last-week'){
      const {start,end}=$('#history-form').elements;
      const week=lastWeekInputs();
      start.value=week.start;
      end.value=week.end;
      syncDateTimeField(start);
      syncDateTimeField(end);
      state.page=1;await loadHistory();
    }
    if(a==='history-suggestion'){
      $('#history-keyword').value=b.dataset.word;
      state.page=1;
      await loadHistory();
    }
    if(a==='retry-history')await loadHistory({keepFilters:true});
    if(a==='clear-history'){state.historySearches.delete(historySearchKey());await renderHistory();}
    if(a==='upload')uploadModal();
    if(a==='toggle-bank-stem'){
      const expanded=b.getAttribute('aria-expanded')==='true';
      b.setAttribute('aria-expanded',String(!expanded));
      b.previousElementSibling.classList.toggle('is-expanded',!expanded);
      b.textContent=expanded?'展开全文':'收起';
    }
    if(a==='confirm-import'){if(!state.preview)throw new Error('请重新检查文件');b.disabled=true;await post('/question-banks/confirm',{preview_id:state.preview,name:$('#upload-form').elements.name.value.trim()});if(!sameView(scope))return;await navigate('banks');toast('题库已完整导入');}
    if(a==='open-bank')await openBank(Number(b.dataset.id));
    if(a==='back-bank'){if(state.practiceBankId)await openBank(state.practiceBankId);else await navigate('banks');}
    if(a==='back-question-library')await navigate('banks');
    if(a==='uploaded-banks')await navigate('uploaded-banks');
    if(a==='save-answer-draft')await savePracticeDraft(b.form,b);
    if(a==='remove-draft-file'){
      const form=b.form;
      form.dataset.draftFilename='';form.savedFile=null;
      b.closest('.draft-attachment').hidden=true;
    }
    if(a==='delete-question'){
      const stem=b.closest('tr').querySelector('.bank-stem-preview').textContent;
      modal('删除这道题？',`<p>${esc(stem)}</p><p>这道题及其作答记录将一并删除，无法恢复。</p>
        <div class="row"><button class="btn secondary" data-action="close-modal">取消</button>
        <button class="btn danger" data-action="confirm-delete-question" data-source="${b.dataset.source}" data-id="${b.dataset.id}">确认删除</button></div>`);
    }
    if(a==='confirm-delete-question'){
      b.disabled=true;
      try{
        await api(`/my-questions/${b.dataset.source}/${b.dataset.id}`,{method:'DELETE'});
        if(!sameView(scope))return;
        if(b.isConnected)$('#modal').close();
        await renderBanks();
        if(sameView(scope))toast('题目已删除');
      }finally{b.disabled=false;}
    }
    if(a==='bank-question'){
      state.bank=null;
      if(b.dataset.source==='system')await openAssessment(Number(b.dataset.task),0,Number(b.dataset.id));
      else await practice(Number(b.dataset.id));
    }
    if(a==='use-sql-sample'){
      const form=b.closest('form');b.disabled=true;
      try{
        const response=await fetch('/samples/sql_code_sample.json');
        if(!response.ok)throw new Error('SQL 示例读取失败');
        const sample=new File([await response.blob()],'sql_code_sample.json',{type:'application/json'});
        if(!sameView(scope)||!form.isConnected||!$('#modal').open)return;
        const selection=new DataTransfer();selection.items.add(sample);
        form.elements.file.files=selection.files;form.elements.name.value='SQL 查询练习';form.requestSubmit();
      }finally{b.disabled=false;}
    }
    if(a==='practice')await practice(Number(b.dataset.id));
    if(a==='delete-bank')modal('删除这个题库？','<p>删除后无法恢复。已有作答记录的题库不能删除。</p><br><button class="btn danger" data-action="confirm-delete-bank">确认删除</button>');
    if(a==='confirm-delete-bank'){await api('/question-banks/'+state.bank.id,{method:'DELETE'});if(sameView(scope))await navigate('banks');}
    if(a==='show-reference'){if(state.referenceOpen){$('#reference-answer').innerHTML='';state.referenceOpen=false;b.textContent='展开参考答案';}else{const r=await api(`/questions/${state.question.id}/reference`);if(!sameView(scope))return;$('#reference-answer').innerHTML=`<div class="answer-block"><strong>参考答案</strong>\n${esc(r.answer??'未提供')}\n\n<strong>解析</strong>\n${esc(r.explanation??'未提供')}\n\n<span class="small muted">来源：${esc(r.source)}</span></div>`;state.referenceOpen=true;b.textContent='收起参考答案';}}
    if(a==='page'){
      const page=Number(b.dataset.page);
      if(['banks','uploaded-banks','questions'].includes(state.view))await turnQuestionPage(page);
      else if(state.view==='history'){state.page=page;await loadHistory({keepFilters:true});}
      else if(state.view==='practice'){state.page=page;await loadAttempts();}
    }
    if(a==='message-page'){saveChatDraft();state.anchorId=null;state.messagePage=Number(b.dataset.page);updateChatHistory();if(await loadMessages(false)!==false&&state.view==='chat')renderChat();}
  }catch(err){toast(err.message);}finally{b.disabled=false;}
});
document.addEventListener('change',e=>{
  const control=e.target;
  if(control.form?.id==='my-question-filter'&&control.name==='status'){
    for(const field of [control.form.elements.min_score,control.form.elements.max_score]){
      field.disabled=control.value!=='answered';
      if(field.disabled)field.value='';
    }
  }
  if(control.id==='history-sort'){
    state.page=1;
    return loadHistory({keepFilters:true,sort:control.value});
  }
  if(control.type==='datetime-local')syncDateTimeField(control);
  if(control.form?.id==='my-question-filter'&&control.name==='status'){
    for(const field of [control.form.elements.min_score,control.form.elements.max_score]){
      field.disabled=control.value!=='answered';
      if(field.disabled)field.value='';
    }
  }
  if(control.type==='checkbox'&&control.name==='knowledge_point_ids'){
    const chapter=control.closest('.chapter-point-picker > details');
    if(!chapter)return;
    const total=chapter.querySelectorAll('input[name="knowledge_point_ids"]').length;
    const selected=chapter.querySelectorAll('input:checked').length;
    chapter.querySelector('summary small').textContent=historyPointCount(total,selected);
    const picker=chapter.closest('.topic-picker');
    if(picker)syncTopicSelection(picker);
  }
});
document.addEventListener('change',async e=>{try{if(e.target.id==='chat-file-input'){
  const scope=viewScope(),input=e.target,files=Array.from(input.files||[]);input.value='';if(!files.length)return;
  for(const file of files){await uploadAttachment(file);if(!sameView(scope))return;}
  if(state.view==='chat')renderChat();return;
}if(e.target.name==='file'&&e.target.closest('#upload-form')){state.preview=null;$('#upload-preview').innerHTML='';}if(['style-select','mobile-style-select'].includes(e.target.id))await savePreference('answer_style',e.target.value,e.target);if(e.target.id==='ai-model-select')await savePreference('ai_model',e.target.value,e.target);}catch(err){toast(err.message);}});
document.addEventListener('error',e=>{const image=e.target;if(!image.matches?.('.chen-diagram-image'))return;const error=image.closest('.chen-diagram')?.querySelector('.chen-diagram-error');if(error){image.hidden=true;error.hidden=false;}},true);
document.addEventListener('load',e=>{const image=e.target;if(!image.matches?.('.chen-diagram-image'))return;const error=image.closest('.chen-diagram')?.querySelector('.chen-diagram-error');if(error){image.hidden=false;error.hidden=true;}},true);
document.addEventListener('input',e=>{
  if(e.target.matches?.('.topic-search input'))searchTopicOptions(e.target.closest('.topic-picker'));
  if(e.target.id==='chat-input')saveChatDraft();
  if(e.target.type==='datetime-local')syncDateTimeField(e.target);
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!$('#modal')?.open&&$('#chat-history')?.hasAttribute?.('data-open')){
    e.preventDefault();setChatHistoryOpen(false);
  }
  if(e.key==='Escape'&&!$('#modal')?.open&&$('#chat-directory-panel')?.hasAttribute?.('data-open')){
    e.preventDefault();setChatDirectoryOpen(false);
  }
  if(e.target.id==='chat-input'&&e.key==='Enter'&&(e.metaKey||e.ctrlKey)){
    e.preventDefault();$('#chat-form').requestSubmit();
  }
});
function defaultCourseId(){
  let selected;
  try{selected=Number(sessionStorage.getItem('study:course:'+state.user.id));}catch{}
  return state.courses.some(c=>c.id===selected)?selected:(state.courses.find(c=>c.name==='数据库系统概论')||state.courses[0])?.id??null;
}
async function restorePage(entry,mode='none'){
  if(!state.user||!state.navigationReady)return;
  const saved=entry?.studyPage;
  const views=['room','chat','materials','notebook','history','assessments','banks','uploaded-banks','questions','practice','assessment','growth'];
  const valid=saved?.userId===state.user.id&&views.includes(saved.view)&&
    (saved.courseId===null||state.courses.some(c=>c.id===saved.courseId));
  const page=valid?saved:{courseId:defaultCourseId(),view:globalThis.location?.hash==='#growth'?'growth':'room',params:{}};
  const historyMode=valid?mode:'replace';
  if(mode==='replace'||state.courseLoading||page.courseId!==(state.course?.id??null)){
    await switchCourse(page.courseId,page.view,page.params,historyMode);
  }else{
    await navigate(page.view,page.params,historyMode);
  }
}
async function resumePageNavigation(){
  if(!pendingHistoryNavigation)return;
  pendingHistoryNavigation=false;
  await restorePage(history.state);
}
globalThis.addEventListener?.('popstate',async event=>{
  if(!state.user||!state.navigationReady)return;
  if(state.busy){
    pendingHistoryNavigation=true;
    toast('回答完成后将返回所选页面');
    return;
  }
  await restorePage(event.state);
});
async function initialize(landing=false){
  state.navigationReady=false;
  state.health=await api('/health');
  state.courses=await api('/courses');
  state.navigationReady=true;
  globalThis.growthPresence?.start();
  if(landing)await switchCourse(defaultCourseId(),'room',{},'replace');
  else await restorePage(globalThis.history?.state,'replace');
}
document.addEventListener('DOMContentLoaded',async()=>{try{state.health=await api('/health');state.user=await api('/me');await initialize();}catch(e){if(state.user)toast(e.message);else renderLogin();}});

