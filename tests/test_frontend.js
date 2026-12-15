// Run with: node --test tests/test_frontend.js (no npm dependencies).
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
function harness(browser={}){
  const nodes=new Map(),requests=[],handlers={};
  const document={addEventListener(type,fn){(handlers[type]??=[]).push(fn);},querySelector(s){if(!nodes.has(s))nodes.set(s,{innerHTML:'',textContent:'',value:'',open:false,showModal(){this.open=true;},close(){this.open=false;},classList:{add(){},remove(){}}});return nodes.get(s);}};
  const c=vm.createContext({document,console,Intl,URLSearchParams,FormData,crypto:require('node:crypto').webcrypto,setTimeout(){return 1;},clearTimeout(){},addEventListener:document.addEventListener,...browser});
  for(const file of ['app.js','courses.js','question-export.js'])vm.runInContext(fs.readFileSync(path.join(__dirname,'../web',file),'utf8'),c);
  c.pending=requests;
  vm.runInContext(`const realAPI=api;api=(url,options)=>new Promise((resolve,reject)=>pending.push({url,options,resolve,reject}));shell=()=>{};saveChatDraft=()=>{};heading=(n,title,subtitle,extra='')=>title+extra;Object.assign(state,{user:{id:1},course:{id:1},courses:[{id:1}],health:{limits:{}},points:[]});`,c);
  return {run:s=>vm.runInContext(s,c),requests,node:s=>document.querySelector(s),dispatch:(type,e)=>Promise.all(handlers[type].map(fn=>fn(e)))};
}

function navigationHarness(browser={}){
  const historyWrites=[];
  const history={
    state:null,
    replaceState(state){this.state=state;historyWrites.push('replace');},
    pushState(state){this.state=state;historyWrites.push('push');}
  };
  const h=harness({history,...browser});
  h.run("document.body={classList:{remove(){}}}");
  return {...h,history,historyWrites,
    click:dataset=>h.dispatch('click',{target:{closest:()=>({dataset})}}),
    pop(entry){history.state=entry;return h.dispatch('popstate',{state:entry});}
  };
}

test('database textbook hides chapter creation and retry even for legacy server responses',async()=>{
  const h=navigationHarness();
  h.run(`state.course.name='数据库系统概论';beginView('notebook');
    const textbook={material_id:53,status:'success',chapter_notes_enabled:true,
      original_url:'/api/v1/materials/53/original?inline=true',
      entries:[{title:'第一章',page:1,children:[]}],chapters:[{path:'0',status:'ready',units:[]}]};`);
  for(const status of ['ready','failed']){
    const html=h.run(`textbook.chapters[0].status='${status}';notebookTextbookOutline(textbook)`);
    assert.doesNotMatch(html,/organize-textbook|逐章整理|重试未完成章节/);
    assert.match(html,/打开教材/);
    assert.match(html,/第一章/);
  }
  await h.click({action:'organize-textbook',id:'53'});
  assert.equal(h.requests.length,0);
  assert.match(h.run("state.course.name='国际金融学';notebookTextbookOutline(textbook)"),/重试未完成章节/);
});

test('module entry resets document scroll; both detail return and browser back restore the filtered bank',async()=>{
  const h=navigationHarness();
  await h.run(`globalThis.scrollY=253;globalThis.scrollTo=({top})=>globalThis.scrollY=top;
    state.navigationReady=true;
    renderBanks=async()=>{};renderAssessment=async()=>{};
    navigate('banks')`);
  assert.equal(h.run('scrollY'),0);
  h.run(`state.page=3;state.myQuestionFilterCourse=1;state.myQuestionFilters='source=system';
    scrollY=690;$('.bank-table-scroll').scrollLeft=310`);
  const entries=[];
  const replace=h.history.replaceState.bind(h.history);
  h.history.replaceState=entry=>{entries.push(entry);replace(entry);};
  await h.click({action:'bank-question',source:'system',task:'4',id:'5'});
  await h.run('openAssessment(4,1)');
  h.run("$('.bank-table-scroll').scrollLeft=0;state.myQuestionFilters=''");
  await h.click({action:'back-question-library'});
  assert.equal(h.run('state.page'),3);
  assert.equal(h.run('state.myQuestionFilters'),'source=system');
  assert.equal(h.run('scrollY'),690);
  assert.equal(h.node('.bank-table-scroll').scrollLeft,310);
  await h.run("navigate('room')");
  await h.pop(entries[0]);
  assert.equal(h.run('state.page'),3);
  assert.equal(h.run('scrollY'),690);
  await h.run("navigate('room');navigate('banks')");
  assert.equal(h.run('state.page'),1);
  assert.equal(h.run('scrollY'),0);
});

test('uploaded question return restores the mobile scrolling pane and bank filters',async()=>{
  const h=navigationHarness({getComputedStyle:()=>({overflowY:'auto'})});
  await h.run(`renderBank=async(id,filters)=>{state.bank={id};state.questionFilters=filters;};
    renderPractice=async(id,bankId)=>state.practiceBankId=bankId;openBank(17)`);
  h.run("state.page=2;state.questionFilters='keyword=SQL';$('.study-main').scrollTop=1100");
  await h.run('practice(11)');
  assert.equal(h.node('.study-main').scrollTop,0);
  await h.click({action:'back-bank'});
  assert.equal(h.node('.study-main').scrollTop,1100);
  assert.equal(h.run('state.page'),2);
  assert.equal(h.run('state.bank.id'),17);
  assert.equal(h.run('state.questionFilters'),'keyword=SQL');
});

test('only successful, current pagination scrolls to the returned list',async()=>{
  const h=navigationHarness();
  h.run("beginView('banks')");
  const scrolls=[];
  h.node('.bank-table-scroll').scrollIntoView=opts=>scrolls.push(opts.block);
  const next=h.click({action:'page',page:'2'});
  assert.equal(scrolls.length,0);
  h.requests[0].resolve({items:[{id:2,source:'upload',stem:'第二页'}],total:60,page_size:20});
  await next;
  assert.match(h.node('#workspace').innerHTML,/第二页/);
  assert.deepEqual(scrolls,['start']);
  const failed=h.run('turnQuestionPage(3)');
  h.requests.at(-1).reject(new Error('network'));
  await assert.rejects(failed,/network/);
  assert.equal(h.run('state.page'),2);
  const late=h.run('turnQuestionPage(1)');
  await h.run("navigate('room')");
  h.requests.at(-1).resolve({items:[],total:0,page_size:20});
  await late;
  assert.deepEqual(scrolls,['start']);
});

test('main navigation seeds history once and restores views without adding entries',async()=>{
  const h=navigationHarness();
  await h.run(`
    api=async url=>url==='/courses'?state.courses:[];
    refreshConversations=async()=>{};
    renderChat=()=>$('#workspace').innerHTML='学习问答';
    renderStudyView=async view=>$('#workspace').innerHTML=view;
    initialize()
  `);
  const home=h.history.state;
  await h.click({action:'navigate',view:'materials'});
  const materials=h.history.state;
  await h.click({action:'navigate',view:'notebook'});
  const notebook=h.history.state;
  await h.click({action:'navigate',view:'notebook'});
  assert.deepEqual(h.historyWrites,['replace','push','push']);
  await h.pop(materials);
  assert.equal(h.node('#workspace').innerHTML,'materials');
  await h.pop(home);
  assert.equal(home.studyPage.view,'room');
  assert.match(h.node('#workspace').innerHTML,/书房互动场景/);
  await h.pop(notebook);
  assert.equal(h.node('#workspace').innerHTML,'notebook');
  assert.equal(h.historyWrites.length,3);
});

test('growth opens without a course and participates in browser back and forward',async()=>{
  const location={pathname:'/',search:'',hash:''};
  const h=navigationHarness({location});
  h.run(`state.course=null;state.courses=[];state.navigationReady=true;
    globalThis.renderGrowth=async()=>$('#workspace').innerHTML='成长中心'`);
  await h.run("navigate('chat',{},'replace')");
  const home=h.history.state;
  await h.click({action:'navigate',view:'growth'});
  const growth=h.history.state;
  assert.equal(growth.studyPage.view,'growth');
  assert.equal(h.node('#workspace').innerHTML,'成长中心');
  await h.pop(home);
  assert.match(h.node('#workspace').innerHTML,/暂无课程/);
  await h.pop(growth);
  assert.equal(h.node('#workspace').innerHTML,'成长中心');
  assert.deepEqual(h.historyWrites,['replace','push']);
});

test('SQL drafts take precedence over the previous submitted answer',()=>{
  const h=harness();
  h.run("state.course.name='数据库系统概论'");
  const markup=h.run(`codeWorkspace({id:1,draft:{answer:'SELECT 2',revision:'draft-2'}},'assessment-answer','SELECT 1')`);
  assert.match(markup,/data-draft-revision="draft-2"/);
  assert.match(markup,/>SELECT 2<\/textarea>/);
  assert.doesNotMatch(markup,/SELECT 1/);
});

test('history restores the selected assessment question and discards an obsolete response',async()=>{
  const h=navigationHarness();
  await h.run("state.navigationReady=true;renderBanks=async()=>$('#workspace').innerHTML='我的题库';navigate('banks',{},'replace')");
  const banks=h.history.state;
  const items=['第一题','第二题'].map((stem,i)=>({id:i+5,stem,question_type:'true_false',knowledge_points:[],attempts:[]}));
  const detail={task:{id:7,title:'本周考察',status:'success'},items};
  const open=h.click({action:'open-assessment',id:'7'});
  h.requests[0].resolve(detail);
  await open;
  const next=h.click({action:'quiz-next'});
  h.requests[1].resolve(detail);
  await next;
  const second=h.history.state;
  assert.equal(second.studyPage.params.index,1);
  const reload=h.run('renderAssessment(7,1)');
  h.requests[2].resolve(detail);
  await reload;
  assert.equal(h.historyWrites.length,3);

  await h.pop(banks);
  const stale=h.pop(second);
  await h.pop(banks);
  h.requests[3].resolve(detail);
  await stale;
  assert.equal(h.node('#workspace').innerHTML,'我的题库');

  const forward=h.pop(second);
  assert.equal(h.requests[4].url,'/assessments/7/questions');
  h.requests[4].resolve(detail);
  await forward;
  assert.match(h.node('#workspace').innerHTML,/第二题/);
  assert.equal(h.historyWrites.length,3);
});

test('quiz polling keeps the waiting page mounted until questions or an error arrive',async()=>{
  for(const terminal of ['success','failed']){
    const timers=[];
    const h=harness({setTimeout(callback,delay){timers.push({callback,delay});return timers.length;}});
    const workspace=h.node('#workspace');
    const writes=[];
    Object.defineProperty(workspace,'innerHTML',{get:()=>writes.at(-1)||'',set:value=>writes.push(value)});
    h.run("state.view='assessment'");
    const nextPoll=()=>{
      assert.equal(timers.length,1);
      const timer=timers.shift();
      assert.equal(timer.delay,1000);
      return timer.callback();
    };
    const reply=(status,items=[])=>h.requests.at(-1).resolve({task:{id:7,kind:'quiz',status,progress:0},items});
    const first=h.run('renderAssessment(7)');
    reply('pending');
    await first;
    assert.match(workspace.innerHTML,/等待处理/);
    const initialWrites=writes.length;
    for(const status of ['pending','running','running']){
      const poll=nextPoll();
      assert.equal(writes.length,initialWrites);
      reply(status);
      await poll;
      assert.equal(writes.length,initialWrites);
    }
    assert.match(h.node('#assessment-wait-status').innerHTML,/正在生成题目/);
    assert.doesNotMatch(h.node('#assessment-wait-status').innerHTML,/0%/);
    const poll=nextPoll();
    reply(terminal,terminal==='success'?[{id:1,stem:'第一道题',question_type:'true_false',knowledge_points:[],attempts:[]}]:[]);
    await poll;
    assert.match(workspace.innerHTML,terminal==='success'?/第一道题/:/retry-task/);
    assert.equal(timers.length,0);
  }
});

test('going back while an answer is pending restores the target after the answer finishes',async()=>{
  const h=navigationHarness();
  h.node('#chat-input').focus=()=>{};
  await h.run(`
    state.navigationReady=true;
    renderStudyView=async()=>$('#workspace').innerHTML='课程资料';
    renderChat=()=>$('#workspace').innerHTML='学习问答';
    loadMessages=async()=>true;
    navigate('materials',{},'replace')
  `);
  const materials=h.history.state;
  await h.run("navigate('chat',{cid:8})");
  const sending=h.run("send('什么是索引？')");
  await h.pop(materials);
  assert.equal(h.run('state.view'),'chat');
  assert.match(h.node('#toast').textContent,/回答完成后/);
  h.requests[0].resolve({question:{status:'success'}});
  await sending;
  assert.equal(h.node('#workspace').innerHTML,'课程资料');
  assert.equal(h.history.state,materials);
  assert.equal(h.historyWrites.length,2);
});
test('SQL editor escapes source, preserves whitespace, and both question paths render the same editor',async()=>{
  const h=harness();h.run("state.course={id:1,name:'数据库系统概论'}");
  const question={id:7,stem:'列出学生编号',knowledge_points:[],question_type:'code',options:null};
  h.run('loadAttempts=async()=>{}');
  const opened=h.run('practice(7)');h.requests[0].resolve(question);await opened;
  assert.match(h.node('#workspace').innerHTML,/id="attempt-form".*?class="code-console"/s);
  assert.match(h.node('#workspace').innerHTML,/answer\.sql/);
  const generation=h.run('openAssessment(8)');
  h.requests[1].resolve({task:{id:8,status:'success'},items:[{...question,attempts:[]}]});await generation;
  assert.match(h.node('#workspace').innerHTML,/id="assessment-answer".*?class="code-console"/s);
  const markup=h.run(`sqlHighlight("SELECT '<tag>' -- <img>")`);
  assert.match(markup,/class="sql-keyword">SELECT/);assert.match(markup,/&lt;img&gt;/);
  assert.doesNotMatch(markup,/<img>|<tag>/);
  assert.equal(h.run("lineNumbers('a\\nb\\n')"),'1\n2\n3');
  assert.equal(h.run("practiceStatusLabel({grading:{score:87}},'code')"),'已评分');
  h.run("state.course.name='数据结构'");assert.doesNotMatch(h.run("codeEditor('attempt-form',{id:1})"),/answer\.sql/);
});

test('SQL colors distinguish functions, types, values and comments without changing the source',()=>{
  const h=harness(),highlight=source=>h.run('sqlHighlight('+JSON.stringify(source)+')');
  const query="SeLeCt COUNT (*), count, CAST(price AS NUMERIC), -1.2e+3, 'it''s SQL' FROM 成绩表 /* JOIN\n42 */";
  const markup=highlight(query);
  for(const [kind,value] of [['keyword','SeLeCt'],['function','COUNT'],['function','CAST'],['type','NUMERIC'],
    ['number','1.2e+3'],['string','&#39;it&#39;&#39;s SQL&#39;'],['comment','/* JOIN\n42 */']]){
    assert.ok(markup.includes('<span class="sql-'+kind+'">'+value+'</span>'),value);
  }
  assert.ok(markup.includes('(*), count, '));
  assert.equal(markup.replace(/<\/?span[^>]*>/g,'').replaceAll('&#39;',"'"),query+'\n');
  assert.equal(highlight('"select" select_id 中文select -- SUM(8)'), '&quot;select&quot; select_id 中文select <span class="sql-comment">-- SUM(8)</span>\n');
  assert.equal(highlight("'unfinished SELECT"),'<span class="sql-string">&#39;unfinished SELECT</span>\n');
  assert.equal(highlight('/* <tag>\nFROM'),'<span class="sql-comment">/* &lt;tag&gt;\nFROM</span>\n');
});

const assessment=title=>({task:{id:1,title,status:'success',mode:'mock'},items:[]});
test('late assessment and answer submission cannot replace another page',async()=>{
  const h=harness(),p=h.run('openAssessment(1)');h.run("beginView('materials')");h.node('#workspace').innerHTML='资料页';
  h.requests[0].resolve(assessment('旧考察'));await p;assert.equal(h.node('#workspace').innerHTML,'资料页');
  const submit=harness();
  submit.run("beginView('assessment');state.assessment={task:{id:1}};state.quizIndex=0;FormData=class{getAll(){return ['A'];}};");
  const form={id:'assessment-answer',dataset:{id:2},querySelector(){return {disabled:false};}};
  const saving=submit.dispatch('submit',{target:form,preventDefault(){}});
  assert.equal(submit.requests.length,1);
  submit.run("beginView('materials')");submit.node('#workspace').innerHTML='资料页';submit.requests[0].resolve({});await saving;
  assert.equal(submit.requests.length,1);assert.equal(submit.node('#workspace').innerHTML,'资料页');
});
test('first visit opens the database course even if another course is listed first',async()=>{
  const h=harness();
  await h.run(`sessionStorage={getItem(){return null;}};state.courses=[{id:20,name:'英语'},{id:22,name:'数据库系统概论'}];api=async url=>url==='/health'?{ai_mode:'mock'}:state.courses;switchCourse=async id=>{state.selectedCourseId=id;};initialize()`);
  assert.equal(h.run('state.selectedCourseId'),22);
});
test('returning users keep their selected course and stale selections fall back safely',async()=>{
  for(const [saved,expected] of [['20',20],['999',22]]){
    const h=harness();
    await h.run(`sessionStorage={getItem(){return '${saved}';}};state.courses=[{id:20,name:'英语'},{id:22,name:'数据库系统概论'}];api=async url=>url==='/health'?{}:state.courses;switchCourse=async id=>{state.selectedCourseId=id;};initialize()`);
    assert.equal(h.run('state.selectedCourseId'),expected);
  }
});
test('database welcome offers course questions and history without a course-creation prerequisite',()=>{
  const h=harness();h.run("state.course={id:1,name:'数据库系统概论'}");
  const html=h.run('courseWelcome()');
  assert.match(html,/数据库系统概论/);assert.match(html,/开始提问/);
  assert.match(html,/第三范式与 BCNF/);assert.match(html,/练习 SQL 查询/);
  assert.match(html,/data-view="history"/);assert.match(html,/搜索历史问答/);
  assert.doesNotMatch(html,/data-action="new-course"|根据这门课的历史聊天考考我/);
});
test('study room offers accessible entry points mapped to the existing views',()=>{
  const h=harness();h.run("state.course={id:1,name:'数据库系统概论'};renderRoomHome()");
  const html=h.node('#workspace').innerHTML;
  for(const view of ['chat','materials','practice-center','history','notebook','growth'])assert.match(html,new RegExp(`data-view="${view}"`));
  assert.match(html,/study-room-illustration\.png/);
  assert.match(html,/走近镜子：学习记忆/);
  assert.match(html,/hotspot-notebook[^>]*data-view="notebook"/);
  assert.match(html,/hotspot-growth[^>]*data-view="growth"/);
  assert.match(html,/打开窗户：学习问答/);
  assert.match(html,/room-window-left/);
  assert.doesNotMatch(html,/room-window-depth/);
  assert.match(html,/room-window-right/);
  assert.match(html,/room-open-background/);
  assert.match(html,/room-growth-ink/);
  assert.doesNotMatch(html,/room-growth\.png|<small>/);
  assert.doesNotMatch(html,/书房的其他角落/);
});
test('room links open an existing view and return to the room',async()=>{
  const h=navigationHarness();
  h.run("state.navigationReady=true;renderStudyView=async view=>$('#workspace').innerHTML=view");
  await h.run("navigate('room',{},'replace')");
  await h.click({action:'navigate',view:'materials'});
  assert.equal(h.node('#workspace').innerHTML,'materials');
  await h.click({action:'navigate',view:'room'});
  assert.match(h.node('#workspace').innerHTML,/书房互动场景/);
});
test('room entrance respects reduced motion and opens the selected destination',async()=>{
  const h=harness({matchMedia:()=>({matches:true})});
  h.run("navigate=async view=>{state.opened=view}; state.view='room'");
  await h.run("enterRoomObject({dataset:{view:'history'},closest:()=>({dataset:{}})})");
  assert.equal(h.run('state.opened'),'history');
});
test('room entrance aims at the chosen object before opening its destination',async()=>{
  const h=harness({matchMedia:()=>({matches:false}),setTimeout:fn=>{fn();return 1;}});
  h.run(`navigate=async view=>{state.opened=view};state.view='room';
    globalThis.testWorld={dataset:{},isConnected:true,style:{setProperty(k,v){this[k]=v}},setAttribute(){},getBoundingClientRect(){return {left:0,top:0,width:1000,height:500}}};
    globalThis.testButton={dataset:{view:'materials'},closest:()=>testWorld,getBoundingClientRect(){return {left:100,top:100,width:200,height:100}}}`);
  await h.run('enterRoomObject(testButton)');
  assert.equal(h.run('testWorld.style["--room-origin-x"]'),'20%');
  assert.equal(h.run('testWorld.style["--room-origin-y"]'),'30%');
  assert.equal(h.run('state.opened'),'materials');
});
test('other courses show their own subject and knowledge without database prompts',()=>{
  const h=harness();h.run("state.course={id:2,name:'数据结构'};state.points=[{name:'二叉树'}]");
  const html=h.run('courseWelcome()');
  assert.match(html,/数据结构/);assert.match(html,/了解二叉树/);
  assert.doesNotMatch(html,/第三范式|BCNF|JOIN|数据库系统概论/);
});
test('course management options keep the current course and respect an in-flight answer',async()=>{
  const h=harness();
  h.run("state.course={id:7};courseModal=rename=>state.management=rename?'rename':'new';switchCourse=()=>{throw new Error('unexpected switch');}");
  for(const value of ['new','rename']){
    const target={id:'course-select',value};
    await h.dispatch('change',{target});
    assert.equal(target.value,7);
    assert.equal(h.run('state.management'),value);
  }
  h.run("state.management=null;state.busy=true");
  await h.dispatch('change',{target:{id:'course-select',value:'new'}});
  assert.equal(h.run('state.management'),null);
  assert.match(h.node('#toast').textContent,/等待/);
});
test('switching to the database course installs teaching text before opening study records',async()=>{
  const h=harness();
  await h.run(`document.body={classList:{remove(){}}};state.courses=[{id:1,name:'数据库系统概论'}];state.cid=null;callLog=[];api=async url=>{callLog.push(url);return url.endsWith('/builtin-library')?{available:true,source_count:31}:[];};refreshConversations=async()=>{callLog.push('conversations');};navigate=async()=>{callLog.push('chat');};switchCourse(1)`);
  assert.deepEqual(JSON.parse(h.run('JSON.stringify(callLog)')),['/courses/1/builtin-library','/knowledge-points','conversations','chat']);
  assert.equal(h.run('state.courseLibrary.source_count'),31);
});
test('other courses do not receive the built-in database library',async()=>{
  const h=harness();
  await h.run(`document.body={classList:{remove(){}}};state.courses=[{id:2,name:'英语'}];state.cid=null;api=async url=>{if(url.endsWith('/builtin-library'))throw new Error('unexpected install');return [];};refreshConversations=async()=>{};navigate=async()=>{};switchCourse(2)`);
  assert.equal(h.run('state.course.name'),'英语');assert.equal(h.run('state.courseLibrary'),null);
});
test('local source installation is clearly distinguished from AI processing',()=>{
  const h=harness();const html=h.run("taskStatus({status:'success',mode:'local'})");
  assert.match(html,/本地文字已收录/);assert.doesNotMatch(html,/离线示例|AI 整理/);
});
test('latest assessment wins when responses finish in reverse order',async()=>{
  const h=harness(),a=h.run('openAssessment(1)'),b=h.run('openAssessment(2)');
  h.requests[1].resolve(assessment('新考察'));await b;h.requests[0].resolve(assessment('旧考察'));await a;
  assert.match(h.node('#workspace').innerHTML,/新考察/);assert.doesNotMatch(h.node('#workspace').innerHTML,/旧考察/);
});
test('assessment details retry the same question after a fetch failure',async()=>{
  const h=harness(),failed=h.run('openAssessment(7,2,9)');
  h.requests[0].reject(new Error('暂时中断 <script>'));
  await failed;
  const html=h.node('#workspace').innerHTML;
  assert.match(html,/暂时中断 &lt;script&gt;/);
  assert.match(html,/data-action="open-assessment" data-id="7" data-index="2" data-question-id="9"/);
  const button={dataset:{action:'open-assessment',id:'7',index:'2',questionId:'9'}};
  const retried=h.dispatch('click',{target:{closest:()=>button}});
  assert.equal(h.requests[1].url,'/assessments/7/questions');
  h.requests[1].resolve({task:{id:7,title:'重新读取成功',status:'success',mode:'mock'},items:[
    {id:8,stem:'另一道题',question_type:'short_answer',knowledge_points:[],attempts:[]},
    {id:9,stem:'目标题目',question_type:'short_answer',knowledge_points:[],attempts:[]}
  ]});
  await retried;
  assert.match(h.node('#workspace').innerHTML,/目标题目/);
});
test('leaving and returning to the same view invalidates old requests',async()=>{
  const h=harness(),p=h.run('openAssessment(1)');h.run("beginView('materials');beginView('assessment')");h.node('#workspace').innerHTML='重新打开的页';
  h.requests[0].resolve(assessment('旧考察'));await p;assert.equal(h.node('#workspace').innerHTML,'重新打开的页');
});
test('notebook waits for both requests and ignores navigation during the wait',async()=>{
  const h=harness();h.run("beginView('notebook')");const p=h.run('renderNotebook()');
  h.requests[0].resolve({keywords:[],points:[],tasks:[]});await Promise.resolve();
  h.run("beginView('materials')");h.node('#workspace').innerHTML='资料';h.requests[1].resolve([{id:99}]);await p;
  assert.equal(h.node('#workspace').innerHTML,'资料');assert.equal(h.run('state.points.length'),0);
});
test('course notebook ends at the chapter tree even when background jobs have records',async()=>{
  const h=harness(),point={id:1,catalog_number:1,name:'数据',chapter:'第1章 绪论',description:'数据库系统基础'};
  h.run("beginView('notebook')");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const loading=h.run('renderNotebook()');
  h.requests[0].resolve({points:[point],keywords:[],tasks:[{kind:'material',mode:'local',status:'success',summaries:['后台收录记录'],covered_source_ids:['c99']}],textbook_outline:{
    material_id:53,title:'数据库教材',status:'success',entries:[{title:'目录条目',page:2}],
    chapter_notes_enabled:true,chapters:[{path:'0',status:'ready',units:[]}]
  }});
  h.requests[1].resolve([point]);
  await loading;
  const html=h.node('#workspace').innerHTML;
  assert.match(html,/第1章 绪论/);
  assert.doesNotMatch(html,/目录条目|逐章整理|organize-textbook|point-add|整理任务与覆盖范围|预置资料|来源编号|后台收录记录|c99/);
  assert.ok(html.endsWith('</details></div>'));
});
test('custom notebook groups chapter spacing variants without showing the material job panel',async()=>{
  const h=harness();
  h.run("beginView('notebook')");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const loading=h.run('renderNotebook()');
  const points=[
    {id:1,chapter:'第一章  宏观经济学的科学',name:'模型'},
    {id:2,chapter:'第一章 宏观经济学的科学',name:'变量'}
  ];
  h.requests[0].resolve({points,keywords:[],tasks:[
    {id:42,kind:'material',status:'failed',mode:'openai',material_name:'macro_ch_2.pptx',error:'OpenAI 连接失败或超时'}
  ]});
  h.requests[1].resolve(points);
  await loading;
  const html=h.node('#workspace').innerHTML;
  assert.equal((html.match(/data-chapter="第一章 宏观经济学的科学"/g)||[]).length,1);
  assert.match(html,/2 个知识点/);
  assert.doesNotMatch(html,/资料整理进度|macro_ch_2\.pptx|OpenAI 连接失败或超时/);
});
test('macroeconomics notebook uses the textbook, keeps manual notes and previews the selected section',async()=>{
  const h=harness();
  h.run("state.course.name='中级宏观经济学';beginView('notebook')");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const loading=h.run('renderNotebook()');
  const points=[
    {id:1,chapter:'第一章  宏观经济学的科学',name:'课件生成的研究对象'},
    {id:2,chapter:'第一章  宏观经济学的科学',name:'我的人工笔记',manually_edited:true},
  ];
  h.requests[0].resolve({knowledge_source:'textbook',points:[points[1]],keywords:[],tasks:[],textbook_outline:{
    material_id:53,title:'宏观经济学',status:'success',original_url:'/api/v1/materials/53/original?inline=true',
    entries:[
      {title:'第1章 宏观经济学科学',page:21,children:[{title:'1.1 宏观经济学家研究什么',page:22,children:[]}]},
      {title:'第2章 宏观经济学的数据',page:34,children:[
        {title:'2.1 国内生产总值',page:35,printed_page:18,children:[]},
        {title:'2.2 消费者价格指数',page:39,children:[]}
      ]}
    ],chapters:[{path:'0',status:'success',units:[{path:'0.0',start:22,end:29,status:'success',points:[
      {name:'教材正文提炼的知识点',description:'教材知识点说明',pages:[22]}
    ]}]}]
  }});
  h.requests[1].resolve(points);
  await loading;
  const html=h.node('#workspace').innerHTML;
  assert.match(html,/第1章 宏观经济学科学[\s\S]+1\.1 宏观经济学家研究什么[\s\S]+第2章 宏观经济学的数据/);
  assert.match(html,/data-outline-path="0"[^>]*>[\s\S]*教材正文提炼的知识点[\s\S]*我的人工笔记[\s\S]*data-outline-path="1"/);
  assert.match(html,/point-edit[^>]+data-id="2"/);
  assert.doesNotMatch(html,/课件生成的研究对象|课件关键词|补充知识点|data-chapter="第一章/);
  assert.match(html,/data-action="outline-textbook" data-outline-path="1\.0"[^>]+><span>2\.1 国内生产总值<\/span><small>教材原文 ↗<\/small>/);
  h.node('[data-textbook-image]').addEventListener=()=>{};
  await h.dispatch('click',{target:{closest:()=>({dataset:{action:'outline-textbook',outlinePath:'1.0'}})}});
  assert.equal(h.node('#modal').open,true);
  const preview=h.node('#modal-content').innerHTML;
  assert.match(preview,/2\.1 国内生产总值[\s\S]+印刷第 18 页起/);
  assert.match(preview,/data-start="35" data-end="39" data-page="35"/);
  assert.match(preview,/src="\/api\/v1\/materials\/53\/textbook-outline\/page\?page=35"/);
  assert.match(preview,/href="\/api\/v1\/materials\/53\/original\?inline=true#page=35"/);
});
test('textbook priority keeps courseware points out while the textbook is pending or unreadable',async()=>{
  for(const status of ['pending','failed']){
    const h=harness();
    h.run("state.course.name='国际金融学';beginView('notebook')");
    Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
    const loading=h.run('renderNotebook()');
    const points=[{id:1,chapter:'第1章 汇率',name:'课件术语'}];
    h.requests[0].resolve({knowledge_source:'textbook',points:[],keywords:[],tasks:[],textbook_outline:{
      material_id:9,title:'国际金融教材',status,entries:[],error:status==='failed'?'未读取到教材目录':null,
    }});
    h.requests[1].resolve(points);
    await loading;
    const html=h.node('#workspace').innerHTML;
    assert.match(html,/国际金融教材/);
    assert.doesNotMatch(html,/课件术语/);
  }
});
function textbookNotebook(status='ready'){
  return {knowledge_source:'textbook',points:[],keywords:[],tasks:[],textbook_outline:{
    material_id:53,title:'宏观经济学',status:'success',chapter_notes_enabled:true,
    original_url:'/api/v1/materials/53/original?inline=true',
    entries:[{title:'第1章 经济模型',page:1,children:[{title:'1.1 模型与变量',page:2}]}],
    chapters:[{path:'0',status,units:[]}],
  }};
}
function startTextbookNotebookRender(h,notebook){
  const next=h.requests.length;
  const render=h.run('renderNotebook()');
  h.requests[next].resolve(notebook);
  h.requests[next+1].resolve([]);
  return render;
}
test('opening a ready textbook starts notes once and displays partial results on polling',async()=>{
  const h=harness();
  h.run("state.course.name='中级宏观经济学';beginView('notebook');globalThis.nextPoll=null;pollStudy=fn=>{nextPoll=fn}");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const first=startTextbookNotebookRender(h,textbookNotebook());
  await new Promise(setImmediate);
  assert.equal(h.requests[2].url,'/materials/53/textbook-notes?retry_failed=false');
  assert.equal(h.requests[2].options.method,'POST');
  const concurrent=startTextbookNotebookRender(h,textbookNotebook());
  await new Promise(setImmediate);
  assert.equal(h.requests.length,5);
  h.requests[2].resolve({material_id:53,chapters:1});
  await Promise.all([first,concurrent]);
  assert.match(h.node('#workspace').innerHTML,/正在从教材提炼知识点。已整理 0 \/ 1 章/);
  assert.doesNotMatch(h.node('#workspace').innerHTML,/逐章整理/);

  const next=h.requests.length;
  const partial=h.run('nextPoll()');
  const payload=textbookNotebook('running');
  payload.textbook_outline.chapters[0].units=[{path:'0.0',start:2,end:3,status:'success',points:[
    {name:'内生变量',description:'在模型内部决定的变量。',pages:[2]},
  ]}];
  h.requests[next].resolve(payload);
  h.requests[next+1].resolve([]);
  await partial;
  assert.match(h.node('#workspace').innerHTML,/已有 1 个知识点[\s\S]*第1章 经济模型[\s\S]*1\.1 模型与变量[\s\S]*内生变量/);
  assert.doesNotMatch(h.node('#workspace').innerHTML,/data-note-page/);
});
test('a textbook auto-start error offers a retry without submitting again on rerender',async()=>{
  const h=harness();
  h.run("state.course.name='中级宏观经济学';beginView('notebook')");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const render=startTextbookNotebookRender(h,textbookNotebook());
  await new Promise(setImmediate);
  h.requests[2].reject(new Error('暂时无法连接'));
  await render;
  await startTextbookNotebookRender(h,textbookNotebook());
  assert.equal(h.requests.filter(request=>request.options?.method==='POST').length,1);
  assert.match(h.node('#workspace').innerHTML,/重试整理教材[\s\S]*暂时无法连接/);
});
test('notebook keeps knowledge points and keywords supplied by the active DOCX textbook',async()=>{
  const h=harness();
  h.run("state.course.name='国际金融学';beginView('notebook')");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const loading=h.run('renderNotebook()');
  const points=[{id:1,chapter:'第1章 汇率',name:'汇率制度',evidence_count:1}];
  h.requests[0].resolve({knowledge_source:'textbook',points,keywords:[{name:'固定汇率',knowledge_point_ids:[1]}],tasks:[],textbook_outline:{
    material_id:9,title:'国际金融教材.docx',status:'success',entries:[{title:'第1章 汇率',children:[]}],
  }});
  h.requests[1].resolve(points);
  await loading;
  const html=h.node('#workspace').innerHTML;
  assert.match(html,/data-action="keyword"[^>]+data-word="固定汇率"/);
  assert.match(html,/国际金融教材\.docx[\s\S]*汇率制度[\s\S]*point-sources[^>]+data-id="1"/);
});
test('database system notebook keeps its existing catalog when the textbook is present',async()=>{
  const h=harness();
  h.run("state.course.name='数据库系统概论';beginView('notebook')");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const loading=h.run('renderNotebook()');
  const points=[{id:1,catalog_number:1,chapter:'第1章 绪论',name:'数据库定义',description:'数据库基础'},
    {id:2,chapter:'第1章 绪论',name:'旧版生成条目'}];
  h.requests[0].resolve({knowledge_source:'preset',points,keywords:[{name:'数据库',knowledge_point_ids:[1]}],tasks:[],textbook_outline:{
    material_id:12,title:'数据库教材',status:'ready',chapter_notes_enabled:true,
    entries:[{title:'第1章 绪论',page:5,children:[]}],chapters:[{path:'0',status:'ready',units:[]}],
  }});
  h.requests[1].resolve(points);
  await loading;
  const html=h.node('#workspace').innerHTML;
  assert.equal(h.requests.length,2);
  assert.equal((html.match(/<span>第1章 绪论<\/span>/g)||[]).length,1);
  assert.match(html,/data-action="point-textbook"[^>]*data-id="1"[\s\S]*数据库定义[\s\S]*教材原文/);
  assert.doesNotMatch(html,/数据库教材|旧版生成条目|逐章整理/);
  assert.match(html,/data-action="keyword"[^>]+data-word="数据库"/);
});
test('textbook chapter merging keeps unrelated material and keyword results available',async()=>{
  const h=harness();
  const list=h.node('#knowledge-list');list.dataset={keyword:''};
  h.run(`beginView('notebook');state.notebook={
    points:[
      {id:1,chapter:'第十二章 数据库恢复',name:'日志重做',evidence_count:2},
      {id:2,chapter:'第十二章 分布式数据库',name:'分片'},
      {id:3,chapter:'第十二章 数据库恢复',name:'人工笔记'},
    ],keywords:[{name:'恢复',knowledge_point_ids:[1]}],
    textbook_outline:{status:'success',material_id:41,title:'数据库教材',entries:[{title:'第１２章 数据库恢复'}]},
  };`);
  const outline=h.node('#notebook-outline-content');
  const all=h.run('notebookSections(state.notebook,state.notebook.textbook_outline,null)');
  assert.match(all.outline,/日志重做[\s\S]*point-sources[^>]*data-id="1"[\s\S]*point-edit[^>]*data-id="1"/);
  assert.doesNotMatch(all.outline,/分片/);
  assert.match(all.pointsHTML,/补充知识点[\s\S]*分片/);
  const button={dataset:{action:'keyword',word:'恢复'},parentElement:{querySelectorAll:()=>[]}};
  const click=()=>h.dispatch('click',{target:{closest:()=>button}});
  await click();
  assert.match(outline.innerHTML,/data-outline-path="0" open>[\s\S]*日志重做/);
  assert.doesNotMatch(outline.innerHTML,/人工笔记/);
  assert.equal(list.innerHTML,'');
  await click();
  assert.match(outline.innerHTML,/人工笔记/);
  assert.match(list.innerHTML,/分片/);
});
test('textbook preview keeps its image and PDF jump in sync when turning pages',()=>{
  const h=harness();
  h.run(`const viewer={dataset:{start:'35',end:'39',page:'35',pagePath:'/api/v1/materials/53/textbook-outline/page',pdf:'true'},querySelector:$};
    $('[data-textbook-original]').hash='#page=35';
    turnTextbookPage({closest:()=>viewer,dataset:{step:'1'}})`);
  assert.equal(h.node('[data-textbook-image]').src,'/api/v1/materials/53/textbook-outline/page?page=36');
  assert.equal(h.node('[data-textbook-original]').hash,'page=36');
  assert.equal(h.node('[data-textbook-page]').textContent,'PDF 第 36 页');
});
test('chapter notes appear as separate cards while textbook sections keep their preview',async()=>{
  const h=harness();
  h.run(`state.course.name='数据库原理选修'; beginView('notebook'); state.notebook={textbook_outline:{
    material_id:53, title:'通用数据库教材', status:'success', last_page:12, chapter_notes_enabled:true,
    original_url:'/api/v1/materials/53/original?inline=true',
    entries:[{title:'第1章 关系数据库',page:2,children:[{title:'1.1 关系',page:4,children:[]}]},{title:'第2章 查询',page:8,children:[]}],
    chapters:[{path:'0',status:'success',units:[{path:'0.0',start:4,end:7,status:'success',points:[
      {name:'关系的定义',description:'关系是元组的集合。',pages:[6]},
      {name:'元组',description:'关系中的一行。'}]}]}, {path:'1',status:'ready',units:[]}]
  }};`);
  const html=h.run('notebookTextbookOutline(state.notebook.textbook_outline)');
  assert.match(html,/1\.1 关系[\s\S]*textbook-note[^>]*>\s*<strong>关系的定义<\/strong><p[^>]*>关系是元组的集合。<\/p>[\s\S]*textbook-note[^>]*>\s*<strong>元组<\/strong>/);
  assert.doesNotMatch(html,/data-note-page|教材原文 · PDF 第 6 页/);
  assert.match(html,/打开教材/);
  assert.match(html,/data-action="organize-textbook" data-id="53">逐章整理/);
  h.node('[data-textbook-image]').addEventListener=()=>{};
  await h.dispatch('click',{target:{closest:()=>({dataset:{action:'outline-textbook',outlinePath:'0.0'}})}});
  assert.match(h.node('#modal-content').innerHTML,/textbook-outline\/page\?page=4/);
});
test('textbook outline preview is available in any course and labels unresolved locations',()=>{
  const h=harness();
  h.run(`state.course.name='国际金融学';beginView('notebook');
    state.notebook={textbook_outline:{material_id:12,title:'国际金融教材',original_url:'/api/v1/materials/12/original?inline=true',
      entries:[{title:'第一章 汇率',page:12,children:[{title:'1.1 汇率制度',page:null,source_page:7,children:[]}]}]}}`);
  h.node('[data-textbook-image]').addEventListener=()=>{};
  assert.match(h.run('notebookTextbookOutline(state.notebook.textbook_outline)'),/目录原页 ↗/);
  h.run("openOutlineTextbook('0.0')");
  assert.match(h.node('#modal-content').innerHTML,/目录原页 · PDF 第 7 页/);
  assert.match(h.node('#modal-content').innerHTML,/src="\/api\/v1\/materials\/12\/textbook-outline\/page\?page=7"/);
});
test('chat directory independently folds chapters and sections and prompts with the leaf name',()=>{
  const h=harness();
  h.run("state.points=[{name:'基本表的定义、删除与修改',chapter:'第3章 SQL',description:'基础 · 数据定义',catalog_number:39},{name:'SQL 安全',chapter:'第4章 安全',description:'基础 · 数据定义',catalog_number:71},{name:'队列',chapter:'结构',description:'用户笔记 · 不属于小节'}]");
  const closed=h.run('directory()');
  assert.equal((closed.match(/<details /g)||[]).length,5);
  assert.doesNotMatch(closed,/ open>|用户笔记|point-history|point-edit/);
  assert.match(closed,/data-action="prompt" data-text="什么是基本表的定义、删除与修改？"><span class="knowledge-number">039<\/span>/);
  assert.match(closed,/data-text="什么是队列？"/);
  const open=h.run("directory(new Set([JSON.stringify(['第3章 SQL']),JSON.stringify(['第3章 SQL','数据定义'])]))");
  assert.equal((open.match(/ open>/g)||[]).length,2);
  assert.match(open,/ open><summary><span>第3章 SQL<\/span>/);
  assert.match(open,/ open><summary><span>数据定义<\/span>/);
});
test('notebook groups numbered points by chapter and subsection and keeps direct chapter leaves',()=>{
  const h=harness();
  const points=[
    {id:61,catalog_number:38,name:'模式的定义与删除',chapter:'第3章 SQL',description:'数据库系统基础 · 数据定义'},
    {id:20,catalog_number:39,name:'基本表的定义、删除与修改',chapter:'第3章 SQL',description:'数据库系统基础 · 数据定义'},
    {id:44,catalog_number:83,name:'数据库完整性概述',chapter:'第5章 数据库完整性',description:'数据库系统基础'}
  ];
  const html=h.run(`notebookPoints(${JSON.stringify(points)},new Set(['第3章 SQL']))`);
  assert.equal((html.match(/<details /g)||[]).length,2);
  assert.equal((html.match(/<strong>数据定义<\/strong>/g)||[]).length,1);
  assert.match(html,/data-chapter="第3章 SQL" open>[\s\S]*2 个知识点[\s\S]*038[\s\S]*039/);
  assert.match(html,/data-chapter="第5章 数据库完整性">[\s\S]*<ul class="knowledge-branches"><li class="knowledge-leaf">/);
  assert.doesNotMatch(html,/相关聊天|point-history|point-edit/);
});
test('custom notebook offers manual creation and submits to the current course',async()=>{
  const h=harness();
  h.run("beginView('notebook');heading=(n,title,intro,action)=>action;FormData=class{constructor(form){return form.fields}}");
  Object.assign(h.node('#knowledge-list'),{dataset:{},querySelectorAll:()=>[]});
  const loading=h.run('renderNotebook()');
  h.requests[0].resolve({points:[],keywords:[],tasks:[]});h.requests[1].resolve([]);await loading;
  assert.match(h.node('#workspace').innerHTML,/data-action="point-add"/);
  assert.doesNotMatch(h.node('#workspace').innerHTML,/organize-memory/);
  const button={dataset:{action:'point-add'}};
  await h.dispatch('click',{target:{closest:()=>button}});
  assert.match(h.node('#modal-content').innerHTML,/id="point-form"/);
  assert.doesNotMatch(h.node('#modal-content').innerHTML,/name="merge_into"/);
  const form={id:'point-form',dataset:{id:''},fields:[['name','队列'],['chapter','线性表'],['description','先进先出']],querySelector:()=>({})};
  const saving=h.dispatch('submit',{target:form,preventDefault(){}});
  assert.equal(h.requests[2].url,'/courses/1/knowledge-points');
  assert.deepEqual(JSON.parse(h.requests[2].options.body),Object.fromEntries(form.fields));
  h.run("beginView('materials')");h.requests[2].resolve({id:1});await saving;
});
test('custom notebook keyword selection shows matching branches and a second click restores the tree',async()=>{
  const h=harness(),list=h.node('#knowledge-list');
  list.dataset={keyword:''};
  h.run("beginView('notebook');state.notebook={keywords:[{name:'复习',knowledge_point_ids:[1]}],points:[{id:1,name:'队列',chapter:'数据结构',description:'自定义 · 说明',evidence_count:1},{id:2,name:'进程',chapter:'系统',description:''}]}");
  const btn={dataset:{action:'keyword',word:'复习'},parentElement:{querySelectorAll:()=>[btn]},setAttribute(k,v){this[k]=v;}};
  const click=()=>h.dispatch('click',{target:{closest:()=>btn}});
  await click();
  assert.equal(btn['aria-pressed'],'true');
  assert.match(list.innerHTML,/data-chapter="数据结构" open>/);
  assert.match(list.innerHTML,/自定义 · 说明/);
  assert.match(list.innerHTML,/point-sources/);
  assert.match(list.innerHTML,/point-edit/);
  assert.doesNotMatch(list.innerHTML,/进程|相关聊天/);
  await click();
  assert.equal(btn['aria-pressed'],'false');
  assert.match(list.innerHTML,/进程/);
});
test('material paging ignores an older response',async()=>{
  const h=harness();h.run("beginView('materials')");const a=h.run('loadMaterials()');h.run('state.page=2');const b=h.run('loadMaterials()');
  const result=name=>({items:[{id:1,filename:name,size:2,task:{status:'success'}}],total:1});
  h.requests[1].resolve(result('新页'));await b;h.requests[0].resolve(result('旧页'));await a;
  assert.match(h.node('#materials-list').innerHTML,/新页/);assert.doesNotMatch(h.node('#materials-list').innerHTML,/旧页/);
});
test('late messages cannot overwrite a different conversation',async()=>{
  const h=harness();h.run("beginView('chat');state.cid=1");const a=h.run('loadMessages(false)');h.run('state.cid=2');const b=h.run('loadMessages(false)');
  h.requests[1].resolve({items:[{id:22}],total:1,page:1});await b;h.requests[0].resolve({items:[{id:11}],total:1,page:1});await a;
  assert.equal(h.run('state.messages[0].id'),22);
});
test('assistant markdown escapes raw HTML and rejects executable links',()=>{
  const h=harness();
  const source='<img src=x onerror="alert(1)">\n\n[unsafe](javascript:alert) [safe](https://example.com/?a=1&b=2)';
  const html=h.run(`markdown(${JSON.stringify(source)})`);
  assert.doesNotMatch(html,/<img|href="javascript:/i);
  assert.match(html,/&lt;img src=x onerror=&quot;alert\(1\)&quot;&gt;/);
  assert.match(html,/href="https:\/\/example\.com\/\?a=1&amp;b=2"/);
  assert.match(html,/rel="noopener noreferrer"/);
});
test('fenced code preserves SQL and HTML literally with a lossless copy payload',()=>{
  const h=harness(),code="SELECT '<script>alert(1)</script>' AS value;\n-- 中文 & quotation \" '";
  const html=h.run(`markdown(${JSON.stringify('```sql\n'+code+'\n```')})`);
  assert.match(html,/<figure class="code-block">/);
  assert.match(html,/data-action="copy-code"/);
  assert.doesNotMatch(html,/<script>/);
  const encoded=html.match(/data-copy="([^"]*)"/)[1].replace(/&#39;/g,"'");
  assert.equal(decodeURIComponent(encoded),code);
  assert.match(html,/<pre><code>SELECT &#39;&lt;script&gt;/);
});
test('markdown formats headings, emphasis, lists, quotations and tables',()=>{
  const h=harness();
  const source='# 概念\n\n**主键**与 `id`\n\n- 唯一\n- 非空\n\n1. 建表\n2. 插入\n\n> 检查约束\n\n| 字段 | 类型 |\n| --- | --- |\n| id | INTEGER |';
  const html=h.run(`markdown(${JSON.stringify(source)})`);
  for(const fragment of ['<h2>概念</h2>','<strong>主键</strong>','<code>id</code>','<ul><li>唯一</li><li>非空</li></ul>','<ol><li>建表</li><li>插入</li></ol>','<blockquote>检查约束</blockquote>','<th>字段</th>','<td>INTEGER</td>'])assert.ok(html.includes(fragment),fragment);
});
test('only assistant messages render markdown and model labels reflect configured mode',()=>{
  const h=harness(),message={id:1,content:'**解释** <script>alert(1)</script>',knowledge_points:[]};
  const user=h.run(`messageHTML(${JSON.stringify({...message,role:'user'})})`);
  const assistant=h.run(`messageHTML(${JSON.stringify({...message,role:'assistant'})})`);
  assert.ok(user.includes('**解释**'));
  assert.doesNotMatch(user,/<strong>解释<\/strong>/);
  assert.ok(assistant.includes('<strong>解释</strong>'));
  assert.doesNotMatch(assistant,/<script>/);
  assert.equal(h.run("state.health={ai_mode:'mock',model:'gpt-6.2-astra'};modelName()"),'离线示例');
  assert.equal(h.run("state.health={ai_mode:'openai',model:'gpt-6.2-astra'};modelName()"),'gpt-6.2-astra');
});
test('creating a course while another is selected calls create rather than rename',async()=>{
  const h=harness();h.node('#modal').close=()=>{};
  h.run(`FormData=class{*[Symbol.iterator](){yield ['name','新课程'];}};api=async(url,options)=>{pending.push({url,options});if(url==='/courses')return options?.method==='POST'?{id:2}:[{id:2,name:'新课程'}];if(url==='/knowledge-points')return [];if(url.startsWith('/conversations'))return {items:[],total:0};throw new Error('unexpected request '+url);};`);
  const form={id:'course-form',dataset:{rename:'no'},querySelector(){return {disabled:false};}};
  await h.dispatch('submit',{target:form,preventDefault(){}});
  assert.equal(h.requests[0].url,'/courses');
  assert.equal(h.requests[0].options.method,'POST');
  assert.equal(h.run('state.course.id'),2);
  assert.equal(h.run('state.courses.length'),1);
});

const aiConfiguration={provider:'OpenAI',mode:'openai',model:'gpt-6.2-astra',endpoint_host:'api.openai.com',key_configured:true,timeout_seconds:35,status:'not_checked',notice:'连接状态尚未检查；配置密钥不代表服务已连通。'};
const modelCatalog={models:[{id:'gpt-6.2-astra',label:'GPT-6.2 Astra',description:'当前服务提供的通用模型。'}],selected_model:'gpt-6.2-astra',default_model:'gpt-6.2-astra'};
const alternateFixture={...modelCatalog,models:[...modelCatalog.models,{id:'gpt-6.1-sol',label:'GPT-6.1 Sol'}]};
async function openAiPanel(h,info=aiConfiguration,catalog=modelCatalog){const p=h.run('openAiInfo()');h.requests.at(-1).resolve({...info});await Promise.resolve();if(info.mode!=='mock'&&info.key_configured){assert.equal(h.requests.at(-1).url,'/ai/models');h.requests.at(-1).resolve(catalog);}await p;}
test('configured model is explicitly unverified until a real connection check',async()=>{
  const h=harness();await openAiPanel(h);
  const html=h.node('#modal-content').innerHTML;
  assert.equal(h.requests[0].url,'/ai/status');
  assert.match(html,/未检查/);assert.doesNotMatch(html,/配置密钥不代表服务已连通/);
  assert.match(html,/data-action="ai-check"/);assert.doesNotMatch(html,/已连接|ai-check-meta/);
  assert.match(html,/OpenAI/);assert.match(html,/GPT-6\.2 Astra/);assert.doesNotMatch(html,/api\.openai\.com/);
  assert.equal(h.run('modelName()'),'gpt-6.2-astra');
  assert.match(html,/id="ai-model-select"[^>]* disabled/);
  assert.match(h.node('.topbar [data-action="ai-info"]').className,/unverified/);
});
test('connection check calls diagnostics once and shows actual verification time and latency',async()=>{
  const h=harness();await openAiPanel(h);const p=h.run('checkAiConnection()');
  assert.equal(h.requests[2].url,'/ai/check');assert.equal(h.requests[2].options.method,'POST');
  assert.match(h.node('#modal-content').innerHTML,/检查中/);
  assert.match(h.node('#modal-content').innerHTML,/data-action="ai-check" disabled/);
  await h.run('checkAiConnection()');assert.equal(h.requests.length,3);
  h.requests[2].resolve({...aiConfiguration,status:'verified',checked_at:'2026-11-18T14:06:41Z',latency_ms:504,notice:'已验证真实鉴权和模型可用性。此检查不生成回答，不代表回答质量评测通过。'});await p;
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/已验证密钥和模型列表，未检查账户余额/);
  assert.match(html,/已连接/);assert.match(html,/11\/18 22:06 · 504 ms/);
  assert.doesNotMatch(html,/不代表回答质量评测通过/);assert.match(html,/检查连接/);
  assert.match(h.node('.topbar [data-action="ai-info"]').className,/verified/);
});
test('connection failure shows the real escaped error and removes previous success indicators',async()=>{
  const h=harness();await openAiPanel(h,{...aiConfiguration,status:'verified',checked_at:'2026-11-18T14:06:41Z',latency_ms:504});
  const p=h.run('checkAiConnection()');h.requests[2].reject(new Error('密钥无效（HTTP 401） <script>alert(1)</script>'));await p;
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/连接失败/);assert.match(html,/密钥无效（HTTP 401） &lt;script&gt;/);
  assert.doesNotMatch(html,/<script>|已连接|ai-check-meta/);
  assert.equal(h.run('state.aiStatus.status'),'failed');
  assert.match(h.node('.topbar [data-action="ai-info"]').className,/unverified/);
});
test('closing an AI modal ignores a late successful check without reopening it',async()=>{
  const h=harness();await openAiPanel(h);const p=h.run('checkAiConnection()');
  h.node('#modal').close();const before=h.node('#modal-content').innerHTML;
  h.requests[2].resolve({...aiConfiguration,status:'verified'});await p;
  assert.equal(h.node('#modal').open,false);assert.equal(h.node('#modal-content').innerHTML,before);
  assert.equal(h.run('state.aiStatus.status'),'not_checked');
});
test('late AI status cannot replace another modal or a newly navigated page',async()=>{
  const h=harness(),p=h.run('openAiInfo()');h.run('modal("其他窗口","保留其他内容")');
  h.requests[0].resolve(aiConfiguration);await p;
  assert.match(h.node('#modal-content').innerHTML,/保留其他内容/);assert.doesNotMatch(h.node('#modal-content').innerHTML,/OpenAI/);
  const moved=harness(),loading=moved.run('openAiInfo()');moved.run("beginView('materials')");const before=moved.node('#modal-content').innerHTML;
  moved.requests[0].resolve(aiConfiguration);await loading;assert.equal(moved.node('#modal-content').innerHTML,before);
});
test('offline mode and missing keys cannot trigger an online connection check',async()=>{
  const offline=harness();await openAiPanel(offline,{...aiConfiguration,mode:'mock',status:'demo',key_configured:false,notice:'离线示例不会调用在线模型。'});
  const html=offline.node('#modal-content').innerHTML;assert.match(html,/离线示例/);assert.doesNotMatch(html,/不会调用在线模型|data-action="ai-check"|id="ai-model-select"/);
  await offline.run('checkAiConnection()');assert.equal(offline.requests.length,1);assert.equal(offline.run('modelName()'),'离线示例');
  const missing=harness();await openAiPanel(missing,{...aiConfiguration,status:'not_configured',key_configured:false});
  assert.match(missing.node('#modal-content').innerHTML,/缺少 API 密钥/);assert.match(missing.node('#modal-content').innerHTML,/\.env.*OPENAI_API_KEY/);
  await missing.run('checkAiConnection()');assert.equal(missing.requests.length,1);
});
test('status read failure provides a retry and preserves the actual error safely',async()=>{
  const h=harness(),p=h.run('openAiInfo()');h.requests[0].reject(new Error('服务暂时不可用 <img src=x>'));await p;
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/服务暂时不可用 &lt;img src=x&gt;/);assert.doesNotMatch(html,/<img/);
  assert.match(html,/data-action="ai-info"/);assert.match(html,/重新加载/);
});

test('five answer styles have distinct descriptions and save only the selected account preference',async()=>{
  const h=harness();h.run("state.user={id:1,login_name:'alice',answer_style:'basic',ai_model:'gpt-6.2-astra'}");
  const options=h.run('answerStyleOptions()');
  for(const [value,label] of [['basic','基础讲解'],['concise','简洁回答'],['detailed','详细讲解'],['guided','逐步引导'],['review','考前复习']])assert.match(options,new RegExp(`value="${value}"[^>]*>${label}`));
  h.node('#style-select').value='detailed';const p=h.dispatch('change',{target:{id:'style-select',value:'detailed'}});
  assert.equal(h.requests[0].url,'/me/preferences');assert.deepEqual(JSON.parse(h.requests[0].options.body),{answer_style:'detailed'});
  assert.equal(h.node('#style-select').disabled,true);
  h.requests[0].resolve({answer_style:'detailed',ai_model:'gpt-6.2-astra'});await p;
  assert.equal(h.run('state.user.answer_style'),'detailed');assert.equal(h.node('#style-select').value,'detailed');assert.equal(h.node('#style-select').disabled,false);
  assert.match(h.run('answerStyleInfo().description'),/推导步骤/);
});

test('preference failures restore the saved selection and duplicate saves cannot race',async()=>{
  const h=harness();h.run("state.user={id:1,answer_style:'basic',ai_model:'gpt-6.2-astra'}");
  const control={value:'review'},first=h.run("savePreference('answer_style','detailed')");
  await h.dispatch('change',{target:{id:'style-select',...control}});assert.equal(h.requests.length,1);
  h.requests[0].reject(new Error('保存失败'));await first;
  assert.equal(h.run('state.user.answer_style'),'basic');assert.equal(h.node('#style-select').value,'basic');assert.equal(h.run('state.preferencePending'),null);assert.match(h.node('#toast').textContent,/保存失败/);
});

test('model options come from the service and switching invalidates previous connection success',async()=>{
  const h=harness();h.run("state.user={id:1,answer_style:'guided',ai_model:'gpt-6.2-astra'}");
  await openAiPanel(h,{...aiConfiguration,status:'verified',checked_at:'2026-11-18T14:06:41Z',latency_ms:504},alternateFixture);
  const picker=h.run('modelSettingsHTML(state.aiInfo)');
  assert.doesNotMatch(picker,/<p[ >]|aria-describedby=|统一使用|已从 OpenAI 模型目录确认/);
  assert.doesNotMatch(picker,/<select[^>]+ disabled/);
  assert.equal(h.requests[1].url,'/ai/models');assert.match(h.node('#modal-content').innerHTML,/GPT-6.1 Sol/);assert.doesNotMatch(h.node('#modal-content').innerHTML,/逐步引导/);
  const p=h.dispatch('change',{target:{id:'ai-model-select',value:'gpt-6.1-sol'}});
  assert.deepEqual(JSON.parse(h.requests[2].options.body),{ai_model:'gpt-6.1-sol'});
  h.requests[2].resolve({answer_style:'guided',ai_model:'gpt-6.1-sol'});await p;
  assert.equal(h.run('state.user.ai_model'),'gpt-6.1-sol');assert.equal(h.run('modelName()'),'gpt-6.1-sol');assert.equal(h.run('state.aiStatus.status'),'not_checked');
  assert.doesNotMatch(h.node('#modal-content').innerHTML,/已连接|ai-check-meta/);assert.match(h.node('#modal-content').innerHTML,/未检查/);assert.equal(h.node('#toast').textContent,'模型已保存');
  assert.match(h.node('.topbar [data-action="ai-info"]').className,/unverified/);
});

test('model list failure has a retry and never invents selectable models',async()=>{
  const h=harness(),p=h.run('openAiInfo()');h.requests[0].resolve(aiConfiguration);await Promise.resolve();
  h.requests[1].reject(new Error('模型列表暂不可用 <script>'));await p;
  const html=h.node('#modal-content').innerHTML;assert.match(html,/模型列表暂不可用 &lt;script&gt;/);assert.doesNotMatch(html,/<script>|gpt-6.1-sol/);assert.match(html,/data-action="ai-models"/);assert.match(html,/id="ai-model-select"[^>]* disabled/);
  await h.run("savePreference('ai_model','invented-model')");assert.equal(h.requests.length,2);
});

test('late model catalog and preference responses cannot update another account',async()=>{
  const h=harness(),p=h.run('openAiInfo()');h.requests[0].resolve(aiConfiguration);await Promise.resolve();
  h.run("state.user={id:2,answer_style:'basic',ai_model:'gpt-6.2-astra'}");const before=h.node('#modal-content').innerHTML;
  h.requests[1].resolve(modelCatalog);await p;assert.equal(h.node('#modal-content').innerHTML,before);
  const save=h.run("savePreference('answer_style','review')");h.run("state.user={id:3,answer_style:'basic',ai_model:'gpt-6.2-astra'}");h.requests[2].resolve({answer_style:'review',ai_model:'gpt-6.1-sol'});await save;
  assert.equal(h.run('state.user.id'),3);assert.equal(h.run('state.user.answer_style'),'basic');assert.equal(h.run('state.user.ai_model'),'gpt-6.2-astra');
});

test('generation prevents changing either preference',async()=>{
  const h=harness();h.run("state.user={id:1,answer_style:'concise',ai_model:'gpt-6.2-astra'};state.busy=true");
  await h.dispatch('change',{target:{id:'style-select',value:'review'}});await h.dispatch('change',{target:{id:'ai-model-select',value:'gpt-6.1-sol'}});
  assert.equal(h.requests.length,0);assert.equal(h.run('state.user.answer_style'),'concise');assert.equal(h.run('state.user.ai_model'),'gpt-6.2-astra');assert.match(h.node('#toast').textContent,/当前回答完成/);
});

test('reopening settings waits for a pending save instead of retaining a stale model panel',async()=>{
  const h=harness();h.run("state.user={id:1,answer_style:'basic',ai_model:'gpt-6.2-astra'}");
  await openAiPanel(h,aiConfiguration,alternateFixture);
  const saving=h.run("savePreference('ai_model','gpt-6.1-sol')");
  h.node('#modal').close();
  await h.run('openAiInfo()');
  assert.equal(h.requests.length,3);assert.equal(h.node('#modal').open,false);
  assert.match(h.node('#toast').textContent,/等待设置保存完成/);
  h.requests[2].resolve({answer_style:'basic',ai_model:'gpt-6.1-sol'});await saving;
  const reopened=h.run('openAiInfo()');
  h.requests[3].resolve({...aiConfiguration,model:'gpt-6.1-sol'});await Promise.resolve();
  h.requests[4].resolve({...alternateFixture,selected_model:'gpt-6.1-sol'});await reopened;
  assert.equal(h.node('#modal').open,true);assert.match(h.node('#modal-content').innerHTML,/value="gpt-6.1-sol" selected/);
  assert.doesNotMatch(h.node('#modal-content').innerHTML,/正在保存设置/);
});

const materialWithOriginal=(extension='pdf',extra={})=>({id:7,filename:'提取文字.txt',display_name:`数据库课件.${extension}`,size:1024,total:1,page:1,chunks:[{location:'第 1 页',content:'数据库概念'}],task:{status:'success',mode:'local',parameters:{builtin:true},summaries:[]},original_file:{filename:`数据库课件.${extension}`,size:2097152,available:true,download_url:'/api/v1/materials/7/original',preview_url:extension==='pdf'?'/api/v1/materials/7/original?inline=true':null},text_file_url:'/api/v1/materials/7/file',attachment_only:false,...extra});
test('course materials keep original PDF and extracted text as separate file actions',async()=>{
  const h=harness();h.run("beginView('materials')");const loading=h.run('loadMaterials()');
  h.requests[0].resolve({items:[materialWithOriginal()],total:1});await loading;
  const html=h.node('#materials-list').innerHTML;
  assert.match(html,/数据库课件\.pdf/);assert.match(html,/PDF 原始附件 · 2\.0 MB/);
  assert.match(html,/href="\/api\/v1\/materials\/7\/original\?inline=true" target="_blank" rel="noopener noreferrer">打开 PDF/);
  assert.match(html,/href="\/api\/v1\/materials\/7\/original" download>下载原始附件/);
  assert.match(html,/href="\/api\/v1\/materials\/7\/file" download>下载文字提取版/);
});
test('course materials open available original formats in a new tab',()=>{
  const h=harness();
  for(const extension of ['ppt','pptx','doc','docx','txt','md','csv','xlsx']){
    const material=materialWithOriginal(extension,{preview_url:'/api/v1/materials/7/preview'});
    const html=h.run(`materialFileActions(${JSON.stringify(material)})`);
    assert.match(html,/href="\/api\/v1\/materials\/7\/preview" target="_blank" rel="noopener noreferrer">打开 /);
    assert.ok(html.includes(`打开 ${extension.toUpperCase()} ↗`));
    assert.match(html,/下载原始附件/);
  }
  const image=materialWithOriginal('png');
  image.original_file.preview_url='/api/v1/materials/7/original?inline=true';
  assert.match(h.run(`materialFileActions(${JSON.stringify(image)})`),/original\?inline=true" target="_blank" rel="noopener noreferrer">打开 PNG/);
  const ppt=materialWithOriginal('ppt',{preview_url:'/api/v1/materials/7/preview'});
  for(const original_file of [null,{filename:'lost.pptx',available:false,download_url:'/api/v1/materials/7/original'}]){
    const html=h.run(`materialFileActions(${JSON.stringify({...ppt,original_file})})`);
    assert.match(html,/原始附件.*(?:未提供|暂不可用)/);assert.match(html,/下载文字提取版/);assert.doesNotMatch(html,/下载原始附件|打开 PPT/);
  }
  const legacy=h.run("materialFileActions({id:2,filename:'内置资料.txt',preview_url:'/api/v1/materials/2/preview',task:{parameters:{builtin:true}}})");
  assert.match(legacy,/下载文字提取版/);assert.doesNotMatch(legacy,/下载原始附件|打开 TXT/);
});
test('attachment links reject executable, external and cross-material URLs and escape filenames',async()=>{
  const h=harness();
  for(const url of ['javascript:alert(1)','https://example.com/file.pdf','//example.com/file.pdf','/api/v1/materials/8/original','/api/v1/materials/8/preview','/api/v1/materials/7/original/../file','/api/v1/materials/7/original?inline=true" onclick="alert(1)']){
    assert.equal(h.run(`materialFileUrl(${JSON.stringify(url)},7)`),'');
    const bad=materialWithOriginal('pdf',{original_file:{filename:'test.pdf',available:true,download_url:url,preview_url:url},preview_url:url,text_file_url:url});
    const html=h.run(`materialFileActions(${JSON.stringify(bad)})`);assert.doesNotMatch(html,/href=|onclick=|javascript:/);
  }
  h.run("beginView('materials')");const loading=h.run('loadMaterials()');
  h.requests[0].resolve({items:[materialWithOriginal('pdf',{display_name:'<img src=x onerror="alert(1)">.pdf'})],total:1});await loading;
  assert.match(h.node('#materials-list').innerHTML,/&lt;img src=x onerror=&quot;alert\(1\)&quot;&gt;\.pdf/);assert.doesNotMatch(h.node('#materials-list').innerHTML,/<img/);
});
test('attachment-only material detail explains zero text coverage and preserves download and warnings',async()=>{
  const h=harness(),loading=h.run('materialDetail(7)');
  h.requests[0].resolve(materialWithOriginal('pdf',{attachment_only:true,total:0,chunks:[],text_file_url:null,extraction_warnings:['公式需结合原件核对 <script>']}));await loading;
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/仅附件/);assert.match(html,/未提取文字/);assert.match(html,/下载原始附件/);
  assert.match(html,/公式需结合原件核对 &lt;script&gt;/);assert.doesNotMatch(html,/本地文字已收录|0 个.*片段|下载文字提取版|<script>/);
});
test('parsed material detail keeps source paging and ignores late detail requests after navigation',async()=>{
  const h=harness(),loading=h.run('materialDetail(7,2)');
  h.requests[0].resolve(materialWithOriginal('docx',{total:45,page:2,chunks:[{location:'第 <2> 页',content:'SELECT <html>'}]}));await loading;
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/45 个文字提取片段 · 第 2 页/);assert.match(html,/data-page="1"/);assert.match(html,/data-page="3"/);assert.match(html,/第 &lt;2&gt; 页/);assert.match(html,/SELECT &lt;html&gt;/);
  const late=h.run('materialDetail(7)');h.run("beginView('history')");const before=h.node('#modal-content').innerHTML;
  h.requests[1].resolve(materialWithOriginal());await late;assert.equal(h.node('#modal-content').innerHTML,before);
});
test('material upload stays open and a renamed preset remains in its category',async()=>{
  const h=harness(),preset=materialWithOriginal('pdf',{display_name:'课堂 & 笔记.pdf'});
  preset.original_file.filename='第 1 章.pdf';
  preset.category='slides';
  h.run("beginView('materials');state.materialTab='slides'");
  const loading=h.run("renderStudyView('materials')");
  const workspace=h.node('#workspace').innerHTML;
  assert.match(workspace,/<section class="material-upload"/);
  assert.doesNotMatch(workspace,/<details class="material-upload"/);
  assert.match(workspace,/name="file"[^>]+\bmultiple\b/);
  assert.match(workspace,/文件名（可选）<input type="text" name="display_name" maxlength="255">/);
  h.requests[0].resolve({items:[preset],total:1});await loading;
  assert.match(h.node('#materials-list').innerHTML,/查看文字<\/button>\s*<button class="btn quiet" data-action="material-rename" data-id="7">更名/);
  await h.dispatch('click',{target:{closest:()=>({dataset:{action:'material-rename',id:'7'}})}});
  assert.match(h.node('#modal-content').innerHTML,/value="课堂 &amp; 笔记\.pdf"/);

  const button={disabled:false},form={id:'material-rename-form',dataset:{id:'7'},elements:{display_name:{value:'  期中复习  '}},querySelector:()=>button};
  const saving=h.dispatch('submit',{target:form,preventDefault(){}});
  assert.equal(h.requests[1].url,'/materials/7');
  assert.equal(h.requests[1].options.method,'PATCH');
  assert.deepEqual(JSON.parse(h.requests[1].options.body),{display_name:'期中复习'});
  h.requests[1].resolve({});await Promise.resolve();await Promise.resolve();
  h.requests[2].resolve({items:[{...preset,display_name:'期中复习.pdf'}],total:1});await saving;

  assert.match(h.node('#materials-list').innerHTML,/<h3>期中复习\.pdf<\/h3>/);
  assert.equal(h.node('#modal').open,false);
  assert.equal(h.node('#toast').textContent,'资料已更名');
});
test('material deletion asks for confirmation and refreshes the active category',async()=>{
  const h=harness(),item=materialWithOriginal('pdf',{display_name:'课件 & 笔记.pdf'});
  h.run("beginView('materials');state.materialTab='all'");
  const loading=h.run('loadMaterials()');
  h.requests[0].resolve({items:[item],total:1});await loading;
  const card=h.node('#materials-list').innerHTML;
  assert.match(card,/data-action="material-delete" data-id="7"/);
  assert.doesNotMatch(card,/本地文字已收录/);
  const click=action=>h.dispatch('click',{target:{closest:()=>({dataset:{action,id:'7'}})}});
  await click('material-delete');
  assert.match(h.node('#modal-content').innerHTML,/课件 &amp; 笔记\.pdf/);
  assert.match(h.node('#modal-content').innerHTML,/取消/);
  await click('close-modal');
  assert.equal(h.requests.length,1);
  await click('material-delete');
  const removing=click('confirm-material-delete');
  assert.equal(h.requests[1].url,'/materials/7');
  assert.equal(h.requests[1].options.method,'DELETE');
  h.requests[1].resolve(null);await new Promise(resolve=>setImmediate(resolve));
  h.requests[2].resolve({items:[],total:0});await removing;
  assert.equal(h.node('#modal').open,false);
  assert.match(h.node('#materials-list').innerHTML,/该分类下还没有资料/);
  assert.equal(h.node('#toast').textContent,'资料已删除');
});
function materialUploadForm(files, options={}){
  const nodes=new Map();
  const get=selector=>{if(!nodes.has(selector))nodes.set(selector,{});return nodes.get(selector);};
  const form={id:'material-form',dataset:{},elements:{
    attachment_only:{value:String(options.attachmentOnly??false)},file:{files},
    category:{value:options.category||'auto'},display_name:{value:''}},querySelector:get};
  return {form,get};
}
const materialTick=()=>new Promise(resolve=>setImmediate(resolve));
async function chooseMaterialFiles(h, form){
  h.run('FormData=class extends Map{}');
  await h.dispatch('change',{target:{name:'file',form,files:form.elements.file.files}});
}
const submitMaterialForm=(h,form)=>h.dispatch('submit',{target:form,preventDefault(){}});
test('mixed material uploads run up to three at a time and retry only failed files',async()=>{
  const h=harness();
  h.run("beginView('materials')");
  const {form,get}=materialUploadForm([
    {name:'IS-LM讲义.pdf',size:1024},{name:'练习 <1>.csv',size:1024},
    {name:'教材.pdf',size:310*1024*1024},{name:'课堂笔记.txt',size:1024}
  ]);
  await chooseMaterialFiles(h,form);
  assert.equal(get('[data-material-name]').hidden,true);
  assert.match(get('[data-material-files]').innerHTML,/练习 &lt;1&gt;\.csv/);
  const saving=submitMaterialForm(h,form);
  assert.equal(h.requests.length,3);
  assert.equal(get('[type=submit]').disabled,true);
  assert.deepEqual(h.requests.map(r=>r.options.body.get('attachment_only')),['false','true','true']);
  assert.ok(h.requests.every(r=>r.url==='/courses/1/materials'&&r.options.body.get('category')==='auto'));
  h.requests[0].resolve({attachment_only:false});
  await materialTick();
  assert.equal(h.requests.length,4);
  h.requests[1].reject(new Error('<连接失败>'));
  h.requests[2].resolve({attachment_only:true});
  h.requests[3].resolve({attachment_only:false});
  await materialTick();
  assert.equal(h.requests[4].url,'/courses/1/materials?page=1');
  h.requests[4].resolve({items:[],total:0});
  await saving;
  assert.match(get('[data-material-files]').innerHTML,/&lt;连接失败&gt;/);
  assert.match(get('[data-material-progress]').textContent,/已上传 3 · 失败 1/);
  const retried=submitMaterialForm(h,form);
  assert.equal(h.requests[5].options.body.get('file').name,'练习 <1>.csv');
  h.requests[5].resolve({attachment_only:true});
  await materialTick();
  h.requests[6].resolve({items:[],total:0});
  await retried;
  assert.equal(get('[type=submit]').disabled,true);
  assert.match(get('[data-material-progress]').textContent,/已上传 4/);
});
test('single upload keeps custom naming and manual classification on navigation',async()=>{
  const h=harness(),{form,get}=materialUploadForm([{name:'讲义.pdf',size:200*1024*1024}],{attachmentOnly:true,category:'textbook'});
  h.run("beginView('materials')");
  await chooseMaterialFiles(h,form);
  assert.equal(get('[data-material-name]').hidden,false);
  form.elements.display_name.value='复习讲义';
  await h.dispatch('change',{target:{name:'attachment_only',form}});
  assert.match(get('[data-material-help]').textContent,/1 GB.*参考文件名/);
  const saving=submitMaterialForm(h,form);
  assert.equal(h.requests[0].options.body.get('display_name'),'复习讲义');
  assert.equal(h.requests[0].options.body.get('category'),'textbook');
  h.run("state.course={id:2};beginView('history')");
  h.requests[0].resolve({attachment_only:true});
  await saving;
  assert.equal(h.requests.length,1);
});
test('batch reports oversized and unsupported files without sending requests',async()=>{
  const h=harness(),{form,get}=materialUploadForm([{name:'教材.pdf',size:1024**3+1},{name:'readme.exe',size:2}]);
  h.run("beginView('materials')");
  await chooseMaterialFiles(h,form);
  await submitMaterialForm(h,form);
  assert.equal(h.requests.length,0);
  assert.match(get('[data-material-files]').innerHTML,/超过 1 GB/);
  assert.match(get('[data-material-files]').innerHTML,/暂不支持此文件格式/);
});
test('course material category can move to other regardless of the filename',async()=>{
  const h=harness(),item=materialWithOriginal('pdf',{filename:'第 1 章.pdf',category:'slides'});
  h.run("beginView('materials');state.materialTab='slides'");
  const loading=h.run('loadMaterials()');
  h.requests[0].resolve({items:[item],total:1});
  await loading;
  await h.dispatch('click',{target:{closest:()=>({dataset:{action:'material-category',id:'7'}})}});
  assert.match(h.node('#modal-content').innerHTML,/option value="slides" selected/);
  const button={disabled:false},form={id:'material-category-form',dataset:{id:'7'},elements:{category:{value:'other'}},querySelector:()=>button};
  const saving=submitMaterialForm(h,form);
  assert.equal(h.requests[1].url,'/materials/7/category');
  assert.equal(h.requests[1].options.method,'PATCH');
  assert.deepEqual(JSON.parse(h.requests[1].options.body),{category:'other'});
  h.requests[1].resolve({...item,category:'other'});
  await materialTick();
  h.requests[2].resolve({items:[{...item,category:'other'}],total:1});
  await saving;
  assert.match(h.node('#materials-list').innerHTML,/该分类下还没有资料/);
  h.run("state.materialTab='other';renderMaterials()");
  assert.match(h.node('#materials-list').innerHTML,/其他 · PDF/);
});

const diagramMessage=(extra={})=>({id:42,conversation_id:8,role:'assistant',status:'success',content:'**学生选课示例**',knowledge_points:[],diagram:{kind:'chen_er',title:'学生与课程',svg_url:'/api/v1/messages/42/diagram.svg',download_url:'/api/v1/messages/42/diagram.svg?download=true'},...extra});
const economicsMessage=()=>diagramMessage({content:'**产品市场与货币市场的共同均衡**',diagram:{
  ...diagramMessage().diagram,kind:'economics',title:'蒙代尔–弗莱明模型'
}});
test('successful assistant diagrams display a real image with SVG and PNG exports while old and user messages stay text',()=>{
  const h=harness(),html=h.run(`messageHTML(${JSON.stringify(diagramMessage())})`);
  assert.match(html,/<strong>学生选课示例<\/strong>/);assert.match(html,/<img class="chen-diagram-image" src="\/api\/v1\/messages\/42\/diagram\.svg"/);
  assert.match(html,/矩形：实体 · 菱形：联系 · 椭圆：属性/);assert.match(html,/data-action="view-diagram" data-id="42"/);
  assert.match(html,/href="\/api\/v1\/messages\/42\/diagram\.svg\?download=true" download>下载 SVG/);assert.match(html,/data-action="download-diagram-png"/);
  for(const extra of [{role:'user'},{status:'failed'},{diagram:null}])assert.doesNotMatch(h.run(`messageHTML(${JSON.stringify(diagramMessage(extra))})`),/chen-diagram-image|下载 PNG/);
});
test('economics charts use the shared image and export panel with their own labels',()=>{
  const h=harness(),html=h.run(`messageHTML(${JSON.stringify(economicsMessage())})`);
  assert.match(html,/<strong>蒙代尔–弗莱明模型<\/strong><span>经济模型图<\/span>/);
  assert.match(html,/<img class="chen-diagram-image" src="\/api\/v1\/messages\/42\/diagram\.svg" alt="蒙代尔–弗莱明模型"/);
  assert.match(html,/data-action="download-diagram-png"[^>]+data-kind="economics"/);
  assert.doesNotMatch(html,/陈氏 ER 图|菱形|复制代码/);
});
test('coordinate and concept diagrams in custom courses render, enlarge and export as images',async()=>{
  for(const [kind,title,label,course] of [
    ['coordinate_plot','速度–时间图','坐标图','大学物理'],
    ['concept_graph','人物关系','关系图','中国文学'],
  ]){
    const h=harness(),message=diagramMessage({content:'示意图如下。',diagram:{...diagramMessage().diagram,kind,title}});
    h.run(`state.course={id:2,name:${JSON.stringify(course)}}`);
    const html=h.run(`messageHTML(${JSON.stringify(message)})`);
    assert.ok(html.includes(`<strong>${title}</strong><span>${label}</span>`));
    assert.ok(html.includes(`<img class="chen-diagram-image" src="/api/v1/messages/42/diagram.svg" alt="${title}"`));
    assert.match(html,/data-action="view-diagram" data-id="42"/);
    assert.match(html,/href="\/api\/v1\/messages\/42\/diagram\.svg\?download=true" download>下载 SVG/);
    assert.ok(html.includes(`data-kind="${kind}"`));
    assert.doesNotMatch(html,/陈氏 ER 图|经济模型图|矩形：实体/);
    const opening=h.run('openMessageDiagram(42)');
    h.requests[0].resolve(message);
    await opening;
    assert.match(h.node('#modal-content').innerHTML,/chen-diagram-expanded/);
    mockDiagramPNG(h);
    await h.run(`downloadDiagramPNG(42,'/api/v1/messages/42/diagram.svg',{dataset:{kind:${JSON.stringify(kind)}}})`);
    assert.equal(h.run('diagramSaved[0].name'),`${label}-42.png`);
  }
});
test('diagram cards reject external and cross-message addresses and escape model labels',()=>{
  const h=harness();
  for(const url of ['javascript:alert(1)','data:image/svg+xml,<svg/>','https://example.com/image.svg','//example.com/x','/api/v1/messages/43/diagram.svg','/api/v1/messages/42/diagram.svg?x=1','/api/v1/messages/42/diagram.svg/../file']){
    assert.equal(h.run(`diagramUrl(${JSON.stringify(url)},42)`),'');
    const diagram={...diagramMessage().diagram,svg_url:url};assert.equal(h.run(`diagramHTML(${JSON.stringify(diagramMessage({diagram}))})`),'');
  }
  const diagram={...diagramMessage().diagram,title:'<script>alert("x")</script>'};
  const html=h.run(`diagramHTML(${JSON.stringify(diagramMessage({diagram}))})`);
  assert.match(html,/&lt;script&gt;alert\(&quot;x&quot;\)&lt;\/script&gt;/);assert.doesNotMatch(html,/<script>|onerror=/);
  assert.equal(h.run("diagramUrl('/api/v1/messages/42/diagram.svg',-1)"),'');
});
test('history picker folds chapters and preserves cross-chapter checkbox selections',()=>{
  const h=harness();
  h.run("state.points=[{id:1,name:'数据',chapter:'第1章 绪论',catalog_number:1,description:'基础 · 概述'},{id:2,name:'数据类型',chapter:'SQL',history_count:2}]");
  const form=h.run('historyFilters()');
  assert.match(form,/<label for="history-keyword">关键词（问答正文）[\s\S]*<label>开始时间[\s\S]*<label>结束时间[\s\S]*<legend>知识点/);
  assert.match(form,/<input id="history-keyword" name="keyword" type="search"/);
  assert.doesNotMatch(form,/<select name="sort">/);
  assert.match(form,/<select name="role"><option value="">全部问答<\/option><option value="user">仅提问<\/option><option value="assistant">仅回答<\/option>/);
  assert.match(form,/class="topic-picker"/);
  assert.match(form,/aria-label="搜索知识点"/);
  assert.doesNotMatch(form,/筛选维度|不选即不限|时间（|<details[^>]* open/);
  const html=h.run("historyPointChapters(state.points,new Set(['1','2']),new Set(['SQL']))");
  assert.equal((html.match(/type="checkbox" name="knowledge_point_ids" value="\d+" checked>/g)||[]).length,2);
  assert.equal((html.match(/已选 1 \/ 1/g)||[]).length,2);
  assert.match(html,/data-chapter="SQL" open>/);
  assert.match(html,/<div role="group" aria-label="概述">/);
});
test('history uses closed minute boundaries and the last week shortcut follows Beijing time',()=>{
  const h=harness();
  h.run('FormData=class {constructor(form){return form.fields;}}');
  const query=h.run(`filterParams({id:'history-form',fields:[['start','2026-11-08T23:59'],['end','2026-11-08T23:59'],['knowledge_point_ids','1'],['knowledge_point_ids','2']]}).toString()`);
  const params=new URLSearchParams(query);
  assert.equal(params.get('start_time'),'2026-11-08T23:59:00+08:00');
  assert.equal(params.get('end_time'),'2026-11-08T23:59:59.999999+08:00');
  assert.deepEqual(params.getAll('knowledge_point_ids'),['1','2']);
  const other=h.run("filterParams({id:'quiz-form',fields:[['end','2026-11-08T23:59']]}).get('end_time')");
  assert.equal(other,'2026-11-09T00:00:00+08:00');
  assert.deepEqual(JSON.parse(h.run("JSON.stringify(lastWeekInputs(new Date('2026-11-08T16:00:00Z')))")),{start:'2026-11-02T00:00',end:'2026-11-08T23:59'});
});
test('history sorting and pagination keep the applied keyword and filters',async()=>{
  const h=harness();
  h.run("beginView('history');FormData=class{constructor(form){return form.fields;}}");
  const form=h.node('#history-form');
  Object.assign(form,{id:'history-form',fields:[['keyword','  SQL 50%_  '],['role','assistant']],querySelector(){return null;}});
  const submit=h.dispatch('submit',{target:form,preventDefault(){}});
  const query=new URLSearchParams(h.requests[0].url.split('?')[1]);
  assert.equal(query.get('keyword'),'SQL 50%_');
  assert.equal(query.get('sort'),'recent');
  assert.equal(query.get('role'),'assistant');
  assert.equal(query.get('page'),'1');
  const result={items:[diagramMessage()],total:21,sort:'recent',filters:{keyword:query.get('keyword'),role:query.get('role')}};
  h.requests[0].resolve(result);
  h.requests[1].resolve([]);
  await submit;
  assert.match(h.node('#history-summary').textContent,/正文关键词：SQL 50%_ · [^<]+ · 仅回答/);

  form.fields=[['keyword','尚未提交的关键词'],['role','user']];
  const nextPage=h.dispatch('click',{target:{closest:()=>({dataset:{action:'page',page:'2'}})}});
  const nextQuery=new URLSearchParams(h.requests[2].url.split('?')[1]);
  assert.equal(nextQuery.get('keyword'),query.get('keyword'));
  assert.equal(nextQuery.get('sort'),query.get('sort'));
  assert.equal(nextQuery.get('role'),query.get('role'));
  assert.equal(nextQuery.get('page'),'2');
  h.requests[2].resolve(result);
  h.requests[3].resolve([]);
  await nextPage;

  const reorder=h.dispatch('change',{target:{id:'history-sort',value:'oldest'}});
  const oldestQuery=new URLSearchParams(h.requests[4].url.split('?')[1]);
  assert.equal(oldestQuery.get('keyword'),query.get('keyword'));
  assert.equal(oldestQuery.get('role'),query.get('role'));
  assert.equal(oldestQuery.get('sort'),'oldest');
  assert.equal(oldestQuery.get('page'),'1');
  h.requests[4].resolve({...result,sort:'oldest'});
  h.requests[5].resolve([]);
  await reorder;

  const nextSortedPage=h.dispatch('click',{target:{closest:()=>({dataset:{action:'page',page:'2'}})}});
  oldestQuery.set('page','2');
  assert.equal(h.requests[6].url,'/history?'+oldestQuery);
  h.requests[6].resolve({...result,sort:'oldest'});
  h.requests[7].resolve([]);
  await nextSortedPage;
});
test('returning from an original message restores the course search form and result page',async()=>{
  const h=harness(),result={items:[diagramMessage()],total:44,page_size:20,filters:{keyword:'SQL & 表',role:'assistant',knowledge_point_ids:[2]}};
  h.run(`beginView('history');state.points=[{id:2,name:'数据类型',chapter:'SQL'}];
    state.historySearches.set('1:1',new URLSearchParams([
      ['page','2'],['keyword','SQL & 表'],['role','assistant'],['sort','oldest'],['end_time','2026-11-08T23:59:59.999999+08:00'],['knowledge_point_ids','2']
    ]).toString());`);
  h.node('#message-42').scrollIntoView=()=>{};
  const open=h.dispatch('click',{target:{closest:()=>({dataset:{action:'open-conversation',id:'8',messageId:'42'}})}});
  assert.equal(h.requests[0].url,'/conversations/8/messages?page=1&anchor_id=42');
  h.requests[0].resolve({items:[diagramMessage()],total:1,page:1});
  await open;
  assert.match(h.node('#workspace').innerHTML,/返回检索结果/);
  const back=h.dispatch('click',{target:{closest:()=>({dataset:{action:'return-history'}})}});
  const restored=new URLSearchParams(h.requests[1].url.split('?')[1]);
  assert.equal(restored.get('page'),'2');
  assert.equal(restored.get('keyword'),'SQL & 表');
  assert.equal(restored.get('end_time'),'2026-11-08T23:59:59.999999+08:00');
  assert.equal(restored.get('role'),'assistant');
  assert.equal(restored.get('sort'),'oldest');
  assert.deepEqual(restored.getAll('knowledge_point_ids'),['2']);
  assert.match(h.node('#workspace').innerHTML,/value="SQL &amp; 表"/);
  assert.match(h.node('#workspace').innerHTML,/type="datetime-local" value="2026-11-08T23:59" data-filled/);
  assert.match(h.node('#workspace').innerHTML,/value="2" checked/);
  assert.match(h.node('#workspace').innerHTML,/<select id="history-sort" aria-label="按时间排序">\s*<option value="recent">从近到远<\/option>\s*<option value="oldest" selected>从远到近<\/option>/);
  assert.doesNotMatch(h.node('#workspace').innerHTML,/北京时间/);
  h.requests[1].resolve(result);
  h.requests[2].resolve([{id:2,name:'数据类型',chapter:'SQL'}]);
  await back;
  assert.match(h.node('#history-results').innerHTML,/2 \/ 3 页/);

  h.run('state.course={id:27};state.points=[]');
  const other=h.run("navigate('history')");
  const otherParams=new URLSearchParams(h.requests[3].url.split('?')[1]);
  assert.equal(otherParams.get('page'),'1');
  assert.equal(otherParams.get('sort'),'recent');
  assert.equal(otherParams.get('keyword'),null);
  h.requests[3].resolve({items:[],total:0,filters:{}});
  h.requests[4].resolve([]);
  await other;
});
test('history errors stay in the results area and retry the same submitted conditions',async()=>{
  const h=harness();
  h.run("beginView('history');filterParams=()=>new URLSearchParams({keyword:'数据库索引'});");
  const first=h.run('loadHistory()');
  h.requests[0].reject(new Error('请求失败 <script>'));
  h.requests[1].resolve([]);
  await first;
  assert.match(h.node('#history-results').innerHTML,/请求失败 &lt;script&gt;/);
  assert.match(h.node('#history-results').innerHTML,/data-action="retry-history"/);
  h.run("filterParams=()=>new URLSearchParams({keyword:'尚未提交的词'});");
  const retry=h.dispatch('click',{target:{closest:()=>({dataset:{action:'retry-history'}})}});
  assert.equal(h.requests[2].url,h.requests[0].url);
  h.requests[2].resolve({items:[],total:0,filters:{keyword:'数据库索引'}});
  h.requests[3].resolve([]);
  await retry;
  assert.match(h.node('#history-summary').textContent,/正文关键词：数据库索引/);
});
test('the unified question library sends the active course to the server',async()=>{
  const h=harness();
  const raw=await h.run(`(async ()=>{
    beginView('banks');
    state.course={id:27};state.myQuestionFilters={source:'system'};
    const calls=[];globalThis.fetch=async url=>{calls.push(url);return {ok:true,json:async()=>({items:[],total:0,page_size:20})};};
    api=realAPI;await renderBanks();state.course={id:9};await renderBanks();return JSON.stringify(calls);
  })()`);
  const calls=JSON.parse(raw);
  assert.deepEqual(calls.map(url=>new URL(url,'http://localhost').searchParams.get('course_id')),['27','9']);
  assert.ok(calls.every(url=>new URL(url,'http://localhost').pathname==='/api/v1/my-questions'));
});
test('subjective attempt labels keep a partial score separate from objective correctness',()=>{
  const h=harness();
  assert.equal(h.run("practiceStatusLabel({is_correct:false,grading:{score:80}},'extended_answer')"),'已评分');
  assert.equal(h.run("practiceStatusLabel({is_correct:null,grading:{score:80}},'short_answer')"),'已评分');
  assert.equal(h.run("practiceStatusLabel({is_correct:false,grading:{score:0}},'multiple_choice')"),'错误');
  assert.equal(h.run("practiceStatusLabel({is_correct:null,grading:{feedback:'暂无评分'}},'short_answer')"),'未评分');
});
test('materials-based assessments omit history-only inputs even if they contain old values',async()=>{
  const h=harness();
  h.run('FormData=class{constructor(form){return form.fields;}}');
  const form=h.node('#quiz-form'),historyGroups=[{hidden:false,disabled:false},{hidden:false,disabled:false}];
  const fields=basis=>[['basis',basis],['count','3'],['difficulty','适中'],['question_type','single_choice'],['start','2026-11-08T22:10'],['end','2026-11-08T22:11'],['knowledge_point_ids','2'],['knowledge_point_ids','7']];
  Object.assign(form,{id:'quiz-form',fields:fields('materials'),elements:{basis:{name:'basis',value:'materials',form}},querySelectorAll:()=>historyGroups});
  await h.dispatch('change',{target:form.elements.basis});
  assert.ok(historyGroups.every(group=>group.hidden&&group.disabled));
  const payload=JSON.parse(h.run("JSON.stringify(quizPayload(document.querySelector('#quiz-form')))"));
  assert.deepEqual(payload,{basis:'materials',count:3,difficulty:'适中',question_type:'single_choice'});
  form.elements.basis.value='history';form.fields=fields('history');
  await h.dispatch('change',{target:form.elements.basis});
  assert.ok(historyGroups.every(group=>!group.hidden&&!group.disabled));
  const history=JSON.parse(h.run("JSON.stringify(quizPayload(document.querySelector('#quiz-form')))"));
  assert.equal(history.start_time,'2026-11-08T22:10:00+08:00');
  assert.equal(history.end_time,'2026-11-08T22:12:00+08:00');
  assert.deepEqual(history.knowledge_point_ids,[2,7]);
});
test('history escapes highlighted excerpts and keeps the original answer available',async()=>{
  const h=harness();h.run("beginView('history');filterParams=()=>new URLSearchParams({keyword:'3NF'});");
  const messages=[diagramMessage({content:'**用于回看的完整回答**',search_excerpt:[
    {text:'… <img src=x> ',match:false},{text:'第三范式<&>',match:true},{text:' 的条件…',match:false}
  ]})];
  const loading=h.run('loadHistory()');
  h.requests[0].resolve({items:messages,total:1,sort:'recent',filters:{keyword:'3NF'}});
  h.requests[1].resolve([]);
  await loading;
  const html=h.node('#history-results').innerHTML;
  assert.match(h.node('#history-count').innerHTML,/检索结果 <strong>1<\/strong>/);
  assert.match(html,/&lt;img src=x&gt; <mark>第三范式&lt;&amp;&gt;<\/mark> 的条件…/);
  assert.doesNotMatch(html,/<img src=x>/);
  assert.match(html,/<details class="history-full"><summary>展开全文<\/summary>[\s\S]*<strong>用于回看的完整回答<\/strong>/);
  assert.match(html,/chen-diagram-image/);
  assert.match(html,/data-action="open-conversation" data-id="8" data-message-id="42"/);
});
test('history results and cited-message modal preserve diagram images',async()=>{
  const h=harness();h.run("beginView('history');filterParams=()=>new URLSearchParams();");
  const loading=h.run('loadHistory()');h.requests[0].resolve({items:[economicsMessage()],total:1,filters:{}});h.requests[1].resolve([]);await loading;
  assert.match(h.node('#history-results').innerHTML,/chen-diagram-image/);assert.match(h.node('#history-results').innerHTML,/定位原消息/);
  const button={dataset:{action:'reference',id:'42'},disabled:false},opening=h.dispatch('click',{target:{closest:()=>button}});
  h.requests[2].resolve(economicsMessage());await opening;
  assert.match(h.node('#modal-content').innerHTML,/经济模型图/);assert.match(h.node('#modal-content').innerHTML,/打开原讨论/);
});
test('large diagram view uses the owned message and ignores a stale response',async()=>{
  const h=harness(),opening=h.run('openMessageDiagram(42)');assert.equal(h.requests[0].url,'/messages/42');h.requests[0].resolve(diagramMessage());await opening;
  assert.match(h.node('#modal-content').innerHTML,/chen-diagram-expanded/);assert.match(h.node('#modal-content').innerHTML,/可横向滚动查看完整图示/);
  assert.doesNotMatch(h.node('#modal-content').innerHTML,/data-action="view-diagram"/);
  const late=h.run('openMessageDiagram(42)');h.run("beginView('materials')");const before=h.node('#modal-content').innerHTML;h.requests[1].resolve(diagramMessage());await late;
  assert.equal(h.node('#modal-content').innerHTML,before);
});
test('diagram image failures show an explicit retry and a recovered image clears the fallback',async()=>{
  const h=harness(),error={hidden:true},image={hidden:false,matches:s=>s==='.chen-diagram-image',closest:()=>({querySelector:()=>error})};
  await h.dispatch('error',{target:image});assert.equal(image.hidden,true);assert.equal(error.hidden,false);
  await h.dispatch('load',{target:image});assert.equal(image.hidden,false);assert.equal(error.hidden,true);
  const figure={querySelector:s=>s==='.chen-diagram-image'?image:error};
  const button={dataset:{action:'retry-diagram',id:'42',url:'/api/v1/messages/42/diagram.svg'},disabled:false,closest:()=>figure};
  error.hidden=false;await h.dispatch('click',{target:{closest:()=>button}});
  assert.match(image.src,/^\/api\/v1\/messages\/42\/diagram\.svg\?reload=\d+$/);assert.equal(error.hidden,true);
});
function mockDiagramPNG(h,options={}){
  h.run(`
    diagramFetches=[];diagramReleased=[];diagramSaved=[];diagramCanvas={};
    fetch=async(url,options)=>{diagramFetches.push({url,options});return {ok:${options.ok!==false},status:${options.status||200},headers:{get:()=>${JSON.stringify(options.type||'image/svg+xml; charset=utf-8')}},blob:async()=>({svg:true})};};
    URL={createObjectURL:()=> 'blob:local-chen',revokeObjectURL:url=>diagramReleased.push(url)};
    Image=class{naturalWidth=1200;naturalHeight=600;set src(value){${options.imageFailure?'this.onerror()':'this.onload()'};}};
    document.createElement=tag=>{if(tag!=='canvas')throw new Error('Unexpected element');return Object.assign(diagramCanvas,{getContext:()=>({fillStyle:'',fillRect(...args){diagramCanvas.fill=args;},drawImage(...args){diagramCanvas.draw=args.slice(1);}}),toBlob:callback=>callback({png:true})});};
    saveDiagramBlob=(blob,name)=>diagramSaved.push({blob,name});
  `);
}
test('PNG export rasterizes only the authenticated owned SVG with a white background and releases resources',async()=>{
  const h=harness();mockDiagramPNG(h);h.run('pngButton={disabled:false}');
  await h.run("downloadDiagramPNG(42,'/api/v1/messages/42/diagram.svg',pngButton)");
  assert.equal(h.run('diagramFetches[0].url'),'/api/v1/messages/42/diagram.svg');assert.equal(h.run('diagramFetches[0].options.credentials'),'same-origin');
  assert.equal(h.run('diagramCanvas.width'),2400);assert.equal(h.run('diagramCanvas.height'),1200);assert.equal(h.run('diagramCanvas.fill.join()'),'0,0,2400,1200');
  assert.equal(h.run('diagramSaved[0].name'),'陈氏ER图-42.png');assert.equal(h.run('diagramReleased[0]'),'blob:local-chen');assert.equal(h.run('pngButton.disabled'),false);
  await h.run("pngButton.dataset={kind:'economics'};downloadDiagramPNG(42,'/api/v1/messages/42/diagram.svg',pngButton)");
  assert.equal(h.run('diagramSaved[1].name'),'经济模型图-42.png');
});
test('PNG failures leave the export button usable and never fetch untrusted URLs',async()=>{
  for(const options of [{ok:false,status:401},{type:'text/html'},{imageFailure:true}]){
    const h=harness();mockDiagramPNG(h,options);h.run('pngButton={disabled:false}');
    await assert.rejects(h.run("downloadDiagramPNG(42,'/api/v1/messages/42/diagram.svg',pngButton)"));assert.equal(h.run('pngButton.disabled'),false);assert.equal(h.run('diagramSaved.length'),0);
    if(options.imageFailure)assert.equal(h.run('diagramReleased[0]'),'blob:local-chen');
  }
  const h=harness();mockDiagramPNG(h);
  await assert.rejects(h.run("downloadDiagramPNG(42,'https://example.com/diagram.svg')"));assert.equal(h.run('diagramFetches.length'),0);
});

function recommendationSummary(extra={}){return {window_days:14,status:'ready',scored_question_count:5,ungraded_question_count:2,notice:'根据近14天作答安排复习。',scoring_rule:'每题最近一次作答；未评分题不计入正确率。',recommendations:[{topic_key:'er',topic:'陈氏 ER 图',question_count:5,correct_count:2,incorrect_count:3,yesterday:{question_count:5,correct_count:2,incorrect_count:3},accuracy:.4,confidence:'sufficient',category:'weakness',reason:'近14天答对2/5题；昨天5题中错3题，建议复习联系基数。',evidence:[{question_id:9,task_id:7,stem:'选修的成绩属于哪个对象？',answered_at:'2026-11-18T04:00:00Z',is_correct:false}]}],...extra};}
test('recommendation cards show real counts, yesterday evidence and honest limited-sample status',()=>{
  const h=harness(),summary=recommendationSummary();
  const html=h.run(`recommendationsHTML(${JSON.stringify(summary)})`);
  assert.match(html,/已评分 5 题 · 未评分 2 题/);assert.match(html,/正确率 40%/);
  assert.match(html,/昨日答错 3 \/ 5 题/);assert.match(html,/优先复习/);assert.doesNotMatch(html,/每题最近一次作答|建议复习联系基数/);
  assert.match(html,/data-topic-key="er"/);assert.match(html,/data-action="recommendation-evidence" data-id="7" data-question-id="9"/);
  const limited={...summary,recommendations:[{...summary.recommendations[0],question_count:1,correct_count:0,accuracy:0,confidence:'limited',category:'review',reason:'只有1道已评分题。'}]};
  const small=h.run(`recommendationsHTML(${JSON.stringify(limited)})`);
  assert.match(small,/样本较少/);assert.doesNotMatch(small,/优先复习/);
});
test('empty recommendation states never invent a topic or queue practice and escape all supplied text',()=>{
  const h=harness();
  for(const status of ['no_scored','no_weakness']){
    const html=h.run(`recommendationsHTML(${JSON.stringify(recommendationSummary({status,recommendations:[],notice:'暂无需要优先推荐的内容。'}))})`);
    assert.match(html,status==='no_scored'?/暂无已评分的单选题或判断题/:/暂无练习建议/);assert.doesNotMatch(html,/暂无需要优先推荐的内容|data-action="recommended-practice"|陈氏 ER 图/);
  }
  const summary=recommendationSummary({notice:'<img onerror="x">',scoring_rule:'<script>x</script>'});
  summary.recommendations[0].topic='<svg onload="x">';summary.recommendations[0].reason='<script>reason</script>';summary.recommendations[0].topic_key='x" onclick="bad';summary.recommendations[0].evidence[0].stem='<img src=x>';
  const html=h.run(`recommendationsHTML(${JSON.stringify(summary)})`);
  assert.doesNotMatch(html,/<img|<svg|<script|data-topic-key="x" onclick=/);assert.doesNotMatch(html,/reason/);assert.match(html,/&lt;svg onload=&quot;x&quot;&gt;/);assert.match(html,/&lt;img src=x&gt;/);assert.match(html,/&quot; onclick=&quot;/);
  assert.equal(h.requests.length,0);
});
test('recommendations are a read-only parallel load and failure leaves manual practice and records usable',async()=>{
  const h=harness();h.run("beginView('assessments')");const loading=h.run("renderStudyView('assessments')");
  assert.equal(h.requests.length,2);assert.match(h.requests[0].url,/\/assessments\?page=1$/);assert.match(h.requests[1].url,/\/recommendations$/);
  assert.ok(h.requests.every(request=>!request.options));assert.match(h.node('#workspace').innerHTML,/id="quiz-form"/);
  h.requests[0].resolve({items:[],total:0});h.requests[1].reject(new Error('读取失败 <script>'));await loading;
  assert.match(h.node('#practice-recommendations').innerHTML,/读取失败 &lt;script&gt;/);assert.match(h.node('#practice-recommendations').innerHTML,/重新读取建议/);
  assert.match(h.node('#assessment-list').innerHTML,/还没有考察记录/);assert.match(h.node('#workspace').innerHTML,/id="quiz-form"/);
});
test('late recommendations cannot replace another course or a newer recommendation request',async()=>{
  const h=harness();h.run("beginView('assessments')");const old=h.run('loadRecommendations()'),recent=h.run('loadRecommendations()');
  const [topic]=recommendationSummary().recommendations;
  h.requests[1].resolve(recommendationSummary({recommendations:[{...topic,topic:'最新主题'}]}));await recent;h.requests[0].resolve(recommendationSummary({recommendations:[{...topic,topic:'旧主题'}]}));await old;
  assert.match(h.node('#practice-recommendations').innerHTML,/最新主题/);assert.doesNotMatch(h.node('#practice-recommendations').innerHTML,/旧主题/);
  const moved=h.run('loadRecommendations()');h.run('state.course={id:2};beginView("assessments")');h.node('#practice-recommendations').innerHTML='第二门课程';h.requests[2].resolve(recommendationSummary());await moved;
  assert.equal(h.node('#practice-recommendations').innerHTML,'第二门课程');
});
test('recommended practice uses one stable request for retries, blocks duplicates and opens only the returned task',async()=>{
  const h=harness();h.run(`beginView('assessments');state.recommendationData=${JSON.stringify(recommendationSummary())};recommendButton={disabled:false};openedTasks=[];openAssessment=async id=>openedTasks.push(id)`);
  h.node('#recommendation-count').value='4';h.node('#recommendation-difficulty').value='基础';
  const first=h.run("startRecommendedAssessment('er',recommendButton)");await h.run("startRecommendedAssessment('er',recommendButton)");
  assert.equal(h.requests.length,1);assert.equal(h.run('recommendButton.disabled'),true);
  assert.equal(h.requests[0].url,'/courses/1/recommended-assessments');
  const payload=JSON.parse(h.requests[0].options.body);assert.equal(payload.count,4);assert.equal(payload.difficulty,'基础');assert.equal(payload.topic_key,'er');
  h.requests[0].reject(new Error('网络中断'));await assert.rejects(first);assert.equal(h.run('recommendButton.disabled'),false);
  const retry=h.run("startRecommendedAssessment('er',recommendButton)");assert.equal(JSON.parse(h.requests[1].options.body).request_id,payload.request_id);
  h.requests[1].resolve({id:22});await retry;assert.equal(h.run('openedTasks.join()'),'22');assert.equal(h.run('recommendButton.disabled'),false);
  const next=h.run("startRecommendedAssessment('er',recommendButton)");assert.notEqual(JSON.parse(h.requests[2].options.body).request_id,payload.request_id);h.requests[2].resolve({id:23});await next;
});
test('recommended practice validates settings and ignores completion after navigation',async()=>{
  const h=harness();h.run(`beginView('assessments');state.recommendationData=${JSON.stringify(recommendationSummary())};openedTasks=[];openAssessment=async id=>openedTasks.push(id)`);
  await assert.rejects(h.run("startRecommendedAssessment('not-current')"),/推荐内容已更新/);assert.equal(h.requests.length,0);
  h.node('#recommendation-count').value='99';await assert.rejects(h.run("startRecommendedAssessment('er')"),/1～10/);assert.equal(h.requests.length,0);
  h.node('#recommendation-count').value='5';const request=h.run("startRecommendedAssessment('er')");h.run("beginView('materials')");h.requests[0].resolve({id:44});await request;
  assert.equal(h.run('openedTasks.length'),0);assert.equal(h.run('state.recommendationPending'),null);
});
test('an old course pending recommendation cannot block practice in the new course',async()=>{
  const h=harness();h.run(`beginView('assessments');state.recommendationData=${JSON.stringify(recommendationSummary())};openedTasks=[];openAssessment=async id=>openedTasks.push(id)`);
  const old=h.run("startRecommendedAssessment('er')");
  h.run(`state.course={id:2};beginView('assessments');state.recommendationData=${JSON.stringify(recommendationSummary())}`);
  const current=h.run("startRecommendedAssessment('er')");
  assert.equal(h.requests.length,2);assert.equal(h.requests[1].url,'/courses/2/recommended-assessments');
  h.requests[0].resolve({id:11});await old;
  assert.notEqual(h.run('state.recommendationPending'),null);assert.equal(h.run('openedTasks.length'),0);
  h.requests[1].resolve({id:22});await current;
  assert.equal(h.run('openedTasks.join()'),'22');assert.equal(h.run('state.recommendationPending'),null);
});
test('recommendation evidence opens the exact attempted question and task details retain the original rationale',async()=>{
  const h=harness();const loading=h.run('openAssessment(7,0,9)');
  h.requests[0].resolve({task:{id:7,status:'success',mode:'openai',title:'ER复习',recommendation:recommendationSummary().recommendations[0]},items:[{id:8,stem:'第一题',question_type:'short_answer',knowledge_points:[],attempts:[]},{id:9,stem:'第二题',question_type:'short_answer',knowledge_points:[],attempts:[]}]});await loading;
  assert.equal(h.run('state.quizIndex'),1);assert.match(h.node('#workspace').innerHTML,/第二题/);assert.match(h.node('#workspace').innerHTML,/创建时的推荐依据/);assert.match(h.node('#workspace').innerHTML,/昨日答错 3 \/ 5 题/);
  const snapshot=h.run(`recommendationSnapshotHTML(${JSON.stringify({recommendation:{topic:'<img>',reason:'<script>',confidence:'limited'}})})`);
  assert.doesNotMatch(snapshot,/<img>|<script>/);assert.match(snapshot,/&lt;img&gt;/);assert.match(snapshot,/样本较少/);
});

test('question bank fills missing course topics automatically without a labeling button',async()=>{
  const h=harness();
  h.run("beginView('banks');state.health.ai_mode='openai';state.points=[{id:12,name:'外连接'}]");
  const page=h.run('renderBanks()');
  h.requests[0].resolve({items:[{id:21,source:'upload',question_type:'short_answer',stem:'外连接题',status:'unanswered',knowledge_points:[]}],total:1,page_size:20});
  await page;
  assert.doesNotMatch(h.node('#workspace').innerHTML,/AI 标注/);
  assert.equal(h.requests[1].url,'/my-questions/upload/21/knowledge-points');
  h.requests[1].resolve({knowledge_points:['外连接']});
  await h.run("questionTopicRequests.get('1/1/upload/21')");
  assert.equal(h.node('[data-bank-topics="upload-21"]').textContent,'外连接');
});

test('question export opens with all candidate questions selected and offers reversible bulk selection',()=>{
  const h=harness();
  h.run("questionExport={context:{kind:'library-all'},scope:viewScope(),candidates:[{source:'upload',id:11,question_type:'single_choice',stem:'第一题',knowledge_points:['范式']},{source:'system',id:12,question_type:'short_answer',stem:'第二题',knowledge_points:[]}],selected:new Set(['upload:11','system:12']),page:1,layout:'exercise',format:'pdf',busy:false};renderQuestionExport()");
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/已选 <strong>2<\/strong> \/ 2 题/);
  assert.match(html,/取消全选/);
  assert.match(html,/练习卷\＋答案解析/);
  h.run("questionExport.selected.clear();updateExportSelectionSummary()");
  assert.match(h.node('.question-export-selection-summary').innerHTML,/全选全部 2 题/);
});

test('question export Markdown layouts place answer keys after the question list',()=>{
  const h=harness();
  const markdown=h.run("questionExport={context:{kind:'library-all'},details:[{question_type:'single_choice',stem:'选择正确项',options:{A:'关系键',B:'普通属性'},answer:'A',explanation:'主键唯一标识元组。',knowledge_points:['主键']},{question_type:'short_answer',stem:'解释候选键',answer:'最小超键。',explanation:'同时满足唯一性和最小性。',knowledge_points:[]}],layout:'answer-key'};exportMarkdownDocument()");
  assert.match(markdown,/## 答案与解析/);
  assert.ok(markdown.indexOf('## 答案与解析')>markdown.indexOf('### 2. 简答题'));
  assert.match(markdown,/\*\*参考答案\*\*\n\nA/);
  assert.match(markdown,/- \*\*A\.\*\* 关系键/);
});

test('question export sends only selected questions and requests answers for solution layouts',async()=>{
  const h=harness();
  const page=h.run("questionExport={context:{kind:'library-all'},scope:viewScope(),candidates:[{source:'upload',id:11,question_type:'single_choice',stem:'选择题',options:{A:'正确'},knowledge_points:[]},{source:'system',id:12,question_type:'short_answer',stem:'简答题',knowledge_points:[]}],selected:new Set(['upload:11']),page:1,layout:'answer-key',format:'markdown',preview:false,busy:false};prepareQuestionExport()");
  assert.equal(h.requests[0].url,'/question-export');
  assert.deepEqual(JSON.parse(h.requests[0].options.body),{
    course_id:1,
    questions:[{source:'upload',id:11}],
    include_answers:true
  });
  h.requests[0].resolve({items:[{
    source:'upload',id:11,question_type:'single_choice',stem:'选择题',options:{A:'正确'},
    answer:'A',explanation:'理由',knowledge_points:[]
  }]});
  await page;
  assert.equal(h.run('questionExport.details.length'),1);
  assert.equal(h.run('questionExport.details[0].answer'),'A');
  assert.equal(h.run('questionExport.preview'),true);
});

test('printing includes every preview sheet in order from any current preview page',()=>{
  let printed;
  const h=harness({window:{addEventListener(){},print(){printed=h.run('document.body.job');}}});
  h.node('.question-export-print').remove=()=>{};
  const workspace=h.run(`
    questionExport = {
      destination:'print', paperPage:2, pdfOptions:{...defaultPdfOptions,paper:'a3'},
      pdfDocument:{pages:[[],[],[]]}
    };
    document.createElement=()=>({pages:[],append(page){this.pages.push(page);},remove(){}});
    document.body={append(job){this.job=job;}};
    pdfSheet=(data,index)=>index+1;
    printQuestionExport();
    renderPdfWorkspace()
  `);
  assert.match(workspace,/value="a3" selected>A3/);
  assert.doesNotMatch(workspace,/打印范围|奇数页|偶数页/);
  assert.equal(printed.className,'question-export-print print-a3-portrait');
  assert.equal([...printed.pages].join(','),'1,2,3');
});

test('filtered export loads matches across all pages and selects them by default',async()=>{
  const h=harness();
  h.run("state.myQuestionFilterCourse=1;state.myQuestionFilters='question_type=true_false&knowledge_point_id=4&knowledge_point_id=9'");
  const started=h.run("startQuestionExport('library-filtered')");
  const filter='/my-questions?question_type=true_false&knowledge_point_id=4&knowledge_point_id=9';
  assert.equal(h.requests[0].url,filter+'&page=1');
  h.requests[0].resolve({items:[{source:'upload',id:1,question_type:'true_false',stem:'甲'}],total:2,page_size:1});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(h.requests[1].url,filter+'&page=2');
  h.requests[1].resolve({items:[{source:'system',id:1,question_type:'true_false',stem:'乙'}],total:2,page_size:1});
  await started;
  assert.equal(h.run("Array.from(questionExport.selected).join(',')"),'upload:1,system:1');
});

test('AI settings group verified providers, switch status and explain text-only models',async()=>{
  const h=harness();
  h.run("state.user={id:1,ai_model:'gpt-6.2-astra'}");
  const catalog={models:[
    {...modelCatalog.models[0],provider:'OpenAI',mode:'openai'},
    {id:'deepseek-flash',label:'DeepSeek V4.1 Flash',provider:'DeepSeek',mode:'deepseek',supports_images:true},
    {id:'deepseek-v4-pro',label:'DeepSeek V4 Pro',provider:'DeepSeek',mode:'deepseek',supports_images:false}
  ]};
  await openAiPanel(h,{...aiConfiguration,status:'verified'},catalog);
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/<optgroup label="OpenAI">/);
  assert.match(html,/<optgroup label="DeepSeek">/);
  assert.match(html,/DeepSeek V4.1 Flash/);
  const saving=h.dispatch('change',{target:{id:'ai-model-select',value:'deepseek-v4-pro'}});
  assert.deepEqual(JSON.parse(h.requests.at(-1).options.body),{ai_model:'deepseek-v4-pro'});
  h.requests.at(-1).resolve({ai_model:'deepseek-v4-pro'});
  await saving;
  assert.equal(h.run('state.aiStatus.provider'),'DeepSeek');
  assert.equal(h.run('state.aiStatus.mode'),'deepseek');
  assert.equal(h.run('state.aiStatus.status'),'not_checked');
  assert.match(h.node('#modal-content').innerHTML,/仅支持文字/);
  assert.match(h.node('#modal-content').innerHTML,/data-action="ai-check"/);
});

test('a missing current key does not hide the other provider',async()=>{
  const h=harness();
  h.run("state.user={id:1,ai_model:'deepseek-flash'}");
  const opening=h.run('openAiInfo()');
  h.requests[0].resolve({...aiConfiguration,provider:'DeepSeek',model:'deepseek-flash',mode:'deepseek',
    status:'not_configured',key_configured:false,any_configured:true});
  await Promise.resolve();
  h.requests[1].resolve({...modelCatalog,notice:'部分模型暂不可用 <test>'});
  await opening;
  const html=h.node('#modal-content').innerHTML;
  assert.match(html,/GPT-6\.2 Astra/);
  assert.match(html,/部分模型暂不可用 &lt;test&gt;/);
  assert.doesNotMatch(html,/id="ai-model-select"[^>]* disabled|data-action="ai-check"/);
});
