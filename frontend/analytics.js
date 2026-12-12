import {blank,cards,clock,data,egp,esc,field,heading,label,num,panel,pct,state,table,task} from './core.js';
import {bars,histogram,plot,timeseries} from './charts.js';
import {bindCashierTable,bindInventoryTable,cashierTable,inventoryTable} from './simulation-tables.js';

const chart = (title,keys,unit='',note='',options={})=>panel(title,plot(keys.map(([name,fn])=>
  ({name,points:timeseries().map(r=>[r.t,typeof fn==='function'?fn(r):r[fn]])})),{unit,...options}),note);
const grid=(...panels)=>'<div class="grid two">'+panels.join('')+'</div>';
const area=(pool,name,body)=>panel(name,body,state.run.queues[pool].c+' configured resources');
const utilization=(pool)=>bars(state.run.queues[pool].units.map(r=>[label(pool)+' '+r.id,r.utilization*100]),'%',100);
const timeRange=()=>'<label class="field">Chart window<select id="time-range" class="compact">'+
  [[0,'Full run'],[60,'Last hour'],[180,'Last 3 hours'],[360,'Last 6 hours']].map(([v,n])=>
    '<option value="'+v+'"'+(state.range===v?' selected':'')+'>'+n+'</option>').join('')+'</select></label>';

function page(title,description,render,range=false) {
  return heading(title,description,range&&state.run?timeRange():'')+
    (state.run?render(state.run.metrics,state.run.queues,state.run):blank('Run a simulation to populate this view.'));
}

function demand(run) {
  const opening=run.config.opening.split(':').map(Number), closing=run.config.closing.split(':').map(Number);
  const interval=((closing[0]-opening[0])*60+closing[1]-opening[1]+1440)%1440||1440;
  const intake=Math.min(interval,run.config.duration);
  const bins=Array(Math.ceil(intake/60)).fill(0);
  for(const e of run.events) {
    if(e.type==='arrival') bins[Math.min(bins.length-1,Math.floor(e.t/60))]++;
  }
  return bars(bins.map((n,i)=>[clock(i*60,run.config.opening).slice(0,5),n]),'orders');
}

export function overview() {
  return page('Operations overview','Restaurant performance across the latest simulated operating day.',(m,q,r)=>{
    const span=clock(0,r.config.opening).slice(0,5)+'–'+clock(r.end,r.config.opening).slice(0,5);
    return '<section class="hero" aria-label="Operating day"><div class="hero-copy">'+
      '<h2>Operating day</h2><p class="hero-hours">'+esc(span)+'</p>'+
      '<p class="hero-staff">'+r.config.system.chef+' chefs · '+r.config.system.driver+' drivers · Seed '+r.config.seed+'</p>'+
      '<a href="#live" class="button">Open live floor <span aria-hidden="true">→</span></a></div>'+
      '<img class="hero-photo" src="./bistro.webp" alt="" width="1200" height="675"></section>'+
      cards([['Net profit',egp(m.net_profit),'Recognized revenue less operating cost'],['Completed orders',num(m.completed,0),num(m.arrivals,0)+' arrivals'],
        ['Average wait',num(m.avg_wait)+' min','Completed orders'],['Service rate',pct(m.service_rate),num(m.lost,0)+' lost orders']])+
      '<div class="grid wide-left">'+chart('Order flow',[['Arrivals','arrivals'],['Completions','completed']],'orders','Cumulative counts')+
      panel('Order outcomes',bars([['Completed',m.completed],['Abandoned',m.abandoned],['Rejected',m.rejected],['Pending',m.pending]],'orders'),
        'End-of-run reconciliation')+'</div>'+
      cards([['Revenue',egp(m.revenue)],['Operating cost',egp(m.total_cost)],['Average prep',num(m.avg_prep)+' min'],['Average delivery',num(m.avg_delivery)+' min']])+
      grid(chart('Queue length',[['All waiting orders','waiting']],'orders'),
        panel('Peak-hour demand',demand(r),'Observed arrival counts by intake hour'))+
      cards([['Chef utilization',pct(q.chef.utilization)],['Driver utilization',pct(q.driver.utilization)],
        ['Pending orders',num(m.pending,0)],['Stockout exposure',pct(m.stockout_rate)]]);
  },true);
}

export function queues() {
  const r=state.run;
  const v=state.validation;
  const comparison=v?(v.theory.stable?
    table(['Measure','Theory','Simulated','Little’s Law check'],[
      ['Utilization',pct(v.theory.utilization),pct(v.simulation.utilization),''],
      ...['Lq','Ls','Wq','Ws'].map(k=>[k,v.theory[k],v.simulation[k],k==='Lq'?v.little_lq:k==='Ls'?v.little_ls:''])]):
    blank(v.theory.warning)):'';
  return heading('Queuing analysis','Observed FCFS resource pools and an isolated M/M/c validation experiment.',r?timeRange():'')+
    (r?cashierTable()+panel('Restaurant queue measurements',table(
      ['Resource','λ / h','μ / h','Servers','Utilization','Lq','Ls','Wq (min)','Ws (min)','Max queue','Throughput / h','Departures'],
      Object.entries(r.queues).map(([k,q])=>[label(k),q.arrival_rate,q.service_rate,q.c,pct(q.utilization),q.Lq,q.Ls,q.Wq,q.Ws,q.max_queue,q.throughput,q.completed])),
      r.metrics.completed+' terminal completions · '+r.metrics.abandoned+' abandoned · '+r.metrics.rejected+' rejected · '+r.metrics.pending+' unfinished'+
      (Object.values(r.queues).some(q=>q.c&&q.utilization>=.95)?' · At least one pool is near capacity.':''))+
      '<div class="stacked">'+grid(chart('Resource queues',[['Cashier',r=>r.queues.cashier],['Kitchen',r=>r.queues.chef],['Drivers',r=>r.queues.driver]],'orders'),
        panel('Waiting time distribution',histogram(r.waits),'Total waiting minutes for completed orders'))+'</div>':
      blank('Run a simulation to measure the restaurant queues.'))+
    '<div class="stacked">'+panel('M/M/c benchmark','<form id="benchmark"><div class="field-grid">'+
      field('rate','Arrival rate λ (orders/h)',v?.inputs.rate??18,'min="0" step="any" required')+
      field('service','Per-server service μ (orders/h)',v?.inputs.service??12,'min=".001" step="any" required')+
      field('servers','Server count c',v?.inputs.servers??2,'min="1" max="40" required')+
      field('duration','Benchmark duration (min)',v?.inputs.duration??30000,'min="100" max="120000" required')+
      '</div><div class="actions stacked"><button class="primary">Run benchmark</button></div></form>'+comparison,
      'Stationary exponential gaps and service, unlimited FCFS buffer, no abandonment, first 20% excluded.')+'</div>';
}

export function bindQueues(render) {
  bindCashierTable(state.run);
  document.querySelector('#benchmark').onsubmit=e=>{
    e.preventDefault();
    const inputs=Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)]));
    task('Running the queue benchmark…',async()=>{
      state.validation={...await data('queue-validation',{...inputs,seed:state.config.seed}),inputs};
      render();
    });
  };
}

export function kitchen() {
  return page('Kitchen management','Preparation workload, cooking stations, and individual chef performance.',(m,q,r)=>
    cards([['Average preparation',num(m.avg_prep)+' min'],['Chef utilization',pct(q.chef.utilization)],
      ['Station utilization',pct(q.station.utilization)],['Peak kitchen queue',num(q.chef.max_queue,0)]])+
    grid(area('chef','Chef utilization comparison',utilization('chef')),
      chart('Kitchen queue over time',[['Waiting',r=>r.queues.chef]],'orders'))+
    panel('Individual productivity',table(['Chef','Completed assignments','Utilization'],q.chef.units.map(u=>[u.id,u.completed,pct(u.utilization)]))),true);
}

export function dine() {
  return page('Dine-in analysis','Party seating, waiter workload, and dining-room capacity.',(m,q)=>
    cards([['Table wait',num(m.table_wait)+' min'],['Table utilization',pct(q.table.utilization)],
      ['Waiter utilization',pct(q.waiter.utilization)],['Average dine-in time',num(m.dine_time)+' min']])+
    cards([['Guests served',num(m.customers_served,0)],['Guests lost',num(m.dine_lost,0)],['Completed parties',num(m.dine_orders,0)],
      ['Peak parties waiting',num(q.table.max_queue,0)]])+
    grid(chart('Table occupancy',[['Occupied tables','tables']],'tables'),area('waiter','Waiter utilization',utilization('waiter'))),true);
}

export function delivery() {
  return page('Delivery management','Pickup, outbound travel, and driver return utilization.',(m,q)=>
    cards([['Wait for driver',num(m.delivery_wait)+' min'],['Outbound duration',num(m.avg_delivery)+' min'],
      ['Total order time',num(m.delivery_total)+' min'],['Driver utilization',pct(q.driver.utilization)]])+
    cards([['Completed deliveries',num(m.deliveries,0)],['Late deliveries',num(m.late_deliveries,0)],
      ['Delivery sales + fees',egp((m.delivery_sales||0)+(m.delivery_fees||0))],['Delivery operating direct cost',egp(m.delivery_cost)]])+
    grid(chart('Delivery queue',[['Waiting orders',r=>r.queues.driver]],'orders'),
      area('driver','Individual driver utilization',utilization('driver')))+
    panel('Driver productivity',table(['Driver','Returned assignments','Utilization'],q.driver.units.map(r=>[r.id,r.completed,pct(r.utilization)])),
      'A driver remains unavailable throughout pickup, delivery, and return.'),true);
}

export function inventory() {
  return page('Inventory simulation','Ingredient consumption, supplier receipts, and stockout exposure.',(m,q,r)=>{
    const keys=Object.keys(r.inventory);
    const k=keys.includes(state.ingredient)?state.ingredient:keys[0];
    const i=r.inventory[k];
    const matching=r.events.filter(e=>e.stock&&k in e.stock&&(state.range?e.t>=r.end-state.range:true));
    const measured=timeseries();
    const first=measured[0];
    let level=first?.stock[k]??r.initial_stock[k];
    const stock=[[first?.t??0,level]];
    for(const e of matching) {
      if(first&&e.t<first.t) continue;
      stock.push([e.t,level],[e.t,e.stock[k]]);
      level=e.stock[k];
    }
    stock.push([r.end,level]);
    const misses=r.events.filter(e=>e.missing?.includes(k)&&e.t>=stock[0][0]);
    const stockouts=misses.map(e=>[e.t,stock.findLast(p=>p[0]<=e.t)?.[1]??i.current,'Order '+e.order]);
    const total=key=>Object.values(r.inventory).reduce((s,i)=>s+i[key],0);
    return inventoryTable(k,i.unit,keys)+cards([['Stockout exposure',pct(m.stockout_rate)],['Rejected orders',num(m.rejected,0)],
        ['Holding cost',egp(m.inventory_holding)],['Purchasing cash',egp(m.purchasing_cash)]])+
      '<div class="grid two">'+panel('Inventory levels over time',
        plot([{name:k,points:stock},{name:'Safety stock',points:[[stock[0][0],i.safety],[r.end,i.safety]]},{name:'Stockout',points:stockouts,mode:'scatter'}],{unit:i.unit}))+
      panel('Ingredient consumption',bars([[k,i.consumed]],i.unit),'Select an ingredient to compare its consumption and remaining stock.')+'</div>'+
      cards([['Shortage cost',egp(total('shortage'))],['Inventory cost incl. purchases',egp(total('total'))],
        ['Ingredients reporting waste',num(Object.values(r.inventory).filter(i=>i.waste).length,0)],['Ingredient stockout incidents',num(total('stockouts'),0)]])+
      panel('Ingredient ledger',table(['Ingredient','Unit','Current','On order','Average','Consumed','Safety stock','Stockouts','Waste','Purchase EGP','Holding EGP','Shortage EGP'],keys.map(key=>{
        const i=r.inventory[key];return [key,i.unit,i.current,i.on_order,i.average,i.consumed,i.safety,i.stockouts,i.waste,i.purchasing,i.holding,i.shortage];
      })));
  },true);
}

export function bindInventory() {
  const key=document.querySelector('#ingredient')?.value;
  if(key) bindInventoryTable(state.run,key);
}

export function financial() {
  return page('Financial analysis','Event-based revenue recognition and operating costs in Egyptian pounds.',(m,q,r)=>
    cards([['Total revenue',egp(m.revenue)],['Total cost',egp(m.total_cost)],['Net profit',egp(m.net_profit)],['Profit margin',m.margin==null?'—':num(m.margin)+'%']])+
    grid(chart('Revenue vs. cost',[['Revenue','revenue'],['Operating cost','cost']],'EGP'),
      chart('Net profit over time',[['Net profit','profit']],'EGP'))+
    grid(panel('Financial statement',table(['Measure','EGP'],['dine_sales','delivery_sales','delivery_fees','extra_revenue','revenue','fixed_cost',
      'variable_cost','gross_profit','net_profit','cost_per_order','revenue_per_customer'].map(k=>[label(k),egp(m[k]??0)]))),
    panel('Cost detail and cash flow',table(['Measure','EGP'],['ingredients','preparation','labor','overtime','fuel','other','inventory_holding',
      'inventory_shortage','purchasing_cash','lost_sales'].map(k=>[label(k),egp(m[k]??0)]))+
      '<button class="stacked" data-export="excel">Export financial workbook</button>',
      'Overtime is included in labor. Purchases and lost sales are reported separately.')),true);
}
