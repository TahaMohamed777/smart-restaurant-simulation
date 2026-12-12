import {blank,heading,panel,state} from './core.js';

export function reports() {
  const exports=[['metrics','Results CSV'],['events','Event history CSV'],['excel','Financial workbook'],['pdf','Simulation report PDF']];
  const docs=[['PROJECT_REPORT','Academic project report'],['LECTURE_MAPPING','Lecture mapping'],['ARCHITECTURE','System architecture'],
    ['SIMULATION_MODEL','Simulation methodology'],['MATHEMATICAL_FORMULAS','Formula reference'],['TESTING_GUIDE','Testing and validation'],['USER_GUIDE','User guide']];
  return heading('Reports and documentation','Export the current run and read the project documentation.')+
    '<div class="grid two">'+panel('Export run evidence',state.run?
      '<div class="actions">'+exports.map(([k,n])=>'<button data-export="'+k+'">'+n+'</button>').join('')+'</div>':
      blank('Run a simulation to enable exports.'))+
    panel('Project documentation','<ul class="doc-links">'+docs.map(([k,n])=>
      '<li><a href="./docs/'+k+'.md" target="_blank" rel="noopener">'+n+'</a></li>').join('')+'</ul>')+'</div>';
}
