"""Figures from official 20-vehicle tables; no prototype data are used."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from _bootstrap import ROOT

METHODS=('B_Periodic_Cubic_Spline','E_Periodic_Linear')
COLORS=('#0067A5','#A34800')
MARKERS=('o','s')

def mean_sd(df,metric):
    return df.groupby(['method','m'])[metric].agg(['mean','std','count'])

def flagged_settings(df):
    return list(df.loc[df.validity_status.ne("valid"), ["sample_id", "m"]].drop_duplicates().itertuples(index=False, name=None))

def make_figures(df,ds):
    out=ROOT/'figures/official/comparison';out.mkdir(parents=True,exist_ok=True)
    manifest=[]
    def save(fig,name,description):
        fig.savefig(out/(name+'.png'),dpi=180)
        fig.savefig(out/(name+'.svg'))
        plt.close(fig);manifest.append(dict(file=name+'.png',description=description,n_vehicles=20,source='results/official/comparison/comparison_raw.csv'))
    def setup(ax,x,y):
        ax.set(xlabel=x,ylabel=y);ax.grid(alpha=.22);ax.spines[['top','right']].set_visible(False)
    with plt.rc_context({'font.size':10,'axes.titlesize':11,'legend.fontsize':8}):
        for metric,name,label in [('distance_normalized','01_mean_distance','Symmetric contour distance / D (dimensionless)'),('iou','02_mean_iou','IoU (intersection / union)')]:
            fig,ax=plt.subplots(figsize=(9,5),layout='constrained');agg=mean_sd(df,metric)
            for method,c,mk in zip(METHODS,COLORS,MARKERS):
                g=agg.loc[method];ax.errorbar(g.index,g['mean'],yerr=g['std'],label=method,marker=mk,color=c,capsize=4)
            ax.set_xscale('log',base=2);ax.set_xticks([16,32,64,128,256],labels=[16,32,64,128,256]);setup(ax,'Sampling nodes m',label)
            ax.set_title('Official reconstructions · n = 20 vehicles · mean ± vehicle SD');ax.legend()
            save(fig,name,'Mean ± sample SD across 20 vehicles at each m; error bars are SD, not SEM.')
        pv=df.groupby(['sample_id','method'])[['distance_normalized','iou']].mean()
        ids=sorted(df.sample_id.unique());ys=np.arange(len(ids))
        for metric,name,label in [('distance_normalized','03_per_vehicle_distance','Mean symmetric contour distance / D'),('iou','04_per_vehicle_iou','Mean IoU')]:
            fig,ax=plt.subplots(figsize=(10,8),layout='constrained')
            for method,c,mk in zip(METHODS,COLORS,MARKERS):
                vals=pv.xs(method,level='method').reindex(ids)[metric]
                ax.plot(vals,ys,ls='none',marker=mk,color=c,label=method)
            for sid,y in zip(ids,ys):
                ax.plot([pv.loc[(sid,m),metric] for m in METHODS],[y,y],color='.65',lw=.8,zorder=0)
            ax.set_yticks(ys,labels=[s.removeprefix('tud_') for s in ids]);ax.invert_yaxis();setup(ax,label,'Vehicle');ax.legend()
            ax.set_title('Official comparison · n = 20 vehicles · arithmetic mean across five densities')
            save(fig,name,'Each linked pair is one vehicle, averaged over m=16,32,64,128,256.')
        fig,axes=plt.subplots(1,2,figsize=(11,5),layout='constrained')
        for ax,metric,label in zip(axes,['distance_normalized','iou'],['Mean symmetric contour distance / D','Mean (1 − IoU)']):
            agg=mean_sd(df,metric)
            for method,c,mk in zip(METHODS,COLORS,MARKERS):
                g=agg.loc[method];y=g['mean'] if metric!='iou' else 1-g['mean']
                if (y<=0).any():raise ValueError('Nonpositive official accuracy on log axis')
                ax.plot(g.index,y,marker=mk,color=c,label=method)
            ax.set_xscale('log',base=2);ax.set_yscale('log');setup(ax,'Sampling nodes m',label);ax.legend()
        fig.suptitle('Accuracy vs. density · n = 20 vehicles · pixel staircase references')
        save(fig,'05_accuracy_vs_density','Log axes show observed error; no smooth-curve convergence order is claimed.')
        fig,axes=plt.subplots(1,2,figsize=(11,8),layout='constrained')
        for ax,metric,label in zip(axes,['distance_normalized','iou'],['Δ symmetric distance / D (B − E)','Δ IoU (B − E)']):
            vals=[pv.loc[(sid,METHODS[0]),metric]-pv.loc[(sid,METHODS[1]),metric] for sid in ids]
            ax.scatter(vals,ys,color=COLORS[0],marker='D');ax.axvline(0,color='.3',ls='--');ax.set_yticks(ys,labels=[s.removeprefix('tud_') for s in ids]);ax.invert_yaxis();setup(ax,label,'Vehicle')
        fig.suptitle('Paired vehicle differences · n = 20 · five densities averaged per vehicle')
        save(fig,'06_paired_differences','One difference per independent vehicle; zero indicates a tie.')
        categories=['Warnings','Invalid','NA metrics','Self intersection','Out of bounds'];fig,ax=plt.subplots(figsize=(10,5),layout='constrained');xs=np.arange(5)
        for i,(method,c) in enumerate(zip(METHODS,COLORS)):
            d=df[df.method==method];counts=[d.validity_status.eq('valid_with_warnings').sum(),d.validity_status.eq('invalid').sum(),d.metrics_status.eq('NA').sum(),d.self_intersection.eq(True).sum(),d.out_of_bounds.eq(True).sum()]
            bars=ax.bar(xs+(i-.5)*.36,counts,width=.36,color=c,label=method,hatch='' if i==0 else '//');ax.bar_label(bars,padding=3)
        ax.set_xticks(xs,labels=categories);setup(ax,'Diagnostic categories (may overlap)','Settings flagged / 100 per method');ax.set_ylim(0,max(5,ax.get_ylim()[1]*1.2));ax.legend();ax.set_title('Reliability · n = 20 vehicles × 5 densities per method')
        save(fig,'07_reliability','Counts use 100 repeated settings per method and are not independent vehicle counts.')
        def load(sid,method,m):
            folder=ROOT/'results/official'/method/'predictions'
            filename=f'{sid}_m{m}.npy' if method==METHODS[0] else f'{sid}__{method}__m{m}.npy'
            return np.load(folder/filename,allow_pickle=False)
        def overlays(settings,name,title):
            fig,axes=plt.subplots(len(settings),3,figsize=(12,3.5*len(settings)),layout='constrained',squeeze=False)
            for row,(sid,_) in enumerate(settings):
                for ax,m in zip(axes[row],[16,64,256]):
                    s=ds[sid];ax.imshow(s.image(),cmap='gray') if callable(getattr(s,'image',None)) else ax.imshow(s.mask_ext,cmap='gray',vmin=0,vmax=1)
                    xy=s.contour;ax.plot(xy[:,0],xy[:,1],color='.4',lw=1.6,label='A reference')
                    for method,c,mk in zip(METHODS,COLORS,MARKERS):
                        a=load(sid,method,m);a=np.vstack([a,a[:1]]);ax.plot(a[:,0],a[:,1],color=c,lw=1,ls='-' if method==METHODS[0] else '--',label=method)
                    ax.set_aspect('equal');ax.set_title(f'{sid} · m={m}');ax.set(xlabel='x (px)',ylabel='y (px)')
            handles,labels=axes[0,0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside lower center',ncol=3,fontsize=8);fig.suptitle(title + " · fleet n = 20 vehicles")
            save(fig,name,'Unmodified official curves over authoritative A mask; x,y in original pixels, y downward.')
        ranking=df.groupby('sample_id').distance_normalized.mean().sort_values()
        overlays([(ranking.index[len(ranking)//2],0)],'08_representative_overlays','Representative vehicle: median pooled distance rank · n = 20 vehicles')
        overlays([(ranking.index[0],0),(ranking.index[-1],0)],'09_best_worst','Lowest and highest pooled vehicle mean distance · selected over both methods and all m')
        settings=flagged_settings(df)
        if settings:
            fig,axes=plt.subplots((len(settings)+2)//3,3,figsize=(13,4*((len(settings)+2)//3)),layout='constrained',squeeze=False)
            for ax,(sid,m) in zip(axes.flat,settings):
                sample=ds[sid];image=sample.image();ax.imshow(image if image is not None else sample.mask_ext,cmap='gray')
                xy=sample.contour;ax.plot(xy[:,0],xy[:,1],color='.4',lw=1.7,label='A reference')
                for method,c in zip(METHODS,COLORS):
                    a=load(sid,method,m);a=np.vstack([a,a[:1]]);ax.plot(a[:,0],a[:,1],color=c,lw=1,ls='-' if method==METHODS[0] else '--',label=method)
                setting=df[(df.sample_id==sid)&(df.m==m)&df.validity_status.ne('valid')]
                reason='; '.join(str(v) for v in setting.warnings if str(v)!='nan')
                short_reason='Out of image bounds' if 'out_of_image_bounds' in reason else reason
                ax.set_title(f'{sid} · m={m}\n{short_reason}',fontsize=10)
                ax.set(xlabel='x (px)',ylabel='y (px)');ax.set_aspect('equal')
            for ax in list(axes.flat)[len(settings):]:ax.set_visible(False)
            handles,labels=axes.flat[0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside lower center',ncol=3,fontsize=8)
            fig.suptitle(f'All {len(settings)} flagged settings · fleet n = 20 vehicles · official curves unchanged')
            save(fig,'10_flagged_geometry','Every flagged vehicle-density setting is displayed at its actual m; complete diagnostics are in official_flagged.csv.')
    (out/'figure_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    # Method-specific figures show the same official source and retain clear identity.
    for method in METHODS:
        target=ROOT/'figures/official'/method;target.mkdir(parents=True,exist_ok=True)
        fig,axes=plt.subplots(1,2,figsize=(10,4.5),layout='constrained');sub=df[df.method==method]
        for ax,metric,label in zip(axes,['distance_normalized','iou'],['Symmetric contour distance / D','IoU']):
            g=sub.groupby('m')[metric].agg(['mean','std']);ax.errorbar(g.index,g['mean'],yerr=g['std'],marker='o',capsize=3);ax.set(xlabel='Sampling nodes m',ylabel=label);ax.set_xscale('log',base=2);ax.grid(alpha=.2)
        fig.suptitle(f'{method}\nn = 20 vehicles · mean ± SD');fig.savefig(target/'official_accuracy.png',dpi=180);plt.close(fig)
