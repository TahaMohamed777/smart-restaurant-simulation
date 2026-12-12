const storageKey = 'mise-pages-configurations:' + new URL('.', import.meta.url).pathname;
const pending = new Map();
let worker;
let sequence = 0;
export const staticMode = Boolean(document.querySelector('meta[name="mise-deployment"][content="pages"]'));

async function dispatch(path, body) {
  if (!worker) {
    worker = new Worker(new URL('./pages-worker.js', import.meta.url));
    worker.onmessage = ({ data }) => {
      const request = pending.get(data.id);
      if (!request) return;
      pending.delete(data.id);
      if (data.error) request.reject(new Error(data.error));
      else request.resolve(data);
    };
    worker.onerror = () => {
      for (const { reject } of pending.values()) reject(new Error('The browser simulation worker could not start.'));
      pending.clear();
      worker.terminate();
      worker = null;
    };
  }
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, {resolve, reject});
    worker.postMessage({id, path, body});
  });
}

function jsonResponse(value) {
  return new Response(JSON.stringify(value), {headers:{'Content-Type':'application/json'}});
}

export async function staticApi(path,body) {
  if (path.startsWith('saved?')) {
    return jsonResponse(JSON.parse(localStorage.getItem(storageKey) || '[]'));
  }
  if (path === 'saved') {
    const name = body.name.trim();
    if (!name || name.length > 100) throw new Error('Configuration names must contain 1–100 characters.');
    const { value } = await dispatch('validate',body);
    const configurations = JSON.parse(localStorage.getItem(storageKey) || '[]');
    const existing = configurations.find(entry => entry.name === name);
    if (existing && !body.overwrite) throw new Error('This name already exists. Choose another name or use Update named.');
    const id = existing?.id ?? Math.max(0,...configurations.map(entry=>entry.id))+1;
    const entry = {id,name,payload:value,saved_at:new Date().toISOString()};
    const updated = configurations.filter(record=>record.id!==id).concat(entry).sort((a,b)=>a.name.localeCompare(b.name));
    localStorage.setItem(storageKey,JSON.stringify(updated));
    return jsonResponse(entry);
  }
  const result = await dispatch(path, body);
  if (!result.bytes) return jsonResponse(result.value);
  return new Response(result.bytes,{headers:{
    'Content-Type':result.contentType,
    'Content-Disposition':'attachment; filename="'+result.filename+'"',
  }});
}
