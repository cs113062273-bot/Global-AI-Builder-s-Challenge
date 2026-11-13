"""Export approved pipeline records for an explicitly read-only hosted explorer."""
import shutil
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, write_json, read_json, now
from src.pipeline import Pipeline
from src.graph.store import GraphStore
import tempfile


def main():
    project=ROOT/'sites'/'foliatrace-demo';dist=project/'dist'
    assets=dist/'assets';snapshots=dist/'snapshots'
    # Remove obsolete generated records, after verifying the exact workspace targets.
    # A rebuild must not retain a previous local review snapshot at an old run URL.
    for directory in (assets,snapshots):
        resolved=directory.resolve()
        if resolved.parent != dist.resolve() or not resolved.is_relative_to(project.resolve()):
            raise ValueError('Generated directory is outside the intended Site')
        if directory.exists():shutil.rmtree(directory)
    assets.mkdir(parents=True,exist_ok=True);snapshots.mkdir(parents=True,exist_ok=True)
    for name in ['style.css','app.js']:shutil.copy2(ROOT/'frontend'/name,assets/name)
    html=(ROOT/'frontend'/'index.html').read_text(encoding='utf-8')
    html=html.replace('src="/assets/app.js"','src="/assets/recorded-api.js"')
    if 'src="/assets/recorded-api.js"' not in html:raise ValueError('Recorded adapter is missing from HTML')
    html=html.replace('<a class="view-link" id="api-link" href="/docs">API</a>','<a class="view-link" href="/snapshots/manifest.json">Run manifest</a>')
    if 'Run manifest' not in html:raise ValueError('API link marker missing from HTML')
    html=html.replace('<main id="main">','<div class="recorded-banner"><strong>READ-ONLY PIPELINE RECORDS</strong> · These source-backed results were computed by the local research system. This hosted view does not run new analyses or fresh citation checks. <a href="/DATA-NOTICE.md">Data attribution</a> · <a href="/source.zip">Download source</a></div><main id="main">',1)
    (dist/'index.html').write_text(html,encoding='utf-8')
    with (assets/'style.css').open('a',encoding='utf-8') as f:f.write('\n.recorded-banner{background:#e8dfc8;padding:14px 28px;color:#513b18;font-size:13px;text-align:center}\n')
    # A public build must not copy private local researcher reviews into the site.
    temporary=tempfile.TemporaryDirectory(prefix='foliatrace-public-')
    p=Pipeline(store=GraphStore(Path(temporary.name)/'public.sqlite'))
    passages=[x for x in p.passages if x['title'] in ('CAMOMILE.','MINT.','FEVERFEW OR FEATHERFEW.','THYME.')]
    passages += [x for x in p.extra_passages if x['title'] in ('CHAMOMILE.', 'FEVERFEW.', 'THYME.')]
    passages += [x for x in p.extra_passages if x['title'] == 'SAGE.']
    mapping={}
    import src.api.app as api_module
    api_module.pipeline=lambda:p
    for passage in passages:
        result=p.analyze(passage['title']+'\n\n'+passage['text'],source={k:v for k,v in passage.items() if k!='text'},method='bm25',persist=True)
        result=api_module.get_run(result['run_id'])
        mapping[passage['id']]=result['run_id']
        write_json(snapshots/(result['run_id']+'.json'),result)
        exports=snapshots/'exports';exports.mkdir(exist_ok=True)
        for format,ext in [('brief','md'),('json','json'),('csv','csv'),('graph','graph.json'),('bibtex','bib')]:
            response=api_module.export(result['run_id'],format)
            (exports/(result['run_id']+'.'+ext)).write_bytes(response.body)
    write_json(snapshots/'passages.json',passages)
    write_json(snapshots/'manifest.json',{'created_at':now(),'mode':'READ_ONLY_RECORDED_PIPELINE','mapping':mapping,'guided_case_count':6,'snapshot_sha256':p.snapshot,'code_fingerprint':p.code_fingerprint,'health':{**api_module.health(),'mode':'READ_ONLY_RECORDED_PIPELINE'}})
    comparisons={}
    for left,right in [('CAMOMILE.','CHAMOMILE.'),('FEVERFEW OR FEATHERFEW.','FEVERFEW.'),('THYME.','THYME.')]:
        a=next(x for x in passages if x['title']==left and not x.get('collection'))
        b=next(x for x in passages if x['title']==right and x.get('collection'))
        ids=[a['id'],b['id']]
        comparisons['|'.join(sorted(ids))]=api_module.compare_sources(api_module.ComparisonRequest(passage_ids=ids))
    write_json(snapshots/'comparisons.json',comparisons)
    write_json(snapshots/'chemistry.json',api_module.chemical_snapshot())
    write_json(snapshots/'corpus.json',api_module.historical_corpus())
    (snapshots/'corpus.csv').write_bytes(api_module.historical_corpus(format='csv').body)
    write_json(snapshots/'search-index.json',[{'kind':'HistoricalSource','id':x['id'],'label':x['title'],'text':x['title']+' '+x['text'],'url':x['url']} for x in passages]+[{'kind':'Publication','id':x['id'],'label':x['title'],'text':x['title']+' '+x['abstract'],'url':x['url']} for x in p.papers]+[{'kind':'ModernTaxon','id':x['id'],'label':x['name'],'text':x['name']+' '+' '.join(a['name'] for a in x['aliases']),'url':f"https://www.gbif.org/species/{x['id'].split(':')[1]}"} for x in p.taxa])
    write_json(snapshots/'metrics.json',api_module.benchmark_results())
    shutil.copy2(ROOT/'data'/'releases.json',snapshots/'releases.json')
    shutil.copy2(ROOT/'LICENSE',dist/'CODE-LICENSE.txt')
    shutil.copy2(ROOT/'data'/'NOTICE.md',dist/'DATA-NOTICE.md')
    (assets/'recorded-api.js').write_text(ADAPTER,encoding='utf-8')
    print('Exported real pipeline records:',len(mapping),'to',dist)


ADAPTER=r'''
const nativeFetch=window.fetch.bind(window);
const cache=new Map();
async function read(path){if(!cache.has(path)){const r=await nativeFetch('/snapshots/'+path);if(!r.ok)throw new Error('Recorded artifact unavailable');cache.set(path,await r.json());}return structuredClone(cache.get(path));}
const manifest=await read('manifest.json');
window.fetch=async(input,options={})=>{
 const url=new URL(input,location.origin);let result;
 if(!url.pathname.startsWith('/api/'))return nativeFetch(input,options);
 try{
 if(url.pathname==='/api/health')result=manifest.health;
 else if(url.pathname==='/api/passages')result=await read('passages.json');
 else if(url.pathname==='/api/benchmarks')result=await read('metrics.json');
 else if(url.pathname==='/api/research/chemistry')result=await read('chemistry.json');
 else if(url.pathname==='/api/research/corpus'){
  if(url.searchParams.get('format')==='csv')return nativeFetch('/snapshots/corpus.csv');
  result=await read('corpus.json');
 }else if(url.pathname==='/api/research/compare-sources'){
  const request=JSON.parse(options.body);const key=[...request.passage_ids].sort().join('|');
  result=(await read('comparisons.json'))[key];
  if(!result)throw new Error('This recorded explorer includes the Camomile, Feverfew and Thyme cross-source pairs. Use the local application for other comparisons.');
  result.sources.sort((a,b)=>request.passage_ids.indexOf(a.source.id)-request.passage_ids.indexOf(b.source.id));
 }
 else if(url.pathname==='/api/analyses'&&options.method==='POST'){
  const request=JSON.parse(options.body);if(request.name_to_inspect)throw new Error('Inspecting another source name requires the local application.');const id=manifest.mapping[request.passage_id];if(!id)throw new Error('This recorded explorer cannot run new analyses. Use the local application.');result=await read(id+'.json');
 }else if(url.pathname.startsWith('/api/graph/')){
  const run=await read(url.pathname.split('/').pop()+'.json');const focus=url.searchParams.get('focus'),predicate=url.searchParams.get('predicate');const edges=run.graph.edges.filter(e=>(!focus||e.subject===focus||e.object===focus)&&(!predicate||e.predicate===predicate)).slice(0,80);const ids=new Set(edges.flatMap(e=>[e.subject,e.object]));result={edges,nodes:run.graph.nodes.filter(n=>ids.has(n.id))};
 }else if(url.pathname==='/api/search'){
  const q=(url.searchParams.get('q')||'').toLowerCase();result={results:(await read('search-index.json')).filter(x=>x.text.toLowerCase().includes(q)).slice(0,100)};
 }else throw new Error('Fresh metadata verification and new inference are available in the local application; this page contains recorded pipeline outputs.');
 return new Response(JSON.stringify(result),{headers:{'Content-Type':'application/json'}});
 }catch(error){return new Response(JSON.stringify({detail:error.message}),{status:422,headers:{'Content-Type':'application/json'}});}
};
// The app reads health.mode and hides live-only controls; only export links need rewriting.
const observer=new MutationObserver(()=>{
 for(const a of document.querySelectorAll('#export-links a')){const u=new URL(a.href);const match=u.pathname.match(/^\/api\/exports\/([a-f0-9]+)$/);if(match){const ext={brief:'md',json:'json',csv:'csv',graph:'graph.json',bibtex:'bib'}[u.searchParams.get('format')];a.href='/snapshots/exports/'+match[1]+'.'+ext;}}
});
observer.observe(document.body,{subtree:true,childList:true});
for(const a of document.querySelectorAll('#library-exports a')){const u=new URL(a.href);a.href='/snapshots/corpus.'+(u.searchParams.get('format')==='csv'?'csv':'json');}
await import('./app.js');
'''

if __name__=='__main__':main()
