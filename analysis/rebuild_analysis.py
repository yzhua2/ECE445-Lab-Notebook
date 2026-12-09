"""AI-authored retrospective analysis of supplied files; no hardware access.

Run from any directory with Python 3, numpy and matplotlib installed.
Outputs are new derived artifacts, not measurements taken on the lab dates.
"""
from pathlib import Path
import collections
import csv
import hashlib
import json
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
ATT = ROOT / 'attachments'
FS = 48000.0  # Nominal only: neither sample clock independently calibrated.

def read_samples(path):
    a = np.genfromtxt(path, delimiter=',', names=True)
    return np.column_stack((a['left'], a['right']))

def spectrum(x):
    w = np.hanning(len(x))
    a = 2 * np.abs(np.fft.rfft((x-x.mean()) * w)) / w.sum()
    a[0] /= 2
    if len(x) % 2 == 0:
        a[-1] /= 2
    return np.fft.rfftfreq(len(x), 1/FS), a

def main():
    figdir = ROOT / 'figures'
    figdir.mkdir(exist_ok=True)
    checks = []
    for tone in ['1kHz', '2kHz']:
        d = ATT / '02_progress_demo_RevA1/legacy_RevA1_captures' / tone
        report = json.loads((d/'report.json').read_text())
        valid = hashlib.sha256((d/'samples.csv').read_bytes()).hexdigest() == report['samples_sha256']
        checks.append(f'{tone} original samples SHA-256 matches report.json: {valid}')
        assert valid
        assert read_samples(d/'samples.csv').shape == (2048, 2)

    bench = ATT / '04_board4_bringup_Dec2-3/bench_logs_r4'
    rows = []
    for p in sorted(bench.glob('*.csv')):
        samples = read_samples(p)
        assert samples.shape == (2048, 2), (p.name, samples.shape)
        for ch, x in zip(['left','right'], samples.T):
            f, a = spectrum(x)
            k = np.argmin(abs(f-1000))
            rows.append(dict(file=p.name, channel=ch, frames=len(x), nominal_fs_hz=FS,
                             dc_counts=float(x.mean()), ac_rms_counts=float(np.std(x)),
                             peak_to_peak_counts=float(np.ptp(x)),
                             nearest_1khz_bin_hz=float(f[k]),
                             nearest_1khz_bin_amplitude_counts=float(a[k]),
                             median_non_dc_fft_amplitude_counts=float(np.median(a[1:]))))
    with (ROOT/'analysis/r4_capture_statistics.csv').open('w') as out:
        writer=csv.DictWriter(out,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    checks.append(f'R4 captures checked: {len(rows)//2}, each 2048 frames x 2 channels')

    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig, axes = plt.subplots(3,1,figsize=(9,8),sharex=True,sharey=True,layout='constrained')
    for ax, name, label in zip(axes,
        ['cap_rf_off.csv','cap_rf_13m56_if1k.csv','cap_tone_pin14_to_r28.csv'],
        ['RF off','RF requested: 13.56 MHz, IF 1 kHz','PA4-to-R28 injection attempt']):
        x=read_samples(bench/name)[:,0];f,a=spectrum(x)
        ax.plot(f,a,lw=1,color='#165d8e');ax.axvline(1000,color='#b35a25',ls='--',lw=1)
        ax.set_yscale('log');ax.set_ylim(.002,10);ax.set_xlim(0,5000)
        ax.set_ylabel('Amplitude (ADC counts)');ax.set_title(label,loc='left')
        ax.grid(alpha=.18);ax.text(.99,.9,f'AC RMS: {np.std(x):.2f} counts',ha='right',transform=ax.transAxes)
    axes[-1].set_xlabel('Frequency (Hz), using nominal 48 kS/s')
    fig.suptitle('R4 left-channel captures — retrospective FFT analysis\n2048 frames, mean removed, Hann window; dashed line = intended 1 kHz',fontsize=12)
    fig.savefig(figdir/'r4_capture_comparison.png',dpi=170);plt.close(fig)

    logs=collections.defaultdict(list)
    for line in (ATT/'05_software_matcher/logs/demo_20261203_143530.jsonl').read_text().splitlines():
        d=json.loads(line);logs[d['label']].append(d)
    summaries=[]
    for name, points in logs.items():
        start, final=points[0],points[-1]
        assert start['stage']=='start' and final['stage']=='final'
        summaries.append(dict(scenario=name,start_db=start['s11_db'],final_db=final['s11_db'],
                              improvement_db=round(start['s11_db']-final['s11_db'],3),
                              logged_evaluations=len(points),series_mv=final['series_mv'],shunt_mv=final['shunt_mv']))
    with (ROOT/'analysis/simulator_summary.csv').open('w') as out:
        writer=csv.DictWriter(out,fieldnames=summaries[0].keys());writer.writeheader();writer.writerows(summaries)
    fig,ax=plt.subplots(figsize=(9,4.7),layout='constrained')
    for i,s in enumerate(summaries):
        ax.plot([s['start_db'],s['final_db']],[i,i],color='#becbd3',lw=4,zorder=1)
        ax.scatter(s['start_db'],i,c='#8e989e',s=45,zorder=2)
        ax.scatter(s['final_db'],i,c='#165d8e',s=60,zorder=2)
        ax.annotate(f"{s['final_db']:.2f} dB",(s['final_db'],i),xytext=(0,12),textcoords='offset points',ha='center')
    ax.axvline(-10,color='#b35a25',ls='--',label='−10 dB alternative criterion')
    ax.set_yticks(range(5),[s['scenario'] for s in summaries]);ax.invert_yaxis()
    ax.set_xlim(-51,3);ax.set_xlabel('Simulated S11 magnitude (dB), lower is better')
    ax.set_title('Five simulated tuning runs — archived December 3 log\nGray = initial setting; blue = final confirmation',loc='left')
    ax.grid(axis='x',alpha=.15);ax.legend(loc='lower left',fontsize=8)
    fig.savefig(figdir/'simulator_results.png',dpi=170);plt.close(fig)
    checks.append(f'Simulator records: {sum(map(len,logs.values()))}; five labeled runs')
    (ROOT/'analysis/data_checks.txt').write_text('Retrospective data checks; no physical experiment performed.\n'+'\n'.join(checks)+'\n')
    print('\n'.join(checks))
    print('R4 left-channel AC RMS range:',min(r['ac_rms_counts'] for r in rows if r['channel']=='left'),max(r['ac_rms_counts'] for r in rows if r['channel']=='left'))
    print('Simulator summaries:',json.dumps(summaries))

if __name__ == '__main__':
    main()
