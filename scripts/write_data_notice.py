import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT,read_json

releases=read_json(ROOT/'data'/'releases.json')['releases']
lines=['# Data attribution and rights','', 'Code MIT does not relicense these records. Only the selected records and allowed fields are bundled. Article licence versions are not supplied by the Europe PMC index; follow the original article licence statement. No figures, full modern articles, restricted traditional knowledge or modern Gutenberg editorial notes are bundled.','', 'Historical source: Nicholas Culpeper, The Complete Herbal, Thomas Kelly, London, MDCCCL (1850). Gutenberg ebook 49513, transcription by Chris Curnow, Emmy and Distributed Proofreaders, source images Internet Archive. Only historical prose sections are included; images/modern notes excluded. Whitespace is normalized. Edition context and original attribution remain visible.','', 'External clinical annotations: Eric Lehman, Jay DeYoung, Regina Barzilay, Byron C. Wallace. Evidence Inference (NAACL 2019; expanded BioNLP 2020). Annotation repository MIT; its full copyright/permission notice is included in data/licenses/evidence-inference-MIT.txt. Original article support spans separately CC BY/CC0. The project did not conduct this human annotation. Full raw CSV files are not redistributed.','', '## Selected records','']
for row in releases:
    lines.append(f"- **{row['id']}** — {row.get('title',row['id'])}. {row.get('authors',row.get('attribution',''))} Licence: {row['licence']}. Source: {row['url']}. Retrieved: {row.get('retrieved_at','not supplied')}. Scope: {row.get('scope','selected fields only')}.")
(ROOT/'data'/'NOTICE.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
