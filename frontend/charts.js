import {blank,esc,num,state} from './core.js';

export const colors=['var(--accent)','var(--forest)','var(--gold)','var(--olive)','#83659f','#53839c'];

function legend(series) {
  return '<div class="legend">'+series.map((item,i)=>'<span><i style="background:'+colors[i%colors.length]+'"></i>'+esc(item.name)+'</span>').join('')+'</div>';
}

export function timeseries() {
  const rows=state.run?.series||[];
  if(!state.range||!rows.length) return rows;
  const edge=rows.at(-1).t-state.range;
  return rows.filter(row=>row.t>=edge);
}

export function plot(series,{unit='',xunit='min',mode='line',ymin=0}={}) {
  const all=series.flatMap(item=>item.points.filter(p=>Number.isFinite(p[0])&&Number.isFinite(p[1])));
  if(!all.length) return blank('No measurements in this time range.');
  const W=620,H=220,left=59,right=20,top=18,bottom=35;
  const x0=Math.min(...all.map(p=>p[0])),x1=Math.max(...all.map(p=>p[0]),x0+1);
  const y0=Math.min(ymin,...all.map(p=>p[1])),y1=Math.max(...all.map(p=>p[1]),y0+1);
  const X=x=>left+(x-x0)/(x1-x0)*(W-left-right);
  const Y=y=>H-bottom-(y-y0)/(y1-y0)*(H-top-bottom);
  const yaxis=Array.from({length:5},(_,i)=>{
    const val=y0+(y1-y0)*i/4;
    return '<line class="gridline" x1="'+left+'" y1="'+Y(val)+'" x2="'+(W-right)+'" y2="'+Y(val)+'"/><text class="axis" text-anchor="end" x="'+(left-9)+'" y="'+(Y(val)+4)+'">'+esc(num(val,1))+'</text>';
  }).join('');
  const xaxis=Array.from({length:5},(_,i)=>{
    const val=x0+(x1-x0)*i/4;
    return '<text class="axis" text-anchor="middle" x="'+X(val)+'" y="'+(H-13)+'">'+esc(num(val,1))+'</text>';
  }).join('');
  const marks=series.map(({name,points,mode:seriesMode=mode},i)=>{
    const color=colors[i%colors.length];
    const good=points.filter(p=>Number.isFinite(p[0])&&Number.isFinite(p[1]));
    const line=seriesMode==='line'&&good.length>1?'<polyline fill="none" stroke="'+color+'" stroke-width="2.3" stroke-linejoin="round" points="'+good.map(([x,y])=>X(x)+','+Y(y)).join(' ')+'"/>':'';
    return line+good.map(([x,y,extra],index)=>{
      const tip=name+' · '+num(x,2)+' '+xunit+' · '+num(y,2)+' '+unit+(extra?' · '+extra:'');
      const interactive=good.length<=15||index%Math.ceil(good.length/12)===0;
      return '<circle cx="'+X(x)+'" cy="'+Y(y)+'" r="'+(seriesMode==='scatter'?5:6)+'" fill="'+color+'" class="'+
        (seriesMode==='scatter'?'visible-point':'point')+'" data-tip="'+esc(tip)+'" '+(interactive?'tabindex="0" aria-label="'+esc(tip)+'"':'')+'/>';
    }).join('');
  }).join('');
  return '<div class="chart"><div class="chart-units">'+esc(unit)+'<span>'+esc(xunit==='min'?'Elapsed minutes':xunit)+'</span></div><svg viewBox="0 0 '+W+' '+H+'" role="group" aria-label="'+esc('Chart, '+unit+' by '+xunit)+'">'+
    yaxis+xaxis+marks+'</svg><div class="chart-tip" hidden></div>'+legend(series)+'</div>';
}

export function bars(items,unit='',maximum=null) {
  if(!items.length) return blank('No measurements available.');
  const max=maximum||Math.max(1,...items.map(i=>Math.abs(i[1])));
  return '<div class="bar-list">'+items.map(([name,value])=>'<div class="bar-row"><span>'+esc(name)+'</span><div role="img" aria-label="'+esc(name+' '+num(value,2)+' '+unit)+'" title="'+esc(num(value,2)+' '+unit)+'"><i style="width:'+Math.min(100,Math.abs(value)*100/max)+'%;background:'+
    (value<0?'var(--accent)':'var(--forest)')+'"></i></div><b>'+esc(num(value,2)+' '+unit)+'</b></div>').join('')+'</div>';
}

export function histogram(values) {
  if(!values.length) return blank('No completed orders in this run.');
  const step=Math.max(1,Math.ceil(Math.max(...values)/9));
  const bins=Array(9).fill(0);
  for(const x of values) bins[Math.min(8,Math.floor(x/step))]++;
  return bars(bins.map((n,i)=>[i*step+'–'+(i+1)*step+' min',n]),'orders');
}

function showTip(target) {
  const chart=target.closest('.chart');
  if(!chart) return;
  const tip=chart.querySelector('.chart-tip');
  tip.textContent=target.dataset.tip;
  tip.hidden=false;
  const rect=target.getBoundingClientRect(),outer=chart.getBoundingClientRect();
  tip.style.left=Math.max(0,Math.min(rect.left-outer.left,outer.width-tip.offsetWidth))+'px';
  tip.style.top=Math.max(0,rect.top-outer.top-33)+'px';
}

for(const event of ['pointerover','focusin']) document.addEventListener(event,e=>{
  if(e.target.dataset.tip) showTip(e.target);
});
for(const event of ['pointerout','focusout']) document.addEventListener(event,e=>{
  const tip=e.target.closest?.('.chart')?.querySelector('.chart-tip');
  if(tip) tip.hidden=true;
});
