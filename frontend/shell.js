const $ = selector => document.querySelector(selector);
const VIEW_NAMES = {trace:'Evidence Trace',library:'Sources',workspace:'Research desk',map:'Evidence atlas',graph:'Provenance graph',chemistry:'Molecule lab',evaluation:'Validation'};
const STAGES = {source:['Source','Read the source'],identity:['Identity','Compare plant identities'],question:['Search','Search the literature'],evidence:['Studies','Review linked studies'],review:['Notebook','Research notebook']};
let actions, analysis, currentView='library', currentStage='source';

export function sourceMetadata(source){
  const licence={PUBLIC_DOMAIN:'Public domain',PUBLIC_DOMAIN_HISTORICAL_TEXT:'Public domain',USER_RIGHTS_UNVERIFIED:'Rights unverified'}[source.licence]||source.licence;
  return [source.date?'Edition '+source.date:source.id==='user-provided'?null:'Undated',licence].filter(Boolean).join(' · ');
}

export function selectTask(group,page){
  document.querySelectorAll('[data-task-group]').forEach(node=>{if(node.dataset.taskGroup===group)node.hidden=node.dataset.taskPanel!==page;});
  document.querySelectorAll('[data-task]').forEach(button=>{if(button.dataset.task===group)button.setAttribute('aria-pressed',String(button.dataset.taskPage===page));});
  if(group==='input'&&$('#case-dialog .dialog-actions'))$('#case-dialog .dialog-actions').hidden=['compare','snapshot'].includes(page);
  if(group==='input')actions?.switchInputMode(page);
}

export function openInput(page='chapter'){
  actions.showView('workspace');
  selectTask('input',page);
  const dialog=$('#case-dialog');if(!dialog.open)dialog.showModal();
  requestAnimationFrame(()=>$(page==='custom'?'#input-source-title':page==='snapshot'?'#search':page==='compare'?'#compare-a':'#passage').focus());
}

export function closeInput(){if($('#case-dialog').open)$('#case-dialog').close();}

export function syncShell({view,stage,record,health}={}){
  const changed=(view&&view!==currentView)||(stage&&stage!==currentStage);
  if(view)currentView=view;
  if(stage)currentStage=stage;
  if(record)analysis=record;
  const label=VIEW_NAMES[currentView]||'Explore';
  document.body.dataset.view=currentView;
  $('#view-heading').textContent=currentView==='workspace'?label+' / '+STAGES[currentStage][0]:label;
  document.title=(currentView==='workspace'?STAGES[currentStage][0]:label)+' · FoliaTrace';
  $('#view-workspace').dataset.stage=currentStage;
  $('#case-desk h2').textContent=currentStage==='source'&&analysis?analysis.source.title:STAGES[currentStage][1];
  $('#source-context').hidden=!analysis||!['workspace','graph'].includes(currentView);
  if(health){
    for(const [id,value] of [['collection-passages',health.passages],['collection-abstracts',health.abstracts_available],['collection-papers',health.papers]])$('#'+id).textContent=typeof value==='number'?value.toLocaleString():'—';
  }
  if(view){document.body.classList.remove('nav-open');$('#menu-toggle').setAttribute('aria-expanded','false');setNavigationAvailability();}
  if(changed)window.scrollTo({top:0,behavior:'auto'});
}

export function layoutSourceRecord(record){
  const heading=document.createElement('div');heading.className='source-record-heading';
  const body=document.createElement('div');body.className='source-record-body';
  for(const child of [...record.children]){
    if(child.classList.contains('knowledge-card-head')||child.classList.contains('preparations'))heading.append(child);
    else body.append(child);
  }
  record.append(heading,body);
}

function setNavigationAvailability(){
  const mobile=matchMedia('(max-width: 800px)').matches;
  $('#app-sidebar').inert=mobile&&!document.body.classList.contains('nav-open');
}

export function mountShell(callbacks){
  actions=callbacks;
  $('.brand').addEventListener('click',event=>{event.preventDefault();actions.showView('trace');});
  $('#case-dialog').addEventListener('close',()=>actions.inputClosed());
  for(const button of document.querySelectorAll('[data-task]'))button.addEventListener('click',()=>selectTask(button.dataset.task,button.dataset.taskPage));
  for(const button of document.querySelectorAll('[data-open-stage]'))button.addEventListener('click',()=>actions.showTab('tab-'+button.dataset.openStage,true));
  for(const button of document.querySelectorAll('[data-close-dialog]'))button.addEventListener('click',()=>$('#'+button.dataset.closeDialog).close());
  $('#new-case').addEventListener('click',()=>openInput());
  $('#global-search').addEventListener('click',()=>{actions.showView('library');$('#library-query').focus();});
  $('#menu-toggle').addEventListener('click',()=>{const open=document.body.classList.toggle('nav-open');$('#menu-toggle').setAttribute('aria-expanded',String(open));setNavigationAvailability();if(open)$('#app-sidebar .view-tab[aria-current]').focus();});
  document.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&document.body.classList.contains('nav-open')){document.body.classList.remove('nav-open');$('#menu-toggle').setAttribute('aria-expanded','false');setNavigationAvailability();$('#menu-toggle').focus();}
    if(event.key==='/'&&!event.altKey&&!event.ctrlKey&&!event.metaKey&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName)&&!document.querySelector('dialog[open]')){event.preventDefault();$('#global-search').click();}
  });
  document.addEventListener('click',event=>{if(document.body.classList.contains('nav-open')&&!event.target.closest('#app-sidebar,#menu-toggle')){document.body.classList.remove('nav-open');$('#menu-toggle').setAttribute('aria-expanded','false');setNavigationAvailability();}});
  matchMedia('(max-width: 800px)').addEventListener('change',setNavigationAvailability);setNavigationAvailability();
  $('#source-context').addEventListener('click',()=>{
    if(!analysis)return;
    $('#context-title').textContent=analysis.source.title;
    $('#context-meta').textContent=sourceMetadata(analysis.source);
    $('#context-provenance').textContent=analysis.source.context||'';
    $('#context-provenance').closest('details').hidden=!analysis.source.context;
    $('#context-wording').textContent=analysis.input;
    $('#context-dialog').showModal();
  });
  $('#context-open-source').addEventListener('click',()=>{$('#context-dialog').close();actions.showView('workspace');actions.showTab('tab-source',true);selectTask('source','read');});
}
