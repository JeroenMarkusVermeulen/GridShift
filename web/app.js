const field=location.search.includes("field"), root=document.querySelector("#app")
let data={room:0,active:"",status:"idle",step:0,faults:0}, busy=false, offline=false, info="", update
const names={idle:"Klaar voor de start",live:"Herstel het net",won:"Het net is hersteld",lost:"Stroom uitgevallen"}
function markup(s){
 const live=s.status==="live", sequence=field?"ABCD":s.route||"ABCD"
 const help=field?"Luister naar de meldkamer en kies het genoemde station.":"Geef de monteur steeds het gele station door. Bij drie fouten valt het net uit."
 return `<header><b><i>ϟ</i> GridShift</b><nav><small class="${offline?'bad':''}">${offline?'OFFLINE • HERSTEL LOOPT':'● VERBONDEN'}</small><a target="_blank" href="${field?'/':'/?field'}">${field?'Meldkamer':'Open monteurdemo'} ↗</a></nav></header>
 <section><div><small>${field?'MONTEUR / BROWSERDEMO':'MELDKAMER'} &nbsp; / &nbsp; RONDE ${String(s.room).padStart(2,'0')}</small><h1>${names[s.status]}</h1><p>${s.status==='idle'?'Start een ronde in de meldkamer.':live?help:'Wissel van rol en probeer een nieuwe route.'}</p></div>
 ${!field&&!live?'<button data-action="start">Start ronde →</button>':''}</section>
 <div class="layout"><article><h2>${field?'Schakelpaneel':'Schakelvolgorde'}</h2><div class="nodes">${[...sequence].map((n,i)=>{
 const on=s.active.includes(n),next=!field&&live&&s.step===i
 return `<button class="${on?'on':next?'next':''}" ${field&&live&&!on?'data-action="'+n+'"':'disabled'}>${s.room||field?n:'–'}<span>${on?'✓ AAN':next?'NU':field?'KIES':'WACHT'}</span></button>`
 }).join('')}</div><div class="line"><strong>${s.step} / 4 actief</strong><strong class="bad">${s.faults} / 3 fouten</strong></div><div class="bar"><div style="width:${25*s.step}%"></div></div><p role="status">${info||(live?help:'Vier stations, één team.')}</p></article>
 <article><h2>${field?'Spelregels':'Actielogboek'}</h2>${field?'<p>Volg de volgorde die je teamgenoot voorleest. Een fout kost één poging. De juiste stations blijven actief.</p>':(s.events||[]).map(e=>`<div class="line"><span>#${e.rev} · Station ${e.node}</span><small class="${e.ok?'':'bad'}">${e.ok?'AAN':'FOUT'}</small></div>`).join('')||'<p>Nog geen schakelacties.</p>'}</article></div>
 <footer>${window.Vue?'Vue 3':'Lokale noodweergave'} · FastAPI · ${offline?'Laatste bekende stand':'Automatische synchronisatie'} · <a href="/docs" target="_blank">API</a></footer>`
}
root.onclick=e=>{
 const a=e.target.closest('[data-action]')?.dataset.action
 if(a&&!busy&&!offline) sync(a)
}
async function sync(action){
 if(busy)return
 busy=true
 const rev=data.rev,room=data.room
 try{
  const path=action?(action==='start'?'start':'switch'):(field?'field':'control')
  const opts=action?{method:'POST',headers:{'Content-Type':'application/json'},body:action==='start'?null:JSON.stringify({room,rev,node:action})}:{}
  const r=await fetch('/api/'+path,{...opts,signal:AbortSignal.timeout(3000)})
  offline=false
  if(!r.ok)info='Actie geweigerd. Controleer de actuele stand.'
  else{
   const next=await r.json()
   if(next.room!==room)info=''
   else if(action)info=next.faults>data.faults?'Verkeerde volgorde. Vraag het station opnieuw.':'Station '+action+' ingeschakeld.'
   data=next
  }
 }catch{offline=true;info='Geen verbinding. Controleer de stand zodra de server terug is.'}
 finally{busy=false;update()}
}
update=()=>{const html=markup(data);if(root._last!==html){root.innerHTML=html;root._last=html}}
sync();setInterval(()=>sync(),800)
const script=document.createElement('script')
script.src='/vue.js'
script.onerror=()=>{if(script.src.endsWith('/vue.js'))script.src='https://cdn.jsdelivr.net/npm/vue@3.5.22/dist/vue.global.prod.js'}
script.onload=()=>{
 const screen=Vue.ref(markup(data))
 Vue.createApp({render:()=>Vue.h('div',{innerHTML:screen.value})}).mount(root)
 update=()=>screen.value=markup(data)
}
document.head.append(script)
