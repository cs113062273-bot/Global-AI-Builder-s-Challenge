"""Build a local working-tree package without fabricating Git history."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'reports/local/foliatrace-evidence-desk-source.zip')
    args = parser.parse_args()
    return working_tree(args.output)

def working_tree(output):
    from datetime import datetime, timezone
    from public_source import is_public
    roots={'src','frontend','scripts','benchmark','data','docs','schemas','reports','tests'}
    files={'README.md','LICENSE','package.json','package-lock.json','requirements.in','requirements.lock','app.py','.gitignore','.gitattributes','.env.example'}
    excluded={'__pycache__','node_modules','.cache','.runtime','.venv','local','private','raw'}
    paths=[]
    for current, directories, filenames in os.walk(ROOT, followlinks=False):
        base=Path(current)
        directories[:]=[name for name in directories if name not in excluded and
                         not (base/name).is_symlink() and (base!=ROOT or name in roots)]
        for name in filenames:
            p=base/name
            if p.is_symlink() or (base==ROOT and name not in files):
                continue
            if is_public(p.relative_to(ROOT).as_posix()):
                paths.append(p)
    manifest={'created_at':datetime.now(timezone.utc).isoformat(),'git_head_if_available':None,
              'scope':'Public working-tree source. Internal audits/prompts, models, private caches, user databases and demo excluded. No Git history or dates fabricated. Not published.',
              'files':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}}
    if (ROOT/'.git').exists():
        r=subprocess.run(['git','rev-parse','HEAD'],cwd=ROOT,capture_output=True,text=True)
        if r.returncode==0:manifest['git_head_if_available']=r.stdout.strip()
    output=output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'w',ZIP_DEFLATED) as archive:
        for p in sorted(paths):archive.write(p,p.relative_to(ROOT).as_posix())
        archive.writestr('SOURCE_BUILD_INFO.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    print('Local source package:',len(paths),'files;',output.stat().st_size,'bytes. Not published.')

if __name__=='__main__':main()
