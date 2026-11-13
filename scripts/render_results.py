"""Scientific figures from measured results; no invented or decorative imagery."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from src.common import ROOT,read_json

m=read_json(ROOT/'reports/benchmark/metrics.json');out=ROOT/'reports/figures';out.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white'})
fig,ax=plt.subplots(figsize=(9,4.8))
methods=['exact','fuzzy','full'];values=[m['taxonomy'][x+'_SYNTHETIC']['top1'] for x in methods]
ax.bar(methods,values,color=['#a0b5a7','#658b78','#245b45']);ax.set_ylim(0,1.1);ax.set_ylabel('Top-1 / correct abstention fraction');ax.set_title('Controlled name perturbations and negatives (synthetic)')
for i,v in enumerate(values):ax.text(i,v+.02,f'{v:.1%}',ha='center')
fig.text(.08,.015,'Same taxonomy snapshot is available to all methods. This does not measure historical identity generalization.',fontsize=9)
fig.tight_layout(rect=(0,.05,1,1));fig.savefig(out/'taxonomy-baselines.png',dpi=170);fig.savefig(out/'taxonomy-baselines.svg');plt.close(fig)
cal=m.get('study_type',{}).get('calibration')
if cal:
    fig,ax=plt.subplots(figsize=(6,5));ax.plot([0,1],[0,1],ls='--',c='#999',label='Perfect calibration')
    for key,label,color in [('uncalibrated','Uncalibrated','#a2602f'),('temperature_scaled','Temperature scaled','#245b45')]:
        bins=[b for b in cal[key]['reliability_bins'] if b['n']]
        ax.plot([b['mean_confidence'] for b in bins],[b['accuracy'] for b in bins],marker='o',label=label,color=color)
        for b in bins:ax.annotate(str(b['n']),(b['mean_confidence'],b['accuracy']),xytext=(5,4),textcoords='offset points',fontsize=8)
    ax.set(xlim=(0,1),ylim=(0,1.05),xlabel='Mean predicted confidence',ylabel='Observed design-label accuracy',title=f"Study-design silver calibration (test n={cal['test_n']})");ax.legend(fontsize=9);fig.tight_layout();fig.savefig(out/'study-calibration.png',dpi=170);fig.savefig(out/'study-calibration.svg');plt.close(fig)
print('Rendered measured result figures.')
