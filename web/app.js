const $ = id => document.getElementById(id)
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
let data, current, dirty=false, busy=false, timer
function say(message, hold=false){
  clearTimeout(timer)
  $('toast').textContent=message
  $('toast').hidden=false
  if(!hold) timer=setTimeout(()=>$('toast').hidden=true,4500)
}
async function api(path='', method='GET', body, binary=false){
  const headers={'X-Studio':'1'}
  if(body && !(body instanceof FormData)){
    headers['Content-Type']='application/json'
    body=JSON.stringify(body)
  }
  let r
  try{ r=await fetch('/api'+path,{method,headers,body}) }
  catch{ throw Error('连接失败，请检查工作台服务是否已启动') }
  if(!r.ok) throw Error((await r.json().catch(()=>({}))).detail||'请求失败，请重试')
  return binary?r.blob():r.json()
}
async function task(fn){
  if(busy)return
  busy=true
  document.querySelector('main').inert=true
  try{await fn()}catch(e){say(/[\u4e00-\u9fff]/.test(e.message)?e.message:'操作失败，请重试')}
  finally{busy=false;document.querySelector('main').inert=false}
}
const click=(id,fn)=>$(id).onclick=()=>task(fn)
function show(page){
  document.querySelectorAll('section').forEach(s=>s.hidden=s.id!==page)
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===(page==='editor'?'home':page)))
  window.scrollTo(0,0)
}
function projects(){
  $('stats').innerHTML=['项目总数','待制作','制作中','已完成'].map((s,i)=>
    `<div class="stat">${s}<strong>${data.projects.filter(p=>!i||p.status===s).length}</strong></div>`).join('')
  $('projects').innerHTML=data.projects.filter(p=>!$('filter').selectedIndex||p.status===$('filter').value).map(p=>
    `<article><p>${p.status}</p><h2>${esc(p.title)}</h2><p>${p.shots.length} 个镜头 · ${p.shots.reduce((n,s)=>n+s.duration,0).toFixed(1)} 秒</p><div class="row"><button class="light" data-open="${p.id}">打开项目 →</button><button class="danger" data-remove="project/${p.id}">删除</button></div></article>`).join('')||'<div class="empty"><span>▤</span>暂无对应项目，点击「新建项目」开始制作</div>'
}
async function go(page){
  if(dirty&&!confirm('离开将放弃未保存的编辑，继续吗？'))return
  data=await api()
  dirty=false
  projects()
  for(const id of ['ffmpeg','encoder'])$(id).value=data.settings[id]
  $('prompts').innerHTML=data.prompts.sort((a,b)=>a.category.localeCompare(b.category,'zh')).map(p=>
    `<article><header><h2>${esc(p.category)}</h2><button class="danger" data-remove="prompt/${p.id}">删除</button></header><p>${esc(p.content)}</p><button class="light" data-copy="${p.id}">复制提示词</button></article>`).join('')
  show(page)
}
function options(kinds,value){
  return '<option value="">未选择</option>'+data.assets.filter(a=>a.pid===current&&kinds.includes(a.kind)).map(a=>
    `<option value="${a.id}" ${value===a.id?'selected':''}>${esc(a.name)} · ${a.id.slice(0,4)}</option>`).join('')
}
function shot(s){
  return `<div class="shot">
  <label>编号<input type="number" min="1" value="${s.number}"></label>
  <label>画面描述<textarea>${esc(s.scene)}</textarea></label>
  <label>旁白字幕<textarea>${esc(s.narration)}</textarea></label>
  <label>时长（秒）<input type="number" min=".2" step=".1" value="${s.duration}"></label>
  <span></span><label>画面素材<select>${options(['图片','视频'],s.visual)}</select></label>
  <label>配音<select>${options(['配音'],s.voice)}</select></label><button class="danger" data-cut="1">移除</button></div>`
}
function openProject(p){
  current=p.id
  for(const id of ['title','status','script'])$(id).value=p[id]
  $('shots').innerHTML=p.shots.map(shot).join('')
  $('music').innerHTML=options(['音乐'],p.music)
  $('assets').innerHTML=data.assets.filter(a=>a.pid===current).map(a=>
    `<div class="row">${a.kind}<a href="/api/assets/${a.id}">${esc(a.name)} · ${a.id.slice(0,4)}</a><button class="danger" data-remove="asset/${a.id}">移除</button></div>`).join('')
  dirty=false
  show('editor')
}
function shots(){
  return [...document.querySelectorAll('.shot')].map(row=>{
    const [number,scene,narration,duration,visual,voice]=[...row.querySelectorAll('input,textarea,select')].map(e=>e.value)
    return {number,scene,narration,duration,visual,voice}
  })
}
async function save(){
  const p=await api('/projects/'+current,'PUT',{title:$('title').value,status:$('status').value,script:$('script').value,music:$('music').value,shots:shots()})
  dirty=false
  return p
}
$('editor').oninput=e=>{if(!['files','kind'].includes(e.target.id))dirty=true}
window.onbeforeunload=e=>{if(dirty||busy){e.preventDefault();e.returnValue=true}}
$('filter').onchange=projects
click('new',()=>document.querySelector('dialog').showModal())
click('cancel',()=>document.querySelector('dialog').close())
$('creation').onsubmit=e=>{
  e.preventDefault()
  document.querySelector('dialog').close()
  task(async()=>{
    openProject(await api('/projects','POST',{title:$('name').value}))
    $('name').value=''
  })
}
click('back',()=>go('home'))
click('add',()=>{
  $('shots').insertAdjacentHTML('beforeend',shot({number:Math.max(0,...shots().map(s=>+s.number))+1,scene:'',narration:'',duration:3}))
  dirty=true
})
click('save',async()=>{openProject(await save());say('项目已保存')})
click('upload',async()=>{
  if(!$('files').files.length)return say('请选择文件')
  const p=await save()
  say('正在导入…',true)
  try{
    for(const file of $('files').files){
      const body=new FormData()
      body.append('kind',$('kind').value)
      body.append('file',file)
      data.assets.unshift(await api('/projects/'+current+'/assets','POST',body))
    }
    say('导入成功')
  }finally{$('files').value='';openProject(p)}
})
for(const action of ['render','export'])click(action,async()=>{
  const p=await save()
  say('正在处理，请勿关闭页面…',true)
  const url=URL.createObjectURL(await api('/projects/'+current+'/'+action,'POST',null,true))
  const a=document.createElement('a')
  a.href=url
  a.download=p.title+(action==='render'?'.mp4':'.zip')
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),60000)
  say('已生成，正在下载')
})
click('configure',async()=>say((await api('/settings','PUT',{ffmpeg:$('ffmpeg').value,encoder:$('encoder').value})).message))
click('record',async()=>{
  await api('/prompts','POST',{category:$('category').value,content:$('content').value})
  $('content').value=''
  await go('library')
})
document.addEventListener('click',e=>{
  const {open,page,remove,cut,copy}=e.target.dataset
  if(page)task(()=>go(page))
  if(open)openProject(data.projects.find(p=>p.id===open))
  if(cut){e.target.closest('.shot').remove();dirty=true}
  if(copy)task(async()=>{await navigator.clipboard.writeText(data.prompts.find(p=>p.id===copy).content);say('已复制')})
  if(remove&&confirm('确认移除该记录？此操作无法撤销。'))task(async()=>{
    const p=remove.startsWith('asset')?await save():null
    await api('/'+remove,'DELETE')
    if(p){data=await api();openProject(p)}
    else await go(remove.startsWith('prompt')?'library':'home')
  })
})
task(()=>go('home'))
