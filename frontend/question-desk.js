const PREFIX='foliatrace.question.v2.';
const memory=new Map();
const cleanTitle=s=>String(s||'Untitled publication').replace(/<\/?(?:i|b|em|strong|sup|sub)>/gi,'');
function validResult(r,source){
  const pool=p=>p&&Array.isArray(p.pool_ids)&&p.pool_ids.length<=60&&p.pool_ids.every(x=>typeof x==='string')&&Array.isArray(p.ai_ranked_ids)&&['ai','keyword'].every(k=>Array.isArray(p[k])&&p[k].length<=10&&p[k].every(x=>x&&typeof x.id==='string'&&typeof x.abstract==='string'&&typeof x.title==='string'&&Array.isArray(x.publication_types)&&x.publication_types.every(t=>typeof t==='string')&&(!x.named_candidates||(Array.isArray(x.named_candidates)&&x.named_candidates.every(t=>t&&typeof t.id==='string'&&typeof t.name==='string')))));
  return r&&typeof r.question==='string'&&r.question.length<=500&&r.source_wording===source&&
    typeof r.scope==='string'&&typeof r.model==='string'&&typeof r.source_title==='string'&&Array.isArray(r.shared_pool_ids)&&
    Array.isArray(r.branches)&&r.branches.length>0&&r.branches.length<=2&&r.branches.every(b=>
      typeof b.name==='string'&&pool(b)&&(!b.unconfirmed_name_leads||pool(b.unconfirmed_name_leads)));
}
function download(text,type,name){const url=URL.createObjectURL(new Blob([text],{type})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function markdown(r,notes,status){
  const excluded=new Set(status?.excluded_ids||[]);
  const visible=pool=>status?(pool.ai.length?pool.ai:pool.keyword).filter(p=>!excluded.has(p.id)):[];
  const lines=['# '+r.question,'','Source: '+r.source_title,'','Reader notes.', '',status?'Current local withdrawal list applied.':'Publication status unavailable; saved reading lists withheld.',''];
  for(const b of r.branches){lines.push('## '+b.name,'');
    for(const [scope,pool] of [['species-name',b],['unconfirmed-common-name',b.unconfirmed_name_leads]]){
      if(!pool)continue;
      lines.push('### '+scope,'');
      for(const p of visible(pool)){const n=notes[b.taxon_id+'::'+scope+'::'+p.id];
        lines.push('- '+cleanTitle(p.title)+' ('+(p.year||'year unknown')+')', '  '+(p.url||p.doi||p.id),
          '  Reading decision: '+(n?.decision||'Not reviewed'),...(n?.text?['  Reader note: '+n.text]:[]));}
      lines.push('');
    }
  }
  const displayed=new Set(r.branches.flatMap(b=>[b,b.unconfirmed_name_leads].filter(Boolean).flatMap(visible)).map(p=>p.id));
  const retained=Object.values(notes).filter(n=>n&&typeof n.paper_id==='string'&&!displayed.has(n.paper_id));
  if(retained.length){lines.push('## Archived notes outside current reading lists','');for(const n of retained)lines.push('- '+(n.title||n.paper_id),'  '+n.decision+': '+n.text,'  '+(n.url||n.paper_id));}
  lines.push('## Original source','',r.source_wording,'','## Scope','',r.scope,'','Model manifest: '+r.model_manifest_sha256);
  return lines.join('\n');
}

export function questionDesk(host,analysis,{api,recorded,useInBrief,selectSourceName}){
  if(host.dataset.run===analysis.run_id)return;
  host._questionAbort?.abort();host.dataset.run=analysis.run_id;host.replaceChildren();
  const groups=analysis.identity_counterfactuals.filter(g=>g.branches.length);
  host.hidden=recorded||!groups.length;if(host.hidden)return;
  const key=PREFIX+(analysis.case_source_key||analysis.run_id);
  const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  let cached=memory.get(key),saved=null,notes={},busy=false,storageOK=true,controller,publicationStatus=null,publicationCheckFailed=false;
  try{if(!cached){const raw=localStorage.getItem(key);if(raw&&raw.length<1500000)cached=JSON.parse(raw);}}catch{storageOK=false;}
  if(validResult(cached?.result,analysis.input)){saved=cached.result;notes=cached.notes&&typeof cached.notes==='object'?cached.notes:{};}
  const form=node('form'),label=node('label','Your research question · English'),input=node('textarea');
  input.rows=2;input.minLength=5;input.maxLength=500;input.required=true;input.name='research-question';input.setAttribute('aria-label','Your research question');input.placeholder='For example: How do German and Roman chamomile differ?';label.append(input);
  const controls=node('div',undefined,'question-controls');
  const select=title=>{const l=node('label',title),s=node('select');s.setAttribute('aria-label',title);l.append(s);controls.append(l);return s;};
  const name=select('Source name'),first=select('Candidate plant'),second=select('Compare with');
  const addOption=(s,value,text)=>{const o=node('option',text);o.value=value;s.append(o);};
  groups.forEach(g=>addOption(name,g.key,g.label));
  function populate(){const g=groups.find(g=>g.key===name.value);first.replaceChildren();second.replaceChildren();addOption(second,'','One plant only');g.branches.forEach(b=>{addOption(first,b.taxon_id,b.name);addOption(second,b.taxon_id,b.name);});if(g.branches.length>1)second.value=g.branches[1].taxon_id;}
  name.addEventListener('change',()=>{populate();selectSourceName?.(name.value);});populate();
  const submit=node('button','Find reading candidates');submit.type='submit';
  const cancel=node('button','Stop waiting','quiet');cancel.type='button';cancel.hidden=true;cancel.addEventListener('click',()=>controller?.abort());
  const actions=node('div',undefined,'row');actions.append(submit,cancel);
  const state=node('p','','hint');state.setAttribute('role','status');
  const storage=node('p',undefined,'hint question-storage');storage.setAttribute('role','status');
  const output=node('div',undefined,'question-results');
  const toolbar=node('div',undefined,'question-tools');toolbar.hidden=true;
  const report=node('button','Download reading notes','quiet'),json=node('button','Comparison JSON','text-action'),brief=node('button','Use question in brief','quiet');
  for(const b of [report,json,brief])b.type='button';toolbar.append(report,json,brief);
  const conflict=node('div',undefined,'question-brief-conflict');
  const expanded=node('section',undefined,'question-composer');expanded.setAttribute('aria-label','Your question and candidate plants');expanded.append(form);
  actions.append(storage);form.append(label,controls,actions,state);host.append(expanded,toolbar,conflict,output);
  const payload=()=>({result:saved,notes,draft:{question:input.value,name_key:name.value,taxon_ids:[first.value,...(second.value?[second.value]:[])]},saved_at:new Date().toISOString()});
  function persist(){
    const value=payload();memory.set(key,value);
    try{
      const text=JSON.stringify(value);if(text.length>1400000)throw new Error('size');localStorage.setItem(key,text);
      storageOK=true;
    }catch{storageOK=false;}
    const storageMessage=storageOK?'Saved in this browser.':'Browser storage is unavailable. Download your notes to keep them.';
    if(storage.textContent!==storageMessage)storage.textContent=storageMessage;
  }
  const restoreDraft=d=>{if(!d||typeof d.question!=='string'||d.question.length>500)return;input.value=d.question;if(groups.some(g=>g.key===d.name_key)){name.value=d.name_key;populate();const choices=groups.find(g=>g.key===name.value).branches.map(b=>b.taxon_id);if(Array.isArray(d.taxon_ids)&&choices.includes(d.taxon_ids[0])){first.value=d.taxon_ids[0];second.value=choices.includes(d.taxon_ids[1])?d.taxon_ids[1]:'';}}};
  restoreDraft(cached?.draft);
  if(!input.value&&analysis.case_note?.question)input.value=analysis.case_note.question;
  form.addEventListener('input',()=>{persist();if(saved)state.textContent='Results still show “'+saved.question+'”. Search to update.';});
  form.addEventListener('change',persist);
  host._questionSourceName=()=>name.value;
  host._selectQuestionName=selected=>{if(name.value===selected||!groups.some(g=>g.key===selected))return;if(busy)controller?.abort();name.value=selected;populate();persist();if(saved)state.textContent='The selected source name changed. Earlier results still belong to '+(groups.find(g=>g.key===saved.name_key)?.label||saved.name_key)+'. Search again to update them.';};
  report.addEventListener('click',()=>download(markdown(saved,notes,publicationStatus),'text/markdown','foliatrace-reading-notes.md'));
  json.addEventListener('click',()=>download(JSON.stringify({...saved,current_publication_status:publicationStatus,ranking_snapshot_policy:'Original saved ranking snapshot, not a current recommendation. Sources in current_publication_status.excluded_ids are hidden from the reading view. An absent current status requires rechecking.',reader_notes:notes,reader_note_policy:'Reader-authored decisions; not AI assessments or the saved research conclusion.'},null,2),'application/json','foliatrace-question-comparison.json'));
  function useQuestion(replace=false){if(!saved||!useInBrief)return;const result=useInBrief(saved.question,replace);conflict.replaceChildren(node('p',result.message,'hint'));if(result.conflict){const button=node('button','Use this question; keep the previous draft','quiet');button.type='button';button.addEventListener('click',()=>useQuestion(true));conflict.append(button);}}
  brief.addEventListener('click',()=>useQuestion());
  function paperCard(p,b,scope,rank){
    const card=node('article',undefined,'question-paper'),head=node('div',undefined,'question-paper-heading');
    head.append(node('span',String(rank),'question-rank'),node('h5',cleanTitle(p.title)));card.append(head);
    const types=[...new Set((p.publication_types||[]).filter(t=>!['Journal Article','research-article','review-article'].includes(t)))];
    const labels=node('div',undefined,'publication-labels');labels.append(node('span',scope==='unconfirmed-common-name'?'Species unconfirmed':'Scientific name mentioned','publication-label '+(scope==='unconfirmed-common-name'?'unconfirmed':'named')));card.append(labels);
    card.append(node('p',String(p.year||'Year unavailable')+(types.length?' · '+types.join(', '):''),'meta'));
    if(scope==='unconfirmed-common-name'){
      const named=(p.named_candidates||[]).filter(t=>t.id!==b.taxon_id).map(t=>t.name);
      if(named.length)card.append(node('p','Names '+named.join(' and ')+'. Species unconfirmed for '+b.name+'.','question-caution'));
    }else if((p.named_candidates||[]).length>1)card.append(node('p','Both selected species mentioned.','question-caution'));
    if(types.some(t=>/protocol/i.test(t))||/\bprotocol\b/i.test(p.title))card.append(node('p','Study protocol.','question-caution'));
    const full=node('details');full.append(node('summary','Read original abstract'),node('blockquote',p.abstract));card.append(full);
    if(p.url){try{const u=new URL(p.url);if(['https:','http:'].includes(u.protocol)){const a=node('a','Open publication ↗');a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';card.append(a);}}catch{}}
    const noteKey=b.taxon_id+'::'+scope+'::'+p.id;
    const n=notes[noteKey]||{},review=node('details',undefined,'question-reading-note');review.open=Boolean(n.text||n.decision);review.append(node('summary',n.decision?'Your reading decision: '+n.decision:'Record a reading decision'));
    const dl=node('label','For this question'),choice=node('select');choice.setAttribute('aria-label','For this question');for(const value of ['Not reviewed','Keep as a lead','Needs a closer read','Not relevant to this question'])addOption(choice,value,value);choice.value=['Not reviewed','Keep as a lead','Needs a closer read','Not relevant to this question'].includes(n.decision)?n.decision:'Not reviewed';dl.append(choice);
    const nl=node('label','Your note'),text=node('textarea');text.rows=2;text.maxLength=800;text.value=typeof n.text==='string'?n.text.slice(0,800):'';nl.append(text);
    const save=()=>{notes[noteKey]={decision:choice.value,text:text.value,paper_id:p.id,title:cleanTitle(p.title),url:p.url,abstract_sha256:p.abstract_sha256,taxon_id:b.taxon_id,scope};review.firstElementChild.textContent='Your reading decision: '+choice.value;persist();};choice.addEventListener('change',save);text.addEventListener('input',save);review.append(dl,nl);card.append(review);return card;
  }
  function draw(result){
    output.replaceChildren();toolbar.hidden=false;conflict.replaceChildren();
    const title=node('div',undefined,'question-result-heading');title.append(node('h3',result.question),node('p','Source name: '+(groups.find(g=>g.key===result.name_key)?.label||result.name_key),'hint'));const edit=node('button','Edit question','text-action');edit.type='button';edit.addEventListener('click',()=>{expanded.scrollIntoView({block:'start'});input.focus({preventScroll:true});});title.append(edit,toolbar);output.append(title);
    if(result.code_fingerprint&&result.code_fingerprint!==analysis.code_fingerprint)output.append(node('p','Earlier build: rerun to refresh this list.','question-caution'));

    const excluded=new Set(publicationStatus?.excluded_ids||[]);
    const visible=(pool,kind)=>publicationStatus?pool[kind].filter(p=>!excluded.has(p.id)):[];
    const removed=new Set(result.branches.flatMap(b=>[b,b.unconfirmed_name_leads].filter(Boolean).flatMap(p=>p.pool_ids)).filter(id=>excluded.has(id)));
    if(!publicationStatus)output.append(node('p',publicationCheckFailed?'Publication status unavailable. Saved lists are withheld; notes remain below.':'Checking publication status…',publicationCheckFailed?'question-caution publication-status-failed':'hint publication-status-pending'));
    if(removed.size)output.append(node('p',removed.size+' withdrawn records hidden. Rerun to update ranks; notes are retained below.','question-caution publication-withdrawal'));
    const branches=node('div',undefined,'question-branches'),displayedKeys=new Set();
    for(const b of result.branches){
      const column=node('section',undefined,'question-branch');column.append(node('h4',b.name),node('p','Search snapshot: '+b.pool_size+' abstracts with species names · '+b.missing_abstract_records+' records lack abstracts','hint'));
      if(b.pool_truncated)column.append(node('p','Only '+b.pool_size+' of '+b.available_abstracts+' abstracts entered this comparison.','question-caution'));
      const poolSummary=node('details');poolSummary.append(node('summary','Search scope'),node('p',b.common_name_only_records_excluded+' common-name records are kept separate. Both rankers receive the same '+b.pool_size+' species-name abstracts.','hint'));column.append(poolSummary);
      if(b.ai_status==='UNAVAILABLE')column.append(node('p','AI unavailable. Showing keyword results.','question-caution'));
      if(b.low_relevance_warning)column.append(node('p','Weak match. Try a more specific question.','question-caution weak-match'));
      const primary=visible(b,b.ai.length?'ai':'keyword');
      column.append(node('p',b.ai.length?'AI reading order':'Keyword reading order','kicker'));
      if(!primary.length&&publicationStatus)column.append(node('p','No active abstract in this saved list.','hint'));
      primary.forEach((p,i)=>{displayedKeys.add(b.taxon_id+'::species-name::'+p.id);column.append(paperCard(p,b,'species-name',i+1));});
      if(b.ai.length){const baseline=node('details',undefined,'question-baseline');baseline.append(node('summary','Compare keyword order · same abstracts'));visible(b,'keyword').forEach((p,i)=>{const moved=primary.findIndex(x=>x.id===p.id);if(moved<0){displayedKeys.add(b.taxon_id+'::species-name::'+p.id);baseline.append(paperCard(p,b,'species-name',i+1));}else{const row=node('details',undefined,'question-baseline-row');row.append(node('summary',`${i+1}. ${cleanTitle(p.title)}`),node('p','AI position '+(moved+1),'hint'),node('blockquote',p.abstract));baseline.append(row);}});column.append(baseline);}
      const u=b.unconfirmed_name_leads;
      if(u?.pool_size){const leads=node('details',undefined,'question-unconfirmed');leads.append(node('summary','Species-unconfirmed leads ('+u.pool_size+')'),node('p','Common-name matches; species unconfirmed.','hint'));if(u.low_relevance_warning)leads.append(node('p','Weak match to this question.','question-caution'));if(u.pool_truncated)leads.append(node('p',u.pool_size+' of '+u.available_abstracts+' available abstracts are included.','hint'));visible(u,u.ai.length?'ai':'keyword').forEach((p,i)=>{displayedKeys.add(b.taxon_id+'::unconfirmed-common-name::'+p.id);leads.append(paperCard(p,b,'unconfirmed-common-name',i+1));});column.append(leads);}
      branches.append(column);
    }
    output.append(branches);
    const retained=Object.entries(notes).filter(([key,n])=>!displayedKeys.has(key)&&n&&typeof n.text==='string');
    if(retained.length){const box=node('details',undefined,'question-archived-notes');box.append(node('summary','Retained notes outside these reading lists ('+retained.length+')'));for(const [,n] of retained)box.append(node('h5',n.title||n.paper_id),node('p',n.decision+': '+n.text));output.append(box);}
    if(result.branches.length===2)output.append(node('p',result.shared_pool_ids.length+' publications shared by both species-name pools.','hint'));
    const limits=node('details',undefined,'question-method');limits.append(node('summary','Search method'),node('p','BM25 selects up to '+result.pool_limit_per_branch+' local abstracts per plant; the cross-encoder reranks the same pool. Common-name leads are ranked separately.'),node('p','Weak-match flag: top model logit below −3; all candidates remain listed.','hint'),node('p',result.model+' · '+result.elapsed_seconds+' seconds · full orders and hashes in Comparison JSON.','hint'));output.append(limits);
  }
  if(saved){draw(saved);storage.textContent='Saved comparison restored.';state.textContent='';}
  else if(cached?.draft)storage.textContent='Your draft question was restored on this device.';
  form.addEventListener('submit',async e=>{
    e.preventDefault();if(busy)return;const ids=[first.value,...(second.value?[second.value]:[])];
    if(new Set(ids).size!==ids.length){state.textContent='Choose different candidate plants, or select one plant only. Earlier results and notes are preserved.';return;}
    controller=new AbortController();host._questionAbort=controller;const timer=setTimeout(()=>controller.abort(),90000);busy=true;submit.disabled=true;cancel.hidden=false;for(const c of [input,name,first,second])c.disabled=true;
    state.textContent='Finding and ranking local abstracts…';
    try{
      const r=await api('/api/analyses/'+encodeURIComponent(analysis.run_id)+'/question-search',{method:'POST',headers:{'Content-Type':'application/json'},signal:controller.signal,body:JSON.stringify({question:input.value,name_key:name.value,taxon_ids:ids})});
      if(host.dataset.run!==analysis.run_id)return;
      if(!validResult(r,analysis.input))throw new Error('The comparison response was incomplete. Please retry.');
      // Preserve the prior question and its notes separately, never transfer
      // relevance judgements to a different question or silently erase them.
      if(saved&&(saved.question!==r.question||saved.name_key!==r.name_key||saved.branches.map(b=>b.taxon_id).join()!==r.branches.map(b=>b.taxon_id).join())){
        prior={...payload(),draft:{question:saved.question,name_key:saved.name_key,taxon_ids:saved.branches.map(b=>b.taxon_id)}};archive(prior);memory.set(key+'.previous',prior);try{localStorage.setItem(key+'.previous',JSON.stringify(prior));}catch{}notes={};previous.hidden=false;
      }
      publicationStatus=r.publication_status;publicationCheckFailed=false;saved=r;draw(r);persist();drawHistory();state.textContent='Reading list ready.';requestAnimationFrame(()=>output.scrollIntoView({block:'start',behavior:'auto'}));
    }catch(error){if(host.dataset.run===analysis.run_id)state.textContent=(error.name==='AbortError'?'Stopped waiting. The local model may finish its current call.':error.message)+(saved?' Previous results kept.':' Draft kept.');}
    finally{clearTimeout(timer);busy=false;submit.disabled=false;cancel.hidden=true;for(const c of [input,name,first,second])c.disabled=false;}
  });
  const previous=node('button','Recover previous question and notes','text-action');previous.type='button';
  let prior=memory.get(key+'.previous');try{if(!prior){const raw=localStorage.getItem(key+'.previous');if(raw&&raw.length<1500000)prior=JSON.parse(raw);}}catch{}
  previous.hidden=!validResult(prior?.result,analysis.input);host.append(previous);
  previous.addEventListener('click',()=>{if(!validResult(prior?.result,analysis.input))return;const current={...payload(),draft:{question:saved.question,name_key:saved.name_key,taxon_ids:saved.branches.map(b=>b.taxon_id)}};archive(current);saved=prior.result;notes=prior.notes||{};restoreDraft(prior.draft);selectSourceName?.(name.value);prior=current;memory.set(key+'.previous',prior);try{localStorage.setItem(key+'.previous',JSON.stringify(prior));}catch{}draw(saved);persist();drawHistory();});
  const history=new Map(),historyBox=node('details',undefined,'question-history');
  function archive(value){if(!validResult(value?.result,analysis.input))return;const id=key+'.history.'+JSON.stringify([value.result.name_key,value.result.question,value.result.branches.map(b=>b.taxon_id)]);history.set(id,value);memory.set(id,value);try{localStorage.setItem(id,JSON.stringify(value));}catch{storageOK=false;}}
  for(const [id,value] of memory)if(id.startsWith(key+'.history.')&&validResult(value?.result,analysis.input))history.set(id,value);
  try{for(const id of Object.keys(localStorage).filter(k=>k.startsWith(key+'.history.'))){const raw=localStorage.getItem(id);if(raw?.length<1500000){const value=JSON.parse(raw);if(validResult(value?.result,analysis.input))history.set(id,value);}}}catch{}
  function drawHistory(){historyBox.replaceChildren();historyBox.hidden=!history.size;if(!history.size)return;historyBox.append(node('summary','Earlier questions on this source ('+history.size+')'));for(const value of [...history.values()].sort((a,b)=>(b.saved_at||'').localeCompare(a.saved_at||''))){const b=node('button',value.result.question,'text-action');b.type='button';b.addEventListener('click',()=>{if(saved)archive({...payload(),draft:{question:saved.question,name_key:saved.name_key,taxon_ids:saved.branches.map(b=>b.taxon_id)}});saved=value.result;notes=value.notes||{};restoreDraft(value.draft);selectSourceName?.(name.value);draw(saved);persist();drawHistory();});historyBox.append(b);}const all=node('button','Download all saved questions','quiet');all.type='button';all.addEventListener('click',()=>{const entries=[...history.values(),...(saved?[payload()]:[])];download(JSON.stringify({format:'FOLIATRACE_QUESTION_HISTORY_V1',scope:'Saved reader questions and notes. Inspection backup, not an editable research-handoff import.',entries},null,2),'application/json','foliatrace-question-history.json');});historyBox.append(all);}
  host.append(historyBox);drawHistory();
  api('/api/publications/status').then(status=>{if(host.dataset.run!==analysis.run_id)return;if(!status||!Array.isArray(status.excluded_ids)||!status.excluded_ids.every(id=>typeof id==='string'))throw new Error('Invalid publication status');publicationStatus=status;if(saved)draw(saved);}).catch(()=>{if(host.dataset.run!==analysis.run_id)return;publicationCheckFailed=true;if(saved)draw(saved);});
}
