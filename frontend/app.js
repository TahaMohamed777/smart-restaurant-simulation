import {data,download,esc,heading,notice,state,task} from './core.js';
import {staticMode} from './pages-mode.js';
import {bindConfiguration,configuration} from './configuration.js';
import {bindInventory,bindQueues,delivery,dine,financial,inventory,kitchen,overview,queues} from './analytics.js';
import {reports} from './reports.js';
import {bindLive,leave,renderLive,replaceRun} from './live.js';

const routes=[
  ['Workspace',[
    ['overview','Overview',overview,'M3 12h7V3H3v9zm11 9h7V3h-7v18zM3 21h7v-5H3v5z'],
    ['configuration','Configuration',configuration,'M3 6h18M3 12h18M3 18h18M8 3v6m8 0v6m-8 0v6',bindConfiguration],
    ['live','Live simulation',renderLive,'M8 5l12 7-12 7z',bindLive],
    ['reports','Reports & documentation',reports,'M6 3h9l4 4v14H6zm8 0v5h5M9 12h7m-7 4h7'],
  ]],
  ['Operations',[
    ['queues','Queuing analysis',queues,'M4 6h16M4 12h12M4 18h8',bindQueues],
    ['kitchen','Kitchen management',kitchen,'M4 14h16a8 8 0 00-16 0m-2 4h20m-10-12V3'],
    ['dine','Dine-in analysis',dine,'M6 3v7m-3-7v4a3 3 0 006 0V3m-3 7v11m12-18c-3 0-4 4-4 8h4m0-8v18'],
    ['delivery','Delivery management',delivery,'M2 5h12v13H2V5zm12 5h4l3 4v4h-7M5 19a1 1 0 102 0 1 1 0 00-2 0m12 0a1 1 0 102 0 1 1 0 00-2 0'],
    ['inventory','Inventory simulation',inventory,'M4 7l8-4 8 4-8 4zm0 0v10l8 4 8-4V7M12 11v10',bindInventory],
    ['financial','Financial analysis',financial,'M3 3v18h18M6 15l4-5 4 3 6-6'],
  ]],
];
const flat=routes.flatMap(group=>group[1]);
const $=s=>document.querySelector(s);
let active=null;
const page=$('#page');
$('#nav').innerHTML=routes.map(([group,links])=>'<div class="nav-group">'+esc(group)+'</div>'+
  links.map(([id,name,,path])=>'<a class="nav-link" href="#'+id+'"><svg class="nav-icon" aria-hidden="true" viewBox="0 0 24 24"><path d="'+
    path+'"/></svg>'+esc(name)+'</a>').join('')).join('');

function nav() {
  const route=flat.find(x=>x[0]===location.hash.slice(1))||flat[0];
  if(active==='live'&&route[0]!==active) leave();
  active=route[0];
  $('#crumb').textContent='Workspace / '+route[1];
  for(const a of document.querySelectorAll('.nav-link')) {
    if(a.hash==='#'+active) a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  $('#rail').classList.remove('open');
  $('#menu').setAttribute('aria-expanded','false');
  if(!state.config) {
    page.innerHTML=heading('Restaurant simulation','Loading the demonstration configuration…');
    return;
  }
  page.innerHTML=route[2]();
  route[4]?.(nav);
  $('#time-range')?.addEventListener('change',e=>{state.range=Number(e.target.value);nav();});
  $('#ingredient')?.addEventListener('change',e=>{state.ingredient=e.target.value;nav();});
}

async function run() {
  if(!state.config) return;
  return task('Running the discrete-event simulation…',async()=>{
    state.run=await data('run',{config:state.config});
    replaceRun(state.run);
    nav();
  });
}
if(staticMode) $('#workspace-label').textContent='Browser workspace';
$('#run').onclick=run;
$('#theme').onclick=()=>{
  const theme=document.documentElement.dataset.theme==='dark'?'light':'dark';
  document.documentElement.dataset.theme=theme;
  $('#theme').setAttribute('aria-pressed',String(theme==='dark'));
  localStorage.setItem('mise-theme',theme);
};
document.documentElement.dataset.theme=localStorage.getItem('mise-theme')||'light';
$('#theme').setAttribute('aria-pressed',String(document.documentElement.dataset.theme==='dark'));
$('#menu').onclick=()=>{
  const open=$('#rail').classList.toggle('open');
  $('#menu').setAttribute('aria-expanded',String(open));
};
page.addEventListener('click',e=>{
  const button=e.target.closest('[data-export]');
  if(button) task('Preparing export…',()=>download(button.dataset.export));
});
$('#rail').addEventListener('click',e=>{
  if(!e.target.closest('a')) return;
  $('#rail').classList.remove('open');
  $('#menu').setAttribute('aria-expanded','false');
});
window.addEventListener('hashchange',nav);

nav();
try {
  const [defaults,saved]=await Promise.all([data('defaults'),data('saved?kind=configuration')]);
  state.defaults=defaults.default;
  state.presets=defaults.presets;
  state.saved=saved;
  state.config=structuredClone(state.defaults);
  nav();
  await run();
} catch(error) {
  notice(error.message,true);
}
