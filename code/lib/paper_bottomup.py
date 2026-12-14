"""Build bottom-up Goods/Services payroll paper tables, figures and cited numbers.

Reads only saved EXP-018, EXP-041 and EXP-042 outputs: no forecasts, factor fits,
model calls or network access. Called by code/run/make_paper_figures.py.

Inputs: parsed tables/JSONs from exp018_full_scores.json, exp042_goods_services_scores.json,
exp041_stage1, exp041_stage2a_bench, exp042_placebo_twoway_999, exp042_placebo_fourgroup_999,
exp042_warnlag1 and exp042_alfred, plus a Numbers registry from make_paper_figures.py.
Outputs: DataFrames for CSV/booktabs LaTeX fragments and matplotlib Figure objects.
No network, API keys or paid calls.
"""
import math
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BU_COLORS = {
    'two_way_Own': '#0072B2',
    'four_group_Own': '#E69F00',
    'two_way_Agg': '#009E73',
    'direct_BVAR_Agg': '#CC79A7',
    'two_way_BVAR_Own': '#D55E00',
    'two_way_Macro': '#56B4E9',
    'baseline': '#7F7F7F',
}
BU_PERIODS = {
    'historical': '2009--17',
    'late_2011_17': '2011--17',
    'recent_2022plus': '2022--26',
}
BU_HORIZONS = (1, 3, 6, 12)
WIDTH = 6.5
RATIO = dict(digits=3)
PVAL = dict(digits=3)
ACC = dict(digits=3)
SHARE = dict(digits=3)
COUNT = dict(digits=0)


def _style(ax, ylim=None):
    ax.axhline(1.0, color=BU_COLORS['baseline'], lw=0.9, zorder=1)
    ax.set_xlabel('Forecast horizon (months)')
    if ylim is not None:
        ax.set_ylim(*ylim)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)


def all_levels_classification(scores, scores_src, gs_scores, gs_src, nums, helpers):
    """5-level classification accuracy table + private-CES Goods/Services confusion & shares."""
    json_walk, json_sel, ratio_sel = helpers['json_walk'], helpers['json_sel'], helpers['ratio_sel']
    rows = []
    # First 3 levels from exp018_full_scores.json
    diag = ['benchmark_diagnostics', 'diagnostics']
    for level, label in (('NAICS', 'NAICS (20 sectors)'), ('CES', 'CES (11 supersectors)'), ('TNT', 'Tradable / nontradable')):
        m = ['metrics', dict(match=dict(level=level))]
        d = diag + [dict(match=dict(level=level))]
        boot = d + ['bootstrap', 'intervals']
        pm = ['probability_metrics', dict(match=dict(level=level))]
        k = f'cls_all.{level}'
        cite = lambda name, path, rd: nums.cite(f'{k}.{name}', json_walk(scores, path), scores_src, json_sel(*path), rd)
        rows.append({
            'Level': label,
            'Notices': cite('n', m + ['n'], COUNT),
            'Accuracy': cite('notice_accuracy', m + ['accuracy'], ACC),
            'Interval low': cite('notice_lo', boot + ['notice_accuracy', 'lower'], ACC),
            'Interval high': cite('notice_hi', boot + ['notice_accuracy', 'upper'], ACC),
            'Worker-weighted': cite('worker_accuracy', m + ['worker_accuracy'], ACC),
            'Worker low': cite('worker_lo', boot + ['worker_accuracy', 'lower'], ACC),
            'Worker high': cite('worker_hi', boot + ['worker_accuracy', 'upper'], ACC),
            'Brier': cite('brier', pm + ['unweighted', 'brier'], ACC),
        })

    # Private-CES Four-Group and Goods/Services from exp042_goods_services_scores.json
    part_specs = (
        ('Four_Group_private', 'Four-group (private CES)'),
        ('Goods_Services_private', 'Goods / services (private CES)'),
    )
    for level, label in part_specs:
        p = ['partitions', dict(match=dict(level=level))]
        m = p + ['metrics']
        boot = p + ['bootstrap', 'intervals']
        k = f'cls_all.{level}'
        cite = lambda name, path, rd: nums.cite(f'{k}.{name}', json_walk(gs_scores, path), gs_src, json_sel(*path), rd)
        rows.append({
            'Level': label,
            'Notices': cite('n', m + ['n'], COUNT),
            'Accuracy': cite('notice_accuracy', m + ['notice', 'accuracy'], ACC),
            'Interval low': cite('notice_lo', boot + ['notice_accuracy', 'lower'], ACC),
            'Interval high': cite('notice_hi', boot + ['notice_accuracy', 'upper'], ACC),
            'Worker-weighted': cite('worker_accuracy', m + ['worker', 'accuracy'], ACC),
            'Worker low': cite('worker_lo', boot + ['worker_accuracy', 'lower'], ACC),
            'Worker high': cite('worker_hi', boot + ['worker_accuracy', 'upper'], ACC),
            'Brier': cite('brier', m + ['notice', 'brier'], ACC),
        })
        cite('worker_brier', m + ['worker', 'brier'], ACC)
        cite('groups', m + ['groups'], COUNT)

    # Also cite all-1152 Goods/Services accuracy for prose note
    p_all = ['partitions', dict(match=dict(level='Goods_Services_all'))]
    nums.cite('cls_all.Goods_Services_all.notice_accuracy',
              json_walk(gs_scores, p_all + ['metrics', 'notice', 'accuracy']), gs_src,
              json_sel(*(p_all + ['metrics', 'notice', 'accuracy'])), ACC)
    nums.cite('cls_all.Goods_Services_all.worker_accuracy',
              json_walk(gs_scores, p_all + ['metrics', 'worker', 'accuracy']), gs_src,
              json_sel(*(p_all + ['metrics', 'worker', 'accuracy'])), ACC)

    # Order from finest to coarsest
    order = [0, 1, 3, 2, 4]
    accuracy_df = pd.DataFrame([rows[i] for i in order])

    # Goods/Services private confusion + class balance
    gs_p = ['partitions', dict(match=dict(level='Goods_Services_private'))]
    confusion = json_walk(gs_scores, gs_p + ['confusion'])
    balance = {b['category']: b for b in json_walk(gs_scores, gs_p + ['class_balance'])}
    conf_rows, cls_rows = [], []
    for actual in ('Goods', 'Services'):
        row = {'Actual': actual}
        for predicted in ('Goods', 'Services'):
            path = gs_p + ['confusion', dict(match=dict(actual=actual, predicted=predicted))]
            den = gs_p + ['class_balance', dict(match=dict(category=actual))]
            k = f'cls_gs.confusion.{actual}_{predicted}'
            row[f'Predicted {predicted}'] = nums.cite(k + '.n', json_walk(gs_scores, path + ['n']), gs_src, json_sel(*path, 'n'), COUNT)
            row[f'Row % {predicted}'] = 100.0 * nums.cite(
                k + '.row_share',
                json_walk(gs_scores, path + ['n']) / balance[actual]['actual_n'],
                gs_src,
                ratio_sel(gs_src, json_sel(*path, 'n'), gs_src, json_sel(*den, 'actual_n')),
                SHARE,
            )
            nums.cite(k + '.workers', json_walk(gs_scores, path + ['workers']), gs_src, json_sel(*path, 'workers'), COUNT)
        conf_rows.append(row)
        diag_path = gs_p + ['confusion', dict(match=dict(actual=actual, predicted=actual))]
        own = gs_p + ['class_balance', dict(match=dict(category=actual))]
        b = balance[actual]
        hit = next(c for c in confusion if c['actual'] == actual and c['predicted'] == actual)
        k = f'cls_gs.{actual}'
        cite = lambda name, val, sel, rd=SHARE: nums.cite(f'{k}.{name}', val, gs_src, sel, rd)
        cls_rows.append({
            'Class': actual,
            'Recall': cite('recall', hit['n'] / b['actual_n'], ratio_sel(gs_src, json_sel(*diag_path, 'n'), gs_src, json_sel(*own, 'actual_n'))),
            'Worker recall': cite('worker_recall', hit['workers'] / b['actual_workers'],
                                  ratio_sel(gs_src, json_sel(*diag_path, 'workers'), gs_src, json_sel(*own, 'actual_workers'))),
            'Precision': cite('precision', hit['n'] / b['predicted_n'],
                              ratio_sel(gs_src, json_sel(*diag_path, 'n'), gs_src, json_sel(*own, 'predicted_n'))),
            'Actual share': cite('actual_share', b['actual_share'], json_sel(*own, 'actual_share')),
            'Predicted share': cite('predicted_share', b['predicted_share'], json_sel(*own, 'predicted_share')),
            'Actual worker share': cite('actual_worker_share', b['actual_worker_share'], json_sel(*own, 'actual_worker_share')),
            'Predicted worker share': cite('predicted_worker_share', b['predicted_worker_share'], json_sel(*own, 'predicted_worker_share')),
        })
    return accuracy_df, pd.DataFrame(conf_rows), pd.DataFrame(cls_rows)


def figure_classification_all_levels(accuracy, gs_confusion):
    """Two-panel figure: (a) 5-level accuracy w/ bootstrap CIs, (b) Goods/Services confusion."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 2.7), gridspec_kw=dict(width_ratios=[1.6, 1.0]))
    y = np.arange(len(accuracy))[::-1]
    for offset, (col, lo, hi, marker, color, label) in zip(
        (0.14, -0.14),
        (('Accuracy', 'Interval low', 'Interval high', 'o', '#0072B2', 'Notice-weighted'),
         ('Worker-weighted', 'Worker low', 'Worker high', 's', '#E69F00', 'Worker-weighted')),
    ):
        a.errorbar(
            accuracy[col], y + offset,
            xerr=[accuracy[col] - accuracy[lo], accuracy[hi] - accuracy[col]],
            fmt=marker, color=color, capsize=2, ms=4, lw=1.1, label=label,
        )
    a.set_yticks(y, accuracy['Level'])
    a.set_xlim(0.55, 0.96)
    a.set_xlabel('Accuracy (95% employer-group bootstrap interval)')
    a.legend(frameon=False, loc='upper right', fontsize=7)
    a.set_title('(a) Accuracy by aggregation level', loc='left')
    for side in ('top', 'right'):
        a.spines[side].set_visible(False)

    counts = gs_confusion[['Predicted Goods', 'Predicted Services']].to_numpy(float)
    shares = gs_confusion[['Row % Goods', 'Row % Services']].to_numpy(float)
    b.imshow(shares, cmap='Blues', vmin=0, vmax=100)
    for i in range(2):
        for j in range(2):
            b.text(j, i, f'{int(counts[i, j]):,}\n({shares[i, j]:.1f}%)', ha='center', va='center',
                   fontsize=8, color='white' if shares[i, j] > 60 else 'black')
    b.set_xticks([0, 1], ['Goods', 'Services'])
    b.set_yticks([0, 1], ['Goods', 'Services'])
    b.set_xlabel('Predicted sector')
    b.set_ylabel('K&L label (private CES)')
    b.set_title('(b) Goods / services (n = 1,141)', loc='left')
    for spine in b.spines.values():
        spine.set_visible(False)
    fig.tight_layout()
    return fig


def bottomup_main_table(summ, summ_src, contr, contr_src, nums, helpers):
    """Main EXP-041 bottom-up payroll table relative to direct_Agg across 3 periods."""
    select_row, csv_sel, ratio_sel = helpers['select_row'], helpers['csv_sel'], helpers['ratio_sel']
    models = ('two_way_Own', 'two_way_Agg', 'two_way_Macro', 'four_group_Own',
              'direct_BVAR_Agg', 'two_way_BVAR_Own', 'direct_ARUIC_Agg', 'direct_Trailing12m')
    rows = []
    for period, plabel in BU_PERIODS.items():
        for h in BU_HORIZONS:
            where_own = dict(period=period, horizon=h, model='two_way_Own', benchmark='direct_Agg')
            r_own = select_row(summ, where_own)
            key = f'bu.main.{period}.h{h}'
            n_val = nums.cite(f'{key}.n', r_own['n'], summ_src, csv_sel(where_own, 'n'), COUNT)
            row = {'Period': plabel, 'h': h, 'n': n_val}
            for m in models:
                w = dict(period=period, horizon=h, model=m, benchmark='direct_Agg')
                rm = select_row(summ, w)
                row[m] = nums.cite(f'{key}.{m}.ratio', rm['ratio_vs_direct_agg'], summ_src, csv_sel(w, 'ratio_vs_direct_agg'), RATIO)
            row['DM p (vs direct)'] = nums.cite(f'{key}.two_way_Own.dm_p', r_own['dm_p_two_sided'], summ_src, csv_sel(where_own, 'dm_p_two_sided'), PVAL)
            w_agg = dict(period=period, horizon=h, model='two_way_Own', benchmark='two_way_Agg')
            rc_agg = select_row(contr, w_agg)
            row['DM p (vs BU Agg)'] = nums.cite(f'{key}.two_way_Own_vs_two_way_Agg.dm_p', rc_agg['dm_p_two_sided'], contr_src, csv_sel(w_agg, 'dm_p_two_sided'), PVAL)
            nums.cite(f'{key}.two_way_Own_vs_two_way_Agg.ratio', rc_agg['ratio_vs_direct_agg'], contr_src, csv_sel(w_agg, 'ratio_vs_direct_agg'), RATIO)
            w_bvar = dict(period=period, horizon=h, model='two_way_BVAR_Own', benchmark='direct_BVAR_Agg')
            rc_bv = select_row(contr, w_bvar)
            nums.cite(f'{key}.two_way_BVAR_Own_vs_direct_BVAR_Agg.ratio', rc_bv['ratio_vs_direct_agg'], contr_src, csv_sel(w_bvar, 'ratio_vs_direct_agg'), RATIO)
            nums.cite(f'{key}.two_way_BVAR_Own_vs_direct_BVAR_Agg.dm_p', rc_bv['dm_p_two_sided'], contr_src, csv_sel(w_bvar, 'dm_p_two_sided'), PVAL)
            # Also cite ratios relative to the direct macro-only VAR (no WARN) for Figure bottomup_vs_macro
            w_mac = dict(period=period, horizon=h, model='direct_Macro', benchmark='direct_Agg')
            r_mac = select_row(summ, w_mac)
            for m_vs in ('direct_Agg', 'two_way_Macro', 'two_way_Agg', 'two_way_Own', 'direct_BVAR_Agg', 'two_way_BVAR_Own'):
                wm = dict(period=period, horizon=h, model=m_vs, benchmark='direct_Agg')
                rm = select_row(summ, wm)
                nums.cite(
                    f'bu.vs_macro.{period}.h{h}.{m_vs}.ratio',
                    float(rm['rmspe_model']) / float(r_mac['rmspe_model']),
                    summ_src,
                    ratio_sel(summ_src, csv_sel(wm, 'rmspe_model'), summ_src, csv_sel(w_mac, 'rmspe_model')),
                    RATIO,
                )
            rows.append(row)
    return pd.DataFrame(rows)


def figure_bottomup_benchmarks(summ):
    """Two-panel RMSPE curves relative to direct aggregate WARN VAR: (a) 2009-17, (b) 2011-17."""
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.75), sharex=True)
    specs = (
        ('two_way_Own', 'Bottom-up Goods/Services (own WARN)', BU_COLORS['two_way_Own'], '-', 'o', 1.6),
        ('four_group_Own', 'Bottom-up 4-group (own WARN)', BU_COLORS['four_group_Own'], '-', 's', 1.2),
        ('two_way_Agg', 'Bottom-up Goods/Services (agg. WARN)', BU_COLORS['two_way_Agg'], '--', None, 1.2),
        ('direct_BVAR_Agg', 'Direct Minnesota BVAR (agg. WARN)', BU_COLORS['direct_BVAR_Agg'], '-.', None, 1.2),
        ('two_way_BVAR_Own', 'Bottom-up Minnesota BVAR (own WARN)', BU_COLORS['two_way_BVAR_Own'], ':', '^', 1.3),
    )
    for ax, (period, title) in zip(axes, (('historical', '(a) 2009–2017 origins (n = 108)'),
                                          ('late_2011_17', '(b) 2011–2017 origins (n = 84)'))):
        sub = summ[(summ['period'] == period) & (summ['benchmark'] == 'direct_Agg')]
        for model, label, color, ls, marker, lw in specs:
            d = sub[sub['model'] == model].sort_values('horizon')
            ax.plot(d['horizon'], d['ratio_vs_direct_agg'], color=color, ls=ls,
                    marker=marker, ms=2.8 if marker else 0, lw=lw, label=label)
        _style(ax, ylim=(0.70, 1.18))
        ax.set_xticks([0, 2, 4, 6, 8, 10, 12])
        ax.set_title(title, loc='left')
    axes[0].set_ylabel('Relative RMSPE\n(model / direct agg. WARN VAR)')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=3, frameon=False, fontsize=6.4)
    fig.tight_layout(rect=(0, 0.11, 1, 1))
    return fig


def figure_bottomup_vs_macro(summ):
    """Two-panel RMSPE curves relative to direct macro-only VAR (no WARN): (a) 2009-17, (b) 2011-17."""
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.85), sharex=True)
    specs = (
        ('direct_Agg', 'Direct aggregate WARN (OLS)', '#4D4D4D', '--', None, 1.35),
        ('two_way_Macro', 'Bottom-up Goods/Services, no WARN (OLS)', BU_COLORS['two_way_Macro'], '-.', None, 1.15),
        ('two_way_Agg', 'Bottom-up Goods/Services, agg. WARN (OLS)', BU_COLORS['two_way_Agg'], '--', None, 1.15),
        ('two_way_Own', 'Bottom-up Goods/Services, own WARN (OLS)', BU_COLORS['two_way_Own'], '-', 'o', 1.6),
        ('direct_BVAR_Agg', 'Direct aggregate WARN (BVAR)', BU_COLORS['direct_BVAR_Agg'], '-.', None, 1.15),
        ('two_way_BVAR_Own', 'Bottom-up Goods/Services, own WARN (BVAR)', BU_COLORS['two_way_BVAR_Own'], ':', '^', 1.35),
    )
    for ax, (period, title) in zip(axes, (('historical', '(a) 2009–2017 origins (n = 108)'),
                                          ('late_2011_17', '(b) 2011–2017 origins (n = 84)'))):
        sub = summ[(summ['period'] == period) & (summ['benchmark'] == 'direct_Agg')]
        mac = sub[sub['model'] == 'direct_Macro'].set_index('horizon')['rmspe_model']
        for model, label, color, ls, marker, lw in specs:
            d = sub[sub['model'] == model].sort_values('horizon')
            ratio = d['rmspe_model'].to_numpy(float) / d['horizon'].map(mac).to_numpy(float)
            ax.plot(d['horizon'], ratio, color=color, ls=ls,
                    marker=marker, ms=2.8 if marker else 0, lw=lw, label=label)
        _style(ax, ylim=(0.58, 1.18))
        ax.set_xticks([0, 2, 4, 6, 8, 10, 12])
        ax.set_title(title, loc='left')
    axes[0].set_ylabel('Relative RMSPE\n(model / macro-only VAR)')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=2, frameon=False, fontsize=6.4)
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    return fig


def placebo_table(placebo_df, src, nums, helpers, prefix, benchmark='direct_Agg'):
    """Clean 999-draw placebo summary table for two_way or four_group."""
    select_row, csv_sel = helpers['select_row'], helpers['csv_sel']
    rows = []
    for kind in ('OLS', 'BVAR'):
        for period, plabel in BU_PERIODS.items():
            for h in BU_HORIZONS:
                w = dict(kind=kind, benchmark=benchmark, period=period, horizon=h)
                r = select_row(placebo_df, w)
                k = f'{prefix}.{kind}.{period}.h{h}'
                cite = lambda name, col, rd: nums.cite(f'{k}.{name}', r[col], src, csv_sel(w, col), rd)
                rows.append({
                    'Estimator': kind,
                    'Period': plabel,
                    'h': h,
                    'n': cite('n', 'n', COUNT),
                    'R': cite('r_complete', 'r_complete', COUNT),
                    'Real ratio': cite('real_ratio', 'real_ratio', RATIO),
                    'Placebo 5%': cite('p05', 'placebo_ratio_p05', RATIO),
                    'Placebo med.': cite('p50', 'placebo_ratio_p50', RATIO),
                    'Placebo p (ratio)': cite('p_ratio', 'placebo_p_ratio', PVAL),
                    'Real DM': cite('real_dm', 'real_dm', RATIO),
                    'Placebo p (DM)': cite('p_dm', 'placebo_p_dm', PVAL),
                })
    # Also cite h=9 in historical OLS/BVAR for prose
    for kind in ('OLS', 'BVAR'):
        w = dict(kind=kind, benchmark=benchmark, period='historical', horizon=9)
        r = select_row(placebo_df, w)
        nums.cite(f'{prefix}.{kind}.historical.h9.p_ratio', r['placebo_p_ratio'], src, csv_sel(w, 'placebo_p_ratio'), PVAL)
        nums.cite(f'{prefix}.{kind}.historical.h9.p_dm', r['placebo_p_dm'], src, csv_sel(w, 'placebo_p_dm'), PVAL)
    return pd.DataFrame(rows)


def figure_placebo_bands(placebo_df, period='historical', title_suffix='2009–2017 origins'):
    """Two-panel OLS and BVAR real ratios against 999-draw employer-block random splits."""
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.65), sharex=True)
    for ax, (kind, title, color) in zip(
        axes,
        (('OLS', f'(a) OLS VAR(2), {title_suffix}', BU_COLORS['two_way_Own']),
         ('BVAR', f'(b) Minnesota BVAR(2), {title_suffix}', BU_COLORS['two_way_BVAR_Own'])),
    ):
        d = placebo_df[(placebo_df['kind'] == kind) & (placebo_df['benchmark'] == 'direct_Agg')
                       & (placebo_df['period'] == period)].sort_values('horizon')
        ax.fill_between(d['horizon'], d['placebo_ratio_p05'], d['placebo_ratio_p95'],
                        color=color, alpha=0.10, lw=0, label='999 random splits: 5th–95th pct.')
        ax.fill_between(d['horizon'], d['placebo_ratio_p05'], d['placebo_ratio_p50'],
                        color=color, alpha=0.22, lw=0, label='999 random splits: 5th pct.–median')
        ax.plot(d['horizon'], d['placebo_ratio_p50'], color=color, lw=1.0, ls=':', label='Placebo median')
        ax.plot(d['horizon'], d['real_ratio'], color=color, lw=1.6, marker='o', ms=2.8, label='Real LLM Goods/Services split')
        _style(ax)
        ax.set_xticks([0, 2, 4, 6, 8, 10, 12])
        ax.set_title(title, loc='left')
    axes[0].set_ylabel('Relative RMSPE\n(bottom-up Own / direct Agg)')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=2, frameon=False, fontsize=6.8)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    return fig


def figure_placebo_histograms(real_df, npz_path, ces_df):
    """Exact 999-draw empirical null histograms at h=3: (a) OLS 2009-17, (b) BVAR 2011-17."""
    npz = np.load(npz_path)
    preds = npz['preds']
    origins = pd.DatetimeIndex(npz['origins'])
    horizons = list(npz['horizons'])
    h_i = horizons.index(3)
    uspriv_diff = ces_df['USPRIV'].diff()
    real = real_df.copy()
    real['origin_date'] = pd.to_datetime(real['origin_date'])
    real['target_date'] = pd.to_datetime(real['target_date'])
    real['act'] = real['target_date'].map(uspriv_diff)

    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.45))
    panels = (
        (0, 'OLS', 'direct_OLS_Agg', 'two_way_Own_OLS', '2009-01-01', '2017-12-01',
         '(a) OLS, 2009–2017 (h = 3, n = 108)', BU_COLORS['two_way_Own']),
        (1, 'BVAR', 'direct_BVAR_Agg', 'two_way_Own_BVAR', '2011-01-01', '2017-12-01',
         '(b) Minnesota BVAR, 2011–2017 (h = 3, n = 84)', BU_COLORS['two_way_BVAR_Own']),
    )
    for ax, (k_i, kind, b_name, m_name, lo, hi, title, color) in zip(axes, panels):
        pmask = (origins >= lo) & (origins <= hi)
        sub = real[(real['horizon'] == 3) & (real['origin_date'].isin(origins[pmask]))]
        b = sub[sub['model'] == b_name].set_index('origin_date')[['pred_d_uspriv', 'act']]
        m = sub[sub['model'] == m_name].set_index('origin_date')[['pred_d_uspriv']]
        j = b.join(m, lsuffix='_b', rsuffix='_m', how='inner').dropna().sort_index()
        pos = origins.get_indexer(j.index)
        act = j['act'].to_numpy()
        rb = float(np.sqrt(np.mean((act - j['pred_d_uspriv_b'].to_numpy()) ** 2)))
        rm = float(np.sqrt(np.mean((act - j['pred_d_uspriv_m'].to_numpy()) ** 2)))
        real_ratio = rm / rb
        e_mat = act[:, None] - preds[pos, :, k_i, h_i]
        good = np.isfinite(e_mat).all(axis=0)
        p_ratios = np.sqrt(np.mean(e_mat[:, good] ** 2, axis=0)) / rb
        rank = 1 + int(np.sum(p_ratios <= real_ratio))
        pval = rank / (int(good.sum()) + 1)

        counts_h, _, _ = ax.hist(p_ratios, bins=32, color=color, alpha=0.35, edgecolor='white', lw=0.4, label='999 random splits')
        ax.set_ylim(0, float(np.max(counts_h)) * 1.32)
        ax.axvline(1.0, color=BU_COLORS['baseline'], ls='--', lw=1.0, label='Direct Agg benchmark (= 1)')
        ax.axvline(real_ratio, color=color, lw=1.8, label=f'Real LLM split ({real_ratio:.3f}; rank {rank}/1,000, p = {pval:.3f})')
        ax.set_xlabel('RMSPE ratio (bottom-up Own / direct Agg)')
        ax.set_title(title, loc='left')
        ax.legend(frameon=False, fontsize=6.4, loc='upper right')
        for side in ('top', 'right'):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel('Number of random splits')
    fig.tight_layout()
    return fig


def robustness_table(wl_summ, wl_src, wl_contr, wl_csrc, alf_summ, alf_src, alf_3rd, alf_3src, nums, helpers):
    """Combined Check C (T-2 WARN lag) and Check D (ALFRED real-time CES) robustness table."""
    select_row, csv_sel = helpers['select_row'], helpers['csv_sel']
    rows = []
    for period, plabel in BU_PERIODS.items():
        for h in BU_HORIZONS:
            k = f'bu.robust.{period}.h{h}'
            w_wl = dict(period=period, horizon=h, model='two_way_Own', benchmark='direct_Agg')
            rw = select_row(wl_summ, w_wl)
            w_wla = dict(period=period, horizon=h, model='two_way_Own', benchmark='two_way_Agg')
            rwa = select_row(wl_contr, w_wla)
            w_af = dict(period=period, horizon=h, model='two_way_Own', benchmark='direct_Agg')
            raf = select_row(alf_summ, w_af)
            w_a3 = dict(period=period, horizon=h, model='two_way_Own', benchmark='direct_Agg')
            ra3 = select_row(alf_3rd, w_a3)
            w_abv = dict(period=period, horizon=h, model='two_way_BVAR_Own', benchmark='direct_BVAR_Agg')
            rabv = select_row(alf_3rd, w_abv)
            nums.cite(f'{k}.alfred_3rd_bvar.ratio', rabv['ratio'], alf_3src, csv_sel(w_abv, 'ratio'), RATIO)
            nums.cite(f'{k}.alfred_3rd_bvar.dm_p', rabv['dm_p_two_sided'], alf_3src, csv_sel(w_abv, 'dm_p_two_sided'), PVAL)
            rows.append({
                'Period': plabel,
                'h': h,
                'n (T-2)': nums.cite(f'{k}.warnlag.n', rw['n'], wl_src, csv_sel(w_wl, 'n'), COUNT),
                'T-2 vs direct': nums.cite(f'{k}.warnlag.ratio', rw['ratio_vs_direct_agg'], wl_src, csv_sel(w_wl, 'ratio_vs_direct_agg'), RATIO),
                'T-2 DM p': nums.cite(f'{k}.warnlag.dm_p', rw['dm_p_two_sided'], wl_src, csv_sel(w_wl, 'dm_p_two_sided'), PVAL),
                'T-2 vs BU Agg': nums.cite(f'{k}.warnlag_vs_buagg.ratio', rwa['ratio_vs_direct_agg'], wl_csrc, csv_sel(w_wla, 'ratio_vs_direct_agg'), RATIO),
                'ALFRED Final': nums.cite(f'{k}.alfred_final.ratio', raf['ratio_vs_direct_agg'], alf_src, csv_sel(w_af, 'ratio_vs_direct_agg'), RATIO),
                'Final DM p': nums.cite(f'{k}.alfred_final.dm_p', raf['dm_p_two_sided'], alf_src, csv_sel(w_af, 'dm_p_two_sided'), PVAL),
                'ALFRED 3rd-pr.': nums.cite(f'{k}.alfred_3rd.ratio', ra3['ratio'], alf_3src, csv_sel(w_a3, 'ratio'), RATIO),
                '3rd-pr. DM p': nums.cite(f'{k}.alfred_3rd.dm_p', ra3['dm_p_two_sided'], alf_3src, csv_sel(w_a3, 'dm_p_two_sided'), PVAL),
            })
    return pd.DataFrame(rows)


def figure_robustness(wl_summ, alf_summ, alf_3rd):
    """Two-panel robustness figure: (a) T-2 WARN lag, (b) ALFRED real-time CES vintages."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 2.75), sharex=True)
    # Panel (a): Check C T-2 WARN lag, 2009-17
    sub_wl = wl_summ[(wl_summ['period'] == 'historical') & (wl_summ['benchmark'] == 'direct_Agg')]
    for model, label, color, ls, marker in (
        ('two_way_Own', 'Bottom-up Own (OLS)', BU_COLORS['two_way_Own'], '-', 'o'),
        ('two_way_Agg', 'Bottom-up Agg WARN (OLS)', BU_COLORS['two_way_Agg'], '--', None),
        ('two_way_BVAR_Own', 'Bottom-up Own (BVAR)', BU_COLORS['two_way_BVAR_Own'], ':', '^'),
        ('direct_BVAR_Agg', 'Direct Agg (BVAR)', BU_COLORS['direct_BVAR_Agg'], '-.', None),
    ):
        d = sub_wl[sub_wl['model'] == model].sort_values('horizon')
        a.plot(d['horizon'], d['ratio_vs_direct_agg'], color=color, ls=ls,
               marker=marker, ms=2.6 if marker else 0, lw=1.4 if model == 'two_way_Own' else 1.15, label=label)
    _style(a, ylim=(0.78, 1.10))
    a.set_xticks([0, 2, 4, 6, 8, 10, 12])
    a.set_ylabel('Relative RMSPE (vs. direct Agg VAR)')
    a.set_title('(a) Uniform T–2 WARN lag (2009–2017)', loc='left')
    a.legend(frameon=False, fontsize=6.2, loc='upper right')

    # Panel (b): Check D ALFRED real-time CES, two_way_Own / direct_Agg
    for df, col, period, label, color, ls, marker in (
        (alf_summ, 'ratio_vs_direct_agg', 'historical', '2009–17, final realizations', BU_COLORS['two_way_Own'], '-', 'o'),
        (alf_3rd, 'ratio', 'historical', '2009–17, 3rd-print ALFRED', BU_COLORS['two_way_Own'], '--', None),
        (alf_summ, 'ratio_vs_direct_agg', 'late_2011_17', '2011–17, final realizations', BU_COLORS['two_way_BVAR_Own'], '-', 's'),
        (alf_3rd, 'ratio', 'late_2011_17', '2011–17, 3rd-print ALFRED', BU_COLORS['two_way_BVAR_Own'], '--', None),
    ):
        d = df[(df['period'] == period) & (df['benchmark'] == 'direct_Agg') & (df['model'] == 'two_way_Own')].sort_values('horizon')
        b.plot(d['horizon'], d[col], color=color, ls=ls, marker=marker, ms=2.6 if marker else 0, lw=1.35, label=label)
    _style(b, ylim=(0.78, 1.10))
    b.set_xticks([0, 2, 4, 6, 8, 10, 12])
    b.set_title('(b) Origin-dated ALFRED CES vintages', loc='left')
    b.legend(frameon=False, fontsize=6.2, loc='upper right')
    fig.tight_layout()
    return fig


def granularity_table(stage1_summ, stage1_src, nums, helpers):
    """Appendix table comparing 2-way, 4-group and 10-way Own bottom-up across periods."""
    select_row, csv_sel = helpers['select_row'], helpers['csv_sel']
    rows = []
    for period, plabel in BU_PERIODS.items():
        for h in BU_HORIZONS:
            k = f'bu.granularity.{period}.h{h}'
            row = {'Period': plabel, 'h': h}
            for m, col_label in (('two_way_Own', '2-way (Goods/Serv.)'), ('four_group_Own', '4-group'), ('ten_way_Own', '10-supersector')):
                w = dict(period=period, horizon=h, model=m, benchmark='direct_Agg')
                r = select_row(stage1_summ, w)
                if 'n' not in row:
                    row['n'] = nums.cite(f'{k}.n', r['n'], stage1_src, csv_sel(w, 'n'), COUNT)
                row[col_label] = nums.cite(f'{k}.{m}.ratio', r['ratio_vs_direct_agg'], stage1_src, csv_sel(w, 'ratio_vs_direct_agg'), RATIO)
            rows.append(row)
    return pd.DataFrame(rows)
