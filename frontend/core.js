import {staticApi,staticMode} from './pages-mode.js';

export const state = {
  defaults:null, presets:{}, config:null, run:null, saved:[], scenarios:null,
  optimization:null, simplex:null, statistics:null, validation:null, range:0, busy:false,
};

export const esc = value => String(value ?? '').replace(/[&<>"']/g,ch=>({
  '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;',
})[ch]);

export const num = (value,digits=1) => value == null ? '—'
  : new Intl.NumberFormat('en-EG',{maximumFractionDigits:digits}).format(value);
export const egp = value => value==null ? '—' : 'EGP '+num(value,0);
export const pct = value => value==null ? '—' : num(value*100)+'%';
export const label = value => String(value).replaceAll('_',' ').replace(/^./,x=>x.toUpperCase());
export const blank = message => '<div class="empty">'+esc(message)+'</div>';
export const clock = (time,opening='10:00') => {
  const [hour,minute] = opening.split(':').map(Number);
  const seconds = Math.round((hour*60+minute+time)*60);
  const day = Math.floor(seconds/86400);
  return [Math.floor(seconds/3600)%24,Math.floor(seconds/60)%60,seconds%60]
    .map(n=>String(n).padStart(2,'0')).join(':')+(day?' +'+day+'d':'');
};

export async function api(path,body) {
  if(staticMode) return staticApi(path,body);
  const response = await fetch('/api/'+path,body===undefined?undefined:{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),
  });
  if(!response.ok) {
    const error=await response.json();
    throw new Error(error.error);
  }
  return response;
}

export async function data(path,body) {
  return (await api(path,body)).json();
}

export function notice(message,error=false) {
  const element=document.querySelector('#notice');
  element.textContent=message;
  element.classList.toggle('error',error);
  element.hidden=!message;
}

export async function task(message,operation) {
  if(state.busy) return;
  state.busy=true;
  document.querySelector('#run').disabled=true;
  notice(message);
  try { await operation(); notice(''); }
  catch(error) { notice(error.message,true); }
  finally { state.busy=false;document.querySelector('#run').disabled=false; }
}

export async function download(kind) {
  const response=await api('export',{kind,run:state.run,scenarios:state.scenarios,optimization:state.optimization});
  const href=URL.createObjectURL(await response.blob());
  const a=document.createElement('a');
  a.href=href;
  a.download=response.headers.get('Content-Disposition')?.match(/filename="(.+)"/)?.[1]||'restaurant-export';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(href),1000);
}

export function heading(title,description,actions='') {
  return '<div class="heading"><div><h1>'+esc(title)+'</h1><p>'+esc(description)+'</p></div>'+
    (actions?'<div class="actions">'+actions+'</div>':'')+'</div>';
}

export function panel(title,body,note='') {
  return '<section class="panel"><div class="panel-head"><div><h2>'+esc(title)+'</h2>'+
    (note?'<p class="hint">'+esc(note)+'</p>':'')+'</div></div>'+body+'</section>';
}

export function cards(items) {
  return '<div class="grid cards">'+items.map(([key,value,note])=>'<article class="card"><div class="label">'+esc(key)+
    '</div><strong>'+esc(value)+'</strong><div class="unit-label hint">'+esc(note||'')+'</div></article>').join('')+'</div>';
}

export function table(columns,rows,classes='') {
  return '<div class="scroll table-wrap"><table class="'+esc(classes)+'"><thead><tr>'+
    columns.map(c=>'<th scope="col">'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(row=>'<tr>'+row.map(v=>'<td'+(typeof v==='number'?' class="num"':'')+'>'+esc(typeof v==='number'?num(v,3):v)+'</td>').join('')+
      '</tr>').join('')+'</tbody></table></div>';
}

export function field(name,title,value,attributes='',type='number') {
  return '<label class="field">'+esc(title)+'<input name="'+esc(name)+'" type="'+esc(type)+'" value="'+esc(value)+'" '+attributes+'></label>';
}

export function select(name,title,choices,value) {
  return '<label class="field">'+esc(title)+'<select name="'+esc(name)+'">'+choices.map(option=>{
    const [key,text]=Array.isArray(option)?option:[option,label(option)];
    return '<option value="'+esc(key)+'"'+(key===value?' selected':'')+'>'+esc(text)+'</option>';
  }).join('')+'</select></label>';
}
