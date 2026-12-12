import {data,esc,field,heading,label,notice,panel,select,state,task} from './core.js';

const distributions=['fixed','uniform','exponential','normal','triangular','poisson','discrete'];
const titles={duration:'Simulation duration (min)',opening:'Opening time',closing:'Closing time',
  warmup:'Warm-up (min)',drain:'Clear orders after horizon',drain_limit:'Maximum clearing time (min)',
  delivery_share:'Delivery share (0–1)',random_seed:'Generate a new seed',arrival_mode:'Arrival process',
  arrival_gap:'Renewal gap shape',supplier_delay:'Supplier delay multiplier',driver_return_factor:'Return / outbound duration',
  delivery_time:'Travel minutes per km',late_minutes:'Late delivery threshold (min)',review_every:'Inventory review interval (min)'};
const title=k=>titles[k]||label(k);

const options={
  arrival_mode:[['poisson','Piecewise Poisson'],['renewal','Period-specific renewal']],
  stock_policy:[['continuous','Continuous review (s, Q)'],['periodic','Periodic review (R, S)']],
  stock_response:[['reject','Reject'],['wait','Wait for stock'],['alternative','Offer alternative']],
};

function jsonField(path,value,name) {
  return '<label class="field">'+esc(name)+'<textarea data-json-path="'+esc(JSON.stringify(path))+
    '" rows="'+Math.min(15,Math.max(3,JSON.stringify(value,null,2).split('\n').length))+'">'+
    esc(JSON.stringify(value,null,2))+'</textarea></label>';
}

function leaf(path,value,name) {
  const key=path.at(-1),p=JSON.stringify(path);
  if(options[key]||(key==='kind'&&path.length>1)) {
    return select(p,name,options[key]||distributions,value);
  }
  if(typeof value==='boolean') {
    return '<label class="field">'+esc(name)+'<input name="'+esc(p)+'" type="checkbox" '+(value?'checked':'')+'></label>';
  }
  if(typeof value==='number') return field(p,name,value,'step="any" min="0"');
  return field(p,name,value,'',key==='opening'||key==='closing'?'time':'text');
}

function node(path,value,name) {
  if(Array.isArray(value)) return jsonField(path,value,name);
  if(value&&typeof value==='object') {
    if('kind' in value) {
      const keys=value.kind==='discrete'?['kind','values','weights']:
        value.kind==='triangular'?['kind','a','b','c']:
        ['normal','uniform'].includes(value.kind)?['kind','a','b']:['kind','a'];
      const names={kind:'Distribution',a:{triangular:'Minimum',uniform:'Minimum',exponential:'Mean',normal:'Mean',fixed:'Value',poisson:'Mean count'}[value.kind],
        b:{triangular:'Mode',uniform:'Maximum',normal:'Standard deviation'}[value.kind],c:'Maximum'};
      return '<fieldset><legend>'+esc(name)+'</legend><div class="field-grid">'+keys.map(k=>node([...path,k],value[k],names[k]||label(k))).join('')+'</div></fieldset>';
    }
    return '<fieldset><legend>'+esc(name)+'</legend><div class="field-grid">'+Object.entries(value).map(([k,v])=>node([...path,k],v,title(k))).join('')+'</div></fieldset>';
  }
  return leaf(path,value,name);
}

function group(titleText,summary,keys) {
  return '<details><summary>'+esc(titleText)+'</summary><p class="hint">'+esc(summary)+'</p><div class="field-grid">'+
    keys.map(k=>node([k],state.config[k],title(k))).join('')+'</div></details>';
}

function editorList(name,titleText,copyTemplate) {
  return '<details><summary>'+esc(titleText)+'</summary><div class="field-grid">'+state.config[name].map((entry,i)=>
    '<div>'+node([name,i],entry,entry.name||titleText+' '+(i+1))+'<button type="button" data-remove="'+name+'" data-index="'+i+'">Remove</button></div>').join('')+
    '</div><div><button type="button" data-add="'+name+'">'+esc(copyTemplate)+'</button></div></details>';
}

function renderIngredientEditor() {
  return '<details><summary>Ingredients and review policies</summary><div class="field-grid">'+
    ['stock_policy','stock_response','review_every','supplier_delay','delivery_packaging'].map(k=>node([k],state.config[k],title(k))).join('')+
    '</div><div class="field-grid">'+Object.entries(state.config.ingredients).map(([k,v])=>node(['ingredients',k],v,k)).join('')+'</div></details>';
}

export function configuration() {
  const choices=[['','Select a scenario'],...Object.keys(state.presets).map(k=>['preset:'+k,k]),
    ...state.saved.map(r=>['saved:'+r.id,r.name+' (saved)'])];
  return heading('Simulation configuration','Edit the assumptions used by the next run and experiments.')+
    panel('Scenario library','<div class="field-grid">'+select('preset','Preset or saved configuration',choices,'')+
          field('name','Configuration name','','maxlength="100"','text')+'</div><div class="actions stacked">'+
          '<button id="load-scenario">Load selected</button><button id="save-configuration">Save new</button>'+
          '<button id="update-configuration">Update named</button><button id="duplicate-configuration">Duplicate selected</button>'+
          '<button id="defaults">Reset to defaults</button></div>')+
    '<form id="config-editor" class="fields stacked">'+
    group('Run settings','Simulation time and duration inputs are in minutes. At most one operating window is modeled in each run.',
      ['duration','opening','closing','drain','drain_limit','warmup','seed','random_seed','replications'])+
    group('Resources and availability','A shift sets the active count from its elapsed minute onward. Active jobs finish before a break.',
      ['system','table_capacity'])+
    editorList('shifts','Shift changes','Add shift change')+
    group('Demand and order mix','Renewal mode scales its gap distribution to each nonzero period rate.',
      ['demand_factor','arrival_mode','arrival_gap','delivery_share','party','patience'])+
    editorList('periods','Demand periods','Add demand period')+
    group('Service and delivery','Times are in minutes. Distances are in kilometers.',
      ['cashier_time','waiter_time','dining_time','delivery_distance','delivery_time','driver_pickup','driver_return_factor','late_minutes'])+
    editorList('menu','Menu and recipes','Add meal')+
    renderIngredientEditor()+
    group('Financial assumptions','Hourly staffing rates, daily fixed amounts and transaction rates are in EGP. Holding is EGP per unit-hour.',
      ['costs'])+'</form>'+
    '<div class="stacked">'+panel('Import or edit JSON',jsonField([],state.config,'Full configuration')+
      '<div class="actions stacked"><button id="apply-json">Apply JSON</button><button id="fresh-json">Refresh JSON from fields</button></div>',
      'Use JSON to add or remove recipe and ingredient keys or to transfer a configuration between machines.')+'</div>';
}

function get(path) {
  return path.reduce((obj,key)=>obj[key],state.config);
}

function set(path,value) {
  const obj=get(path.slice(0,-1));
  obj[path.at(-1)]=value;
}

async function refreshSaved() {
  state.saved=await data('saved?kind=configuration');
}

export function bindConfiguration(render) {
  const editor=document.querySelector('#config-editor');
  editor.onchange=e=>{
    const el=e.target;
    try {
      if(el.dataset.jsonPath) set(JSON.parse(el.dataset.jsonPath),JSON.parse(el.value));
      elifSet(el);
      el.removeAttribute('aria-invalid');
      notice('');
    } catch(error) {
      el.setAttribute('aria-invalid','true');
      notice(error.message,true);
    }
  };
  function elifSet(el) {
    if(!el.name) return;
    const path=JSON.parse(el.name);
    if(path.at(-1)==='kind') {
      const distribution=get(path.slice(0,-1));
      const open=[...editor.querySelectorAll('details')].map(x=>x.open);
      set(path.slice(0,-1),{a:1,b:2,c:3,values:[1,2],weights:[1,1],...distribution,kind:el.value});
      render();
      document.querySelectorAll('#config-editor details').forEach((x,i)=>x.open=open[i]);
    } else {
      set(path,el.type==='number'?(el.value===''?null:el.valueAsNumber):el.type==='checkbox'?el.checked:el.value);
    }
  }
  function pick() {
    const value=document.querySelector('[name=preset]').value;
    if(value.startsWith('preset:')) return {name:value.slice(7),payload:state.presets[value.slice(7)]};
    return state.saved.find(r=>String(r.id)===value.slice(6));
  }
  function replace(config,name='') {
    state.config=structuredClone(config);
    render();
    document.querySelector('[name=name]').value=name;
  }
  document.querySelector('#load-scenario').onclick=()=>{
    const chosen=pick();
    if(!chosen) return notice('Select a configuration first.',true);
    replace(chosen.payload,chosen.name);
    notice('Loaded '+chosen.name+'.');
  };
  document.querySelector('#defaults').onclick=()=>{replace(state.defaults);notice('Restored demonstration settings.');};
  const save=(overwrite,duplicate=false)=>task('Saving configuration…',async()=>{
    const input=document.querySelector('[name=name]').value.trim();
    const chosen=duplicate?pick():null;
    if(duplicate&&!chosen) throw new Error('Select a configuration to duplicate.');
    const name=duplicate&&(!input||input===chosen.name)?chosen.name+' copy':input;
    await data('saved',{name,config:chosen?.payload||state.config,overwrite});
    await refreshSaved();
    replace(chosen?.payload||state.config,name);
  });
  document.querySelector('#save-configuration').onclick=()=>save(false);
  document.querySelector('#update-configuration').onclick=()=>save(true);
  document.querySelector('#duplicate-configuration').onclick=()=>save(false,true);
  document.querySelector('#apply-json').onclick=()=>task('Validating configuration…',async()=>{
    const config=JSON.parse(document.querySelector('[data-json-path="[]"]').value);
    await data('validate',{config});
    replace(config);
  });
  document.querySelector('#fresh-json').onclick=()=>{
    document.querySelector('[data-json-path="[]"]').value=JSON.stringify(state.config,null,2);
  };
  editor.onclick=e=>{
    const {add,remove,index}=e.target.dataset;
    if(!(add||remove)) return;
    const group=e.target.closest('details');
    const order=[...editor.querySelectorAll('details')].indexOf(group);
    if(remove) state.config[remove].splice(Number(index),1);
    if(add==='periods') state.config.periods.push({name:'New period',end:(state.config.periods.at(-1)?.end||0)+60,rate:8,traffic:1});
    if(add==='shifts') state.config.shifts.push({at:0,resource:'chef',count:state.config.system.chef});
    if(add==='menu') state.config.menu.push({...structuredClone(state.defaults.menu[0]),name:'Meal '+(state.config.menu.length+1)});
    render();
    document.querySelectorAll('#config-editor details')[order].open=true;
  };
}
