const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

function harness(){
  const nodes=new Map(),requests=[],handlers={};
  function node(s){if(!nodes.has(s))nodes.set(s,{innerHTML:'',value:'',focus(){this.focused=true;},classList:{add(){},remove(){}},setAttribute(k,v){this[k]=v;}});return nodes.get(s);}
  const document={addEventListener(type,fn){(handlers[type]??=[]).push(fn);},querySelector:node};
  const c=vm.createContext({document,console,Intl,URLSearchParams,FormData,setTimeout(){return 1;},clearTimeout(){}});
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8'),c);
  c.requests=requests;
  vm.runInContext(`api=(url,options)=>new Promise((resolve,reject)=>requests.push({url,payload:JSON.parse(options.body),resolve,reject}));initialize=async()=>{state.initialized=true;};`,c);
  function form(values,register=true){
    c.formValues=values;vm.runInContext(`FormData=class{get(k){return formValues[k];}}`,c);
    const submit={disabled:false,innerHTML:''},error={innerHTML:''},buttons=[submit,{disabled:false}],inputs=[{value:values.password},{value:values.confirm_password||''}];
    return {id:register?'register-form':'login-form',submit,error,buttons,inputs,setAttribute(k,v){this[k]=v;},querySelector(s){return s==='button[type=submit]'?submit:error;},querySelectorAll(s){return s==='button'?buttons:inputs;}};
  }
  return {run:s=>vm.runInContext(s,c),node,requests,form,call:f=>{c.testForm=f;return vm.runInContext('submitAuth(testForm)',c);},dispatch:(type,e)=>Promise.all(handlers[type].map(fn=>fn(e)))};
}

test('registration screen exposes clear requirements and returns to login without passwords',()=>{
  const h=harness();h.run("renderLogin('register')");const html=h.node('#root').innerHTML;
  assert.match(html,/id="register-form"/);assert.match(html,/name="confirm_password"/);assert.match(html,/8–200 个字符/);assert.match(html,/字母不区分大小写/);
  assert.match(html,/autocomplete="new-password"/);assert.match(html,/role="group" aria-label="账号访问方式"/);
  assert.match(html,/<h2>创建账号<\/h2>/);assert.match(html,/type="submit">注册 /);
  h.node('#auth-login-name').value='alice';h.run("switchAuthMode('login')");
  assert.match(h.node('#root').innerHTML,/id="login-form"/);assert.doesNotMatch(h.node('#root').innerHTML,/confirm_password/);
  assert.match(h.node('#root').innerHTML,/value="alice"/);assert.match(h.node('#root').innerHTML,/autocomplete="current-password"/);
});
test('mismatched registration passwords show inline error without sending a request',async()=>{
  const h=harness(),f=h.form({login_name:'alice',password:'GoodPass123',confirm_password:'Different123'});await h.call(f);
  assert.equal(h.requests.length,0);assert.match(f.error.innerHTML,/两次密码不一致/);assert.equal(f.submit.disabled,false);
});
test('invalid names and weak passwords are rejected before creating an account',async()=>{
  for(const values of [{login_name:'1bad',password:'GoodPass123',confirm_password:'GoodPass123'},{login_name:'alice',password:'OnlyLetters',confirm_password:'OnlyLetters'}]){
    const h=harness(),f=h.form(values);await h.call(f);assert.equal(h.requests.length,0);assert.match(f.error.innerHTML,/账号需|密码需/);
  }
});
test('registration sends normalized username and exact password only and blocks duplicate submits',async()=>{
  const h=harness(),f=h.form({login_name:' Alice_7 ',password:' GoodPass123 ',confirm_password:' GoodPass123 '});const pending=h.call(f);
  assert.equal(h.requests.length,1);assert.equal(f.submit.disabled,true);assert.equal(f['aria-busy'],'true');
  assert.equal(h.requests[0].url,'/auth/register');assert.deepEqual(JSON.parse(JSON.stringify(h.requests[0].payload)),{login_name:'alice_7',password:' GoodPass123 '});
  await h.call(f);assert.equal(h.requests.length,1);
  h.requests[0].resolve({id:7,login_name:'alice_7',answer_style:'basic'});await pending;
  assert.equal(h.run('state.user.login_name'),'alice_7');assert.equal(h.run('state.initialized'),true);assert.ok(f.inputs.every(i=>i.value===''));assert.equal(f.submit.disabled,false);
});
test('duplicate-account server errors stay in form and are escaped',async()=>{
  const h=harness(),f=h.form({login_name:'alice',password:'GoodPass123',confirm_password:'GoodPass123'});const pending=h.call(f);
  h.requests[0].reject(new Error('该账号已被使用 <script>'));await pending;
  assert.match(f.error.innerHTML,/该账号已被使用 &lt;script&gt;/);assert.doesNotMatch(f.error.innerHTML,/<script>/);assert.equal(f.submit.disabled,false);assert.equal(h.run('state.user'),null);
});
test('password visibility toggles the requested field accessibly',()=>{
  const h=harness();h.node('#auth-password').type='password';
  h.run(`testButton={dataset:{target:'auth-password'},textContent:'',setAttribute(k,v){this[k]=v;}};toggleAuthPassword(testButton)`);
  assert.equal(h.node('#auth-password').type,'text');assert.equal(h.run("testButton['aria-label']"),'显示密码'.replace('显示','隐藏'));assert.equal(h.run("testButton['aria-pressed']"),'true');
  h.run('toggleAuthPassword(testButton)');assert.equal(h.node('#auth-password').type,'password');assert.equal(h.run("testButton['aria-pressed']"),'false');
});
