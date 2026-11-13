"""Record the declared dependency closure, not unrelated global packages."""
import importlib.metadata as metadata
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from packaging.requirements import Requirement
from src.common import ROOT, now, write_json

roots=[Requirement(line).name for line in (ROOT/'requirements.in').read_text().splitlines() if line.strip() and not line.startswith('#')]
pending=list(roots);seen={};licences=[]
while pending:
    name=pending.pop();normalized=name.lower().replace('_','-')
    if normalized in seen:continue
    dist=metadata.distribution(name)
    seen[normalized]=dist.version
    licences.append({'name':dist.metadata['Name'],'version':dist.version,'licence':dist.metadata.get('License-Expression') or dist.metadata.get('License') or 'SEE_PACKAGE_METADATA','classifiers':[x for x in dist.metadata.get_all('Classifier',[]) if x.startswith('License')]})
    for value in dist.requires or []:
        r=Requirement(value)
        if r.marker is None or r.marker.evaluate({'extra':''}):pending.append(r.name)
(ROOT/'requirements.lock').write_text('# Python 3.11; generated declared dependency closure\n'+'\n'.join(f'{name}=={version}' for name,version in sorted(seen.items()))+'\n',encoding='utf-8')
write_json(ROOT/'reports'/'python_dependencies.json',{'created_at':now(),'python':sys.version,'dependency_count':len(seen),'roots':roots,'packages':licences,'note':'Exact installed dependency versions; per-package distributed licence texts remain authoritative.'})
print('Locked declared packages:',len(seen))
