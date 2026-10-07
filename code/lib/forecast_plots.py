"""Plot prespecified rebuilt forecast comparisons from saved evaluation rows.

Python uses the existing matplotlib plotting stack. Inputs: evaluation DataFrame
and NEW output directory. Outputs: PNG/PDF figures by panel/period, compact
horizon table and source run marker. Baseline plots include all enabled hat
level/change controls and sector augmentations. No network, paid calls or API keys.
"""
import matplotlib.pyplot as plt

LABELS={'Aggregate':'Rebuilt aggregate','Aggregate_TNT':'Aggregate + T/NT',
        'Aggregate_Four':'Aggregate + four groups','KL_ArchivedWARN':'K&L WARN-hat',
        'KL_ArchivedFactor':'K&L factor'}
COLORS=['#0072B2','#009E73','#D55E00','#CC79A7','#E69F00']


def plot_rebuilt(evaluation, folder, run_label, configuration=None):
    """Plot ratios on matched origins; do not mix archived and modern coverage."""
    folder.mkdir(parents=True,exist_ok=False)
    selection=evaluation[evaluation.horizon.isin([0,3,6,12,24])]
    selection.to_csv(folder/'comparison_table.csv',index=False)
    for panel in evaluation.panel.unique():
        for period in ['2008-2017','2022+']:
            part=evaluation[(evaluation.panel==panel)&(evaluation.period==period)&(evaluation.benchmark=='Baseline')]
            if part.empty:continue
            full_hat=(configuration or {}).get('with_hat',False)
            lines=[(m,label,color,'-') for (m,label),color in zip(LABELS.items(),COLORS)]
            if full_hat:
                lines += [('CountFactor_'+mode,'Count factor: '+mode.lower(),'#777777',style)
                          for mode,style in [('Change','-'),('Level','--')]]
                for mode,style in [('Change','-'),('Level','--')]:
                    lines += [('CountHat_'+mode,'Count hat: '+mode.lower(),'#111111',style)]
                    if (configuration or {}).get('hat_sectors'):
                        lines += [('CountHat_'+mode+'_'+suffix,'Hat '+mode.lower()+' + '+label,color,style)
                                  for suffix,label,color in [('TNT','T/NT','#56B4E9'),('Four','four groups','#A64B00')]]
            if (configuration or {}).get('kl_combination'):
                lines += [('CountHat_'+mode+suffix,'K&L + hat '+mode.lower()+label,color,style)
                          for mode,style in [('Change','-'),('Level','--')]
                          for suffix,label,color in [('_KL','','#AA4499'),('_KL_Four',' + four groups','#332288')]]
            fig,axes=plt.subplots(1,3,figsize=(16,6) if full_hat else (14,4.5),sharex=True)
            for ax,(outcome,title) in zip(axes,[('ur_ssur','Unemployment: flow method'),('ur_var','Unemployment: direct VAR'),('d_uspriv','Private payroll change')]):
                for model,label,color,style in lines:
                    x=part[(part.outcome==outcome)&(part.model==model)].sort_values('horizon')
                    if not x.empty:ax.plot(x.horizon,x.ratio,label=label,color=color,linestyle=style,marker='o',markersize=3)
                ax.axhline(1,color='gray',linestyle='--',linewidth=1)
                ax.set_title(title);ax.set_xlabel('Horizon (months; 0 = origin month)');ax.grid(alpha=.2)
            axes[0].set_ylabel('RMSPE / macro baseline (below 1 is better)')
            handles,labels=axes[0].get_legend_handles_labels()
            fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.04),ncol=4 if full_hat else 3,frameon=False,fontsize=9)
            display_period='2009–2017' if period=='2008-2017' and (configuration or {}).get('historical') else period
            fig.suptitle(f'{panel.capitalize()} state panel · {display_period} origins')
            if period=='2008-2017' and not (configuration or {}).get('historical'):
                fig.text(.5,.89,'Historical ratios affected by explosive early VAR forecasts; not evidence of predictive gains',ha='center',color='#B22222',fontsize=9)
            fig.text(.02,.01,'Conditional pseudo-real-time; current vintages; origin-rebuilt support' if (configuration or {}).get('historical') else 'Conditional pseudo-real-time; current vintages; fixed states',fontsize=8)
            fig.tight_layout(rect=(0,.25 if full_hat else .17,1,.94))
            for extension in ['png','pdf']:fig.savefig(folder/f'{panel}_{period}.{extension}',dpi=180)
            plt.close(fig)
    for period in ['2008-2017','2022+']:
        part=evaluation[(evaluation.period==period)&(evaluation.benchmark=='Aggregate')&evaluation.model.isin(['Aggregate_TNT','Aggregate_Four'])]
        if part.empty:continue
        fig,axes=plt.subplots(1,3,figsize=(14,4.5))
        for ax,(outcome,title) in zip(axes,[('ur_ssur','Unemployment: flow method'),('ur_var','Unemployment: direct VAR'),('d_uspriv','Private payroll change')]):
            for model,color in [('Aggregate_TNT','#009E73'),('Aggregate_Four','#D55E00')]:
                x=part[(part.outcome==outcome)&(part.model==model)].sort_values('horizon')
                ax.plot(x.horizon,x.ratio,label=LABELS[model],color=color,marker='o',markersize=3)
            ax.axhline(1,color='gray',linestyle='--');ax.set_title(title);ax.set_xlabel('Horizon (months)');ax.grid(alpha=.2)
        axes[0].set_ylabel('RMSPE / aggregate WARN (below1 is better)')
        handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',ncol=2,frameon=False)
        display_period='2009–2017' if period=='2008-2017' and (configuration or {}).get('historical') else period
        fig.suptitle('Incremental composition information · '+display_period+' origins')
        fig.tight_layout(rect=(0,.12,1,.94))
        for extension in ['png','pdf']:fig.savefig(folder/f'composition_{period}.{extension}',dpi=180)
        plt.close(fig)
    if (configuration or {}).get('with_hat'):
        for period in ['2008-2017','2022+']:
            part=evaluation[(evaluation.period==period)&(evaluation.benchmark=='Aggregate')]
            if part.empty:continue
            fig,axes=plt.subplots(1,3,figsize=(14,4.5))
            for ax,(outcome,title) in zip(axes,[('ur_ssur','Unemployment: flow method'),('ur_var','Unemployment: direct VAR'),('d_uspriv','Private payroll change')]):
                for model,label,color,style in [('CountHat_Change','Our count hat: change','#0072B2','-'),('CountHat_Level','Our count hat: level','#009E73','-'),
                    ('CountFactor_Change','Log-count factor: change','#E69F00','--'),('CountFactor_Level','Log-count factor: level','#CC79A7','--')]:
                    x=part[(part.outcome==outcome)&(part.model==model)].sort_values('horizon')
                    ax.plot(x.horizon,x.ratio,label=label,color=color,linestyle=style,marker='o',markersize=3)
                archived=evaluation[(evaluation.period==period)&(evaluation.outcome==outcome)&(evaluation.benchmark=='KL_ArchivedWARN')&(evaluation.model=='Aggregate')].sort_values('horizon')
                if not archived.empty:ax.plot(archived.horizon,1/archived.ratio,label='Archived K&L WARN-hat: change',color='#D55E00',linestyle=':')
                ax.axhline(1,color='gray',linestyle='--');ax.set_title(title);ax.set_xlabel('Horizon (months)');ax.grid(alpha=.2)
            axes[0].set_ylabel('RMSPE / original rate factor (below1 is better)')
            handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',ncol=3,frameon=False)
            label='2009–2017' if period=='2008-2017' else period
            fig.suptitle('Count-scale reconstruction and differencing · '+label+' origins')
            fig.text(.02,.01,'Common-component index, not expected layoffs. Current vintages; fixed states within each origin; paired samples vary by horizon.',fontsize=8)
            fig.tight_layout(rect=(0,.18,1,.94))
            for extension in ['png','pdf']:fig.savefig(folder/f'count_hat_{period}.{extension}',dpi=180)
            plt.close(fig)
    if (configuration or {}).get('hat_sectors'):
        for mode in ('Change','Level'):
            for period in ('2008-2017','2022+'):
                benchmark='CountHat_'+mode
                part=evaluation[(evaluation.period==period)&(evaluation.benchmark==benchmark)]
                if part.empty:continue
                fig,axes=plt.subplots(1,3,figsize=(14,4.5))
                for ax,(outcome,title) in zip(axes,[('ur_ssur','Unemployment: flow method'),('ur_var','Unemployment: direct VAR'),('d_uspriv','Private payroll change')]):
                    for suffix,label,color in [('TNT','Hat + T/NT','#009E73'),('Four','Hat + four groups','#D55E00')]:
                        x=part[(part.outcome==outcome)&(part.model==benchmark+'_'+suffix)].sort_values('horizon')
                        ax.plot(x.horizon,x.ratio,label=label,color=color,marker='o',markersize=3)
                    ax.axhline(1,color='gray',linestyle='--');ax.set_title(title);ax.set_xlabel('Horizon (months)');ax.grid(alpha=.2)
                axes[0].set_ylabel('RMSPE / matching WARN-hat (below 1 is better)')
                handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',ncol=2,frameon=False)
                display='2009–2017' if period=='2008-2017' else period
                fig.suptitle('Incremental sector information · hat '+mode.lower()+' · '+display)
                fig.text(.02,.01,'Conditional pseudo-real-time; current vintages; origin-specific sector factors; common origins.',fontsize=8)
                fig.tight_layout(rect=(0,.16,1,.94))
                for extension in ['png','pdf']:fig.savefig(folder/f'hat_sectors_{mode.lower()}_{period}.{extension}',dpi=180)
                plt.close(fig)
    if (configuration or {}).get('kl_combination'):
        for mode in ('Change','Level'):
            part=evaluation[(evaluation.period=='2008-2017')&(evaluation.benchmark=='KL_ArchivedWARN')]
            fig,axes=plt.subplots(1,3,figsize=(14,4.5))
            for ax,(outcome,title) in zip(axes,[('ur_ssur','Unemployment: flow method'),('ur_var','Unemployment: direct VAR'),('d_uspriv','Private payroll change')]):
                for suffix,label,color in [('', 'Own hat alone','#111111'),('_KL','K&L + own hat','#0072B2'),('_KL_Four','Both + four groups','#D55E00')]:
                    x=part[(part.outcome==outcome)&(part.model=='CountHat_'+mode+suffix)].sort_values('horizon')
                    ax.plot(x.horizon,x.ratio,label=label,color=color,marker='o',markersize=3)
                ax.axhline(1,color='gray',linestyle='--');ax.set_title(title);ax.set_xlabel('Horizon (months)');ax.grid(alpha=.2)
            axes[0].set_ylabel('RMSPE / archived K&L WARN-hat (below 1 is better)')
            handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',ncol=3,frameon=False)
            fig.suptitle('Aggregate complementarity · own hat '+mode.lower()+' · 2009–2017')
            fig.text(.02,.01,'Same origins/windows; K&L always differenced; own current-vintage conditional reconstruction.',fontsize=8)
            fig.tight_layout(rect=(0,.16,1,.94))
            for extension in ['png','pdf']:fig.savefig(folder/f'combined_aggregates_{mode.lower()}.{extension}',dpi=180)
            plt.close(fig)
    (folder/'SOURCE_RUN.txt').write_text(run_label+'\n')
