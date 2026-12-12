import {blank,clock,esc,num,panel,table} from './core.js';

const size=25;
const dash='—';
const value=x=>x==null?dash:num(x,2);
const digits=x=>x==null?dash:String(x).padStart(2,'0');

function section(id,title,note,control='') {
  return '<div class="simulation-table" id="'+id+'">'+panel(title,control+
    '<div class="actions table-pager"><button data-prev>Previous</button><button data-next>Next</button>'+
    '<span class="muted" aria-live="polite" data-row-count></span></div><div data-rows></div>',note)+'</div>';
}

function bindPager(selector,rows,render) {
  const box=document.querySelector(selector);
  if(!box) return;
  const prev=box.querySelector('[data-prev]'),next=box.querySelector('[data-next]');
  let page=0;
  function update() {
    const start=page*size,end=Math.min(start+size,rows.length);
    box.querySelector('[data-row-count]').textContent=rows.length?(start+1)+'–'+end+' of '+num(rows.length,0):'0 rows';
    box.querySelector('[data-rows]').innerHTML=rows.length?render(rows.slice(start,end)):blank('No events for this simulation.');
    prev.disabled=page===0;
    next.disabled=end>=rows.length;
  }
  prev.onclick=()=>{page--;update();};
  next.onclick=()=>{page++;update();};
  update();
}

export function cashierTable() {
  return section('cashier-table','Queue simulation table',
    'One row per customer. Service is grouped by cashier. Random digits show the first uniform draw used by the sampler.');
}

function cashierRows(run) {
  const rows=new Map();
  let last=null;
  for(const e of run.events) {
    const {order,t}=e;
    if(e.type==='arrival') {
      rows.set(order,{order,arrival:t,gap:last==null?null:t-last,arrivalDigits:e.arrival_digits});
      last=t;
      continue;
    }
    const row=rows.get(order);
    if(!row) continue;
    if(e.resource==='cashier'&&e.message==='Cashier assigned') {
      Object.assign(row,{cashier:e.employee,begin:t,serviceDigits:e.service_digits});
    } else if(e.resource==='cashier'&&e.message==='Cashier released') {
      row.end=t;
    } else if(e.type==='loss'&&row.begin==null) {
      row.abandoned=t;
    }
  }
  return [...rows.values()];
}

export function bindCashierTable(run) {
  if(!run) return;
  const count=run.config.system.cashier;
  const head=text=>'<th scope="col" rowspan="'+(count?2:1)+'">'+esc(text)+'</th>';
  const groups=Array.from({length:count},(_,i)=>'<th scope="colgroup" colspan="3">Cashier '+(i+1)+'</th>').join('');
  const services='<th scope="col">Begins (min)</th><th scope="col">Service (min)</th><th scope="col">Ends (min)</th>';
  const labels=['Customer','Arrival digits','Interarrival (min)','Clock of arrival','Service digits'];
  const header='<thead><tr>'+labels.map(head).join('')+groups+head('Time in queue (min)')+head('Cashier status')+'</tr>'+
    (count?'<tr>'+services.repeat(count)+'</tr>':'')+'</thead>';
  bindPager('#cashier-table',cashierRows(run),rows=>{
    const body=rows.map(row=>{
      const waited=Math.max(0,(row.begin??row.abandoned??run.end)-row.arrival);
      const status=row.end!=null?'Served':row.begin!=null?'In service':row.abandoned!=null?'Abandoned':'Still waiting';
      const slots=Array.from({length:count},(_,i)=>row.cashier===i+1?
        [value(row.begin),value(row.end==null?null:row.end-row.begin),value(row.end)]:[dash,dash,dash]).flat();
      const cells=[digits(row.arrivalDigits),value(row.gap),clock(row.arrival,run.config.opening),
        digits(row.serviceDigits),...slots,value(waited),status];
      return '<tr><th scope="row">'+row.order+'</th>'+cells.map(text=>'<td>'+esc(text)+'</td>').join('')+'</tr>';
    }).join('');
    return '<div class="scroll"><table class="lesson-table">'+header+'<tbody>'+body+'</tbody></table></div>';
  });
}

export function inventoryTable(ingredient,unit,options) {
  return section('inventory-table','Inventory simulation table · '+ingredient,
    'Quantities are in '+unit+'. A supplier receipt starts a new cycle. Demand digits come from the meal draw.',
    '<label class="field">Ingredient<select id="ingredient">'+options.map(key=>
      '<option '+(key===ingredient?'selected':'')+'>'+esc(key)+'</option>').join('')+'</select></label>');
}

export function bindInventoryTable(run,ingredient) {
  if(!run) return;
  bindPager('#inventory-table',run.inventory_trace?.[ingredient]||[],rows=>table([
    'Cycle','Elapsed min','Event','Customer','Beginning inventory','Demand digits','Demand',
    'Ending inventory','Shortage quantity','Order quantity','Lead-time digits','Lead time (min)','Minutes until next receipt',
  ],rows.map(row=>[
    row.cycle,value(row.t),row.kind,row.order??dash,value(row.before),digits(row.demand_digits),value(row.demand),
    value(row.after),value(row.shortage),value(row.quantity),digits(row.lead_digits),value(row.lead_time),value(row.until_due),
  ]),'lesson-table'));
}
