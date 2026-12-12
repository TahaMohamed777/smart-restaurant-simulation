import {blank,clock,esc,field,heading,num,panel,select,state,table} from './core.js';

const live={run:null,index:0,time:0,status:'Ready',speed:10,frame:null,people:new Map(),
  units:new Map(),queues:{},stock:{},completed:new Set()};
let previous=0;
let logFilters={};

const position={
  received:[9,27], 'cashier queue':[13,35], ordering:[35,34],
  'table queue':[19,64], seated:[22,76], 'stock queue':[86,39], 'kitchen queue':[54,36],
  preparing:[63,36], ready:[68,42], 'waiter queue':[32,70],
  'being served':[39,75],dining:[22,76], 'delivery queue':[62,76],
  pickup:[66,82],'out for delivery':[87,80],completed:[92,94],cancelled:[29,94],rejected:[29,94],
};

function apply(event) {
  Object.assign(live.stock,event.stock||{});
  live.queues=event.queues;
  if(event.resource) {
    const key=event.resource+event.employee;
    const prior=live.units.get(key)||{status:'available',at:0,busy:0,staffed:0};
    const elapsed=Math.max(0,event.t-prior.at);
    live.units.set(key,{status:event.unit_state,at:event.t,
      busy:prior.busy+(isBusy(prior.status)?elapsed:0),
      staffed:prior.staffed+(prior.status!=='on break'?elapsed:0)});
  }
  if(!event.order) return;
  const previousState=live.people.get(event.order);
  const arrival=event.type==='arrival'?event.t:previousState?.arrival??event.t;
  const terminal=['completed','cancelled','rejected'].includes(event.state);
  if(event.state==='completed') live.completed.add(event.order);
  live.people.set(event.order,{...event,arrival,gone:terminal?(previousState?.gone??event.t+3):Infinity});
}

function reset(status='Ready') {
  cancelAnimationFrame(live.frame);
  Object.assign(live,{index:0,time:0,people:new Map(),units:new Map(),queues:{},
    stock:{...live.run?.initial_stock},completed:new Set(),status,frame:null});
  document.querySelector('#people')?.replaceChildren();
}

export function replaceRun(run) {
  live.run=run;
  reset();
}

function advance(until) {
  const events=live.run.events;
  while(live.index<events.length&&events[live.index].t<=until+0.0000051) apply(events[live.index++]);
  live.time=until;
  if(live.index>=events.length&&until>=live.run.end) live.status='Finished';
}

function updateControls() {
  const target=document.querySelector('#live-status');
  if(!target) return;
  const status=live.status;
  target.textContent=status;
  document.querySelector('#run-clock').textContent=clock(live.time,live.run.config.opening);
  document.querySelector('#progress').style.width=(100*live.time/live.run.end)+'%';
  const limits={start:['Ready','Stopped','Finished'],pause:['Playing'],resume:['Paused'],
    stop:['Playing','Paused'],step:['Ready','Stopped','Paused'],reset:['Ready','Stopped','Playing','Paused','Finished']};
  for(const [key,valid] of Object.entries(limits)) document.querySelector('#'+key).disabled=!valid.includes(status);
}

const isBusy=status=>status!=='available'&&status!=='on break';
function occupancy(pool) {
  let busy=0,staffed=0;
  for(let i=1;i<=live.run.config.system[pool];i++) {
    const unit=live.units.get(pool+i)||{status:'available',at:0,busy:0,staffed:0};
    const elapsed=Math.max(0,live.time-unit.at);
    busy+=unit.busy+(isBusy(unit.status)?elapsed:0);
    staffed+=unit.staffed+(unit.status!=='on break'?elapsed:0);
  }
  return num(staffed?100*busy/staffed:0,0)+'%';
}

function paint() {
  const box=document.querySelector('#people');
  if(!box) return;
  updateControls();
  const remaining=new Set();
  for(const [id,person] of live.people) {
    if(person.gone<live.time) { live.people.delete(id); continue; }
    if(remaining.size>=90) continue;
    const [x,y]=position[person.state]||position.received;
    const markerId='person-'+id;
    let marker=document.getElementById(markerId);
    if(!marker) {
      marker=document.createElement('div');
      marker.id=markerId;
      marker.textContent=id;
      box.append(marker);
    }
    const waiting=person.state.includes('queue');
    marker.className='person '+(person.channel==='delivery'?'delivery ':'')+(waiting?'waiting ':'')+
      (waiting&&live.time-person.arrival>live.run.config.late_minutes?'late':'');
    marker.title='#'+id+' · '+person.meal+' · '+person.state;
    marker.style.left=(x+(id%7-3)*1.35)+'%';
    marker.style.top=(y+(Math.floor(id/7)%4-1.5)*1.9)+'%';
    remaining.add(markerId);
  }
  for(const marker of [...box.children]) if(!remaining.has(marker.id)) marker.remove();
  for(const el of document.querySelectorAll('[data-unit]')) {
    const status=live.units.get(el.dataset.unit)?.status||'available';
    el.className='unit '+(status==='available'?'':status==='on break'?'break':'busy');
    el.title=el.dataset.unit+' · '+status;
  }
  for(const el of document.querySelectorAll('[data-driver-marker]')) {
    const id=Number(el.dataset.driverMarker),status=live.units.get('driver'+id)?.status||'available';
    const [x,y]={available:[57,85],collecting:[66,73],delivering:[92,73],returning:[80,85],'on break':[56,79]}[status]||[57,85];
    el.style.left=(x+(id%4)*1.45)+'%';
    el.style.top=(y+(Math.floor(id/4)%3)*2.1)+'%';
    el.title='Driver '+id+' · '+status;
    el.dataset.status=status;
  }
  const queues=Object.values(live.queues).reduce((a,b)=>a+b,0);
  const low=Object.entries(live.stock).filter(([k,v])=>v<=live.run.config.ingredients[k].safety).map(([k])=>k);
  const texts={entry:live.queues.cashier||0,kitchen:live.queues.chef||0,tables:live.queues.table||0,
    delivery:live.queues.driver||0,total:queues,served:live.completed.size,chefUtil:occupancy('chef'),driverUtil:occupancy('driver'),stock:low.length?low.join(', '):'Above safety stock'};
  for(const [k,v] of Object.entries(texts)) document.querySelector('[data-count="'+k+'"]').textContent=v;
}

function tick(now) {
  if(live.status!=='Playing') return;
  const delta=Math.min(150,previous?now-previous:0);
  previous=now;
  advance(Math.min(live.run.end,live.time+delta/1000*live.speed));
  paint();
  if(live.status==='Playing') live.frame=requestAnimationFrame(tick);
}

function play() {
  if(live.status!=='Paused') reset();
  live.status='Playing';
  previous=0;
  paint();
  live.frame=requestAnimationFrame(tick);
}

export function leave() {
  if(live.status==='Playing') {
    live.status='Paused';
    cancelAnimationFrame(live.frame);
  }
}

function units(k,prefix) {
  return '<div class="units" data-pool="'+k+'">'+Array.from({length:live.run.config.system[k]},(_,i)=>
    '<span class="unit" data-unit="'+k+(i+1)+'">'+prefix+(i+1)+'</span>').join('')+'</div>';
}

function logPanel() {
  const filters='<form class="filter-row" id="log-filter">'+
    select('type','Event type',[['','All events'],...Array.from(new Set(live.run.events.map(r=>r.type))).sort()],logFilters.type||'')+
    field('order','Customer / order ID',logFilters.order||'','min="1" step="1"')+
    field('employee','Resource number',logFilters.employee||'','min="1" step="1"')+
    select('resource','Resource pool',[['','All resources'],...Object.keys(live.run.config.system)],logFilters.resource||'')+
    field('from','From minute',logFilters.from||'','min="0" step="any"')+field('to','Through minute',logFilters.to||'','min="0" step="any"')+
    '<div class="actions"><button type="submit">Filter</button><button id="clear-log" type="button">Clear</button></div></form>'+
    '<div class="actions"><button data-export="events">Export complete log</button><button id="log-prev">Previous</button>'+
    '<button id="log-next">Next</button><span id="log-count" class="muted"></span></div><div id="log-table"></div>';
  return panel('Event log',filters,'Full run history. Use the playback controls to step through the timeline on the floor plan.');
}

export function renderLive() {
  const top=heading('Live restaurant simulation','Replay the event calendar on the restaurant floor.',
    '<a class="button" href="#configuration">Edit configuration</a>');
  if(!live.run) return top+blank('Run a simulation to open the event playback.');
  const controls='<div class="monitor"><div><div class="clock" id="run-clock"></div><span class="pill" id="live-status"></span></div>'+
    '<div class="actions">'+['start','pause','resume','stop','step','reset'].map(k=>'<button class="'+(k==='start'?'primary':'')+
    '" id="'+k+'">'+k[0].toUpperCase()+k.slice(1)+'</button>').join('')+'<label class="field">Playback speed<select id="speed">'+
    [1,2,5,10,50].map(v=>'<option value="'+v+'"'+(v===live.speed?' selected':'')+'>'+v+'×</option>').join('')+
    '</select></label></div></div>';
  const floor='<div class="floor" aria-label="Restaurant floor plan">'+
    '<div class="zone entrance"><strong>Entrance</strong><span data-count="entry">0</span> in cashier queue</div>'+
    '<div class="zone cashier"><strong>Cashier counter</strong>'+units('cashier','C')+'</div>'+
    '<div class="zone kitchen"><strong>Kitchen</strong><span data-count="kitchen">0</span> waiting'+units('chef','CH')+units('station','S')+'</div>'+
    '<div class="zone storage"><strong>Pantry</strong><span data-count="stock"></span></div>'+
    '<div class="zone dining"><strong>Dining room</strong><span data-count="tables">0</span> waiting for a table'+units('table','T')+units('waiter','W')+'</div>'+
    '<div class="zone pickup"><strong>Delivery pickup</strong><span data-count="delivery">0</span> waiting'+units('driver','D')+'</div>'+
    '<div class="zone road"><strong>Delivery route</strong>Outbound &amp; returning</div><div class="zone exit"><strong>Exit</strong></div>'+
    '<div id="people" aria-hidden="true"></div>'+Array.from({length:live.run.config.system.driver},(_,i)=>'<span class="driver-marker" data-driver-marker="'+(i+1)+'">D'+(i+1)+'</span>').join('')+'</div><div class="progress" aria-hidden="true"><div id="progress"></div></div>'+
    '<p><span data-count="total">0</span> waiting · <span data-count="served">0</span> completed · <span data-count="chefUtil">0%</span> chef utilization · <span data-count="driverUtil">0%</span> driver utilization · Green available · Copper busy · Amber queued · Red delayed</p>';
  return top+panel('Restaurant floor',controls+floor)+'<div class="stacked">'+logPanel()+'</div>';
}

export function bindLive() {
  if(!live.run) return;
  for(const id of ['start','resume']) document.querySelector('#'+id).onclick=play;
  document.querySelector('#pause').onclick=()=>{leave();paint();};
  document.querySelector('#reset').onclick=()=>{reset();paint();};
  document.querySelector('#stop').onclick=()=>{
    leave();live.status='Stopped';paint();
  };
  document.querySelector('#speed').onchange=e=>live.speed=Number(e.target.value);
  document.querySelector('#step').onclick=()=>{
    if(live.status==='Stopped') reset();
    live.status='Paused';
    const event=live.run.events[live.index++];
    if(event) { apply(event);live.time=event.t; }
    if(live.index===live.run.events.length) { live.time=live.run.end;live.status='Finished'; }
    paint();
  };
  let page=0;
  function drawLog() {
    const f=logFilters;
    const rows=live.run.events.filter(e=>(!f.type||e.type===f.type)&&(!f.order||e.order===Number(f.order))&&
      (!f.employee||e.employee===Number(f.employee))&&(!f.resource||e.resource===f.resource)&&
      (!f.from||e.t>=Number(f.from))&&(!f.to||e.t<=Number(f.to)));
    const size=60;
    document.querySelector('#log-count').textContent=rows.length?
      (page*size+1)+'–'+Math.min(rows.length,(page+1)*size)+' of '+num(rows.length,0):'0 matches';
    document.querySelector('#log-prev').disabled=page===0;
    document.querySelector('#log-next').disabled=(page+1)*size>=rows.length;
    document.querySelector('#log-table').innerHTML=table(['Time','Event','Order','Resource','Details'],
      rows.slice(page*size,(page+1)*size).map(e=>[clock(e.t,live.run.config.opening),e.type,e.order??'',
        e.resource?e.resource+' '+e.employee:'',e.message]));
  }
  document.querySelector('#log-filter').onsubmit=e=>{
    e.preventDefault();logFilters=Object.fromEntries(new FormData(e.target));page=0;drawLog();
  };
  document.querySelector('#clear-log').onclick=()=>{
    document.querySelector('#log-filter').reset();
    for(const f of document.querySelector('#log-filter').elements) if(f.name) f.value='';
    logFilters={};page=0;drawLog();
  };
  document.querySelector('#log-prev').onclick=()=>{page--;drawLog();};
  document.querySelector('#log-next').onclick=()=>{page++;drawLog();};
  paint();
  drawLog();
}
