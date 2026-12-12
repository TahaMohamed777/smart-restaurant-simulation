const CDN = 'https://cdn.jsdelivr.net/pyodide/v0.29.4/full/';
let ready;
async function initialize() {
  importScripts(CDN+'pyodide.js');
  const response = await fetch(new URL('./simulation-engine.zip',self.location.href));
  if (!response.ok) throw new Error('Could not download the simulation engine.');
  const runtime = await loadPyodide({indexURL:CDN});
  runtime.unpackArchive(await response.arrayBuffer(),'zip',{extractDir:'/mise'});
  runtime.runPython("import sys; sys.path.insert(0, '/mise'); from frontend.pages_api import execute");
  return runtime;
}

let queue = Promise.resolve();
self.onmessage = ({data}) => {
  queue = queue.then(async () => {
    const {id,path,body} = data;
    try {
      if (!ready) ready=initialize().catch(error=>{ready=null;throw error;});
      const runtime=await ready;
      if(path==='export'&&['pdf','excel'].includes(body.kind)) await runtime.loadPackage('micropip');
      runtime.globals.set('request_json',JSON.stringify({path,body}));
      try {
        const output=JSON.parse(await runtime.runPythonAsync('await execute(request_json)'));
        if (output.base64) {
          const bytes=Uint8Array.from(atob(output.base64),ch=>ch.charCodeAt(0));
          delete output.base64;
          self.postMessage({id,...output,bytes},[bytes.buffer]);
        } else {
          self.postMessage({id,...output});
        }
      } finally {
        runtime.globals.delete('request_json');
      }
    } catch(error) {
      self.postMessage({id,error:error.message});
    }
  });
};
