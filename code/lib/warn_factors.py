"""Fit descriptive one-factor AR(1) WARN intensity and composition models.

Python extends the existing K&L Kalman/EM numerical code rather than introducing
an R implementation. Inputs: monthly pandas T-by-state rate/share panels with
NaN observation masks, and an aligned pooled-rate or mean-residual sign anchor.
Outputs: factor Series, loadings, savable transformed inputs and JSON-safe
numerical diagnostics; composition residuals preserve missing months. No files,
network, API keys or paid calls. Full-sample descriptive estimation is not a
pseudo-real-time forecast. No failed-fit fallback or unobserved-history zeros.
"""

import numpy as np
import pandas as pd

import dfm_em


def _panel(frame):
    """Require one ordered row per consecutive calendar month, preserving masks."""
    if not isinstance(frame, pd.DataFrame) or frame.empty or frame.columns.has_duplicates:
        raise ValueError('Nonempty DataFrame with unique state columns required')
    if isinstance(frame.index, pd.PeriodIndex):
        if frame.index.freqstr != 'M':
            raise ValueError('Monthly index required')
        months = frame.index
    elif isinstance(frame.index, pd.DatetimeIndex):
        if frame.index.tz is not None:
            raise ValueError('Timezone-free monthly index required')
        months = frame.index.to_period('M')
    else:
        raise ValueError('DatetimeIndex or monthly PeriodIndex required')
    if months.hasnans or months.has_duplicates or not months.is_monotonic_increasing:
        raise ValueError('Unique ordered calendar months required')
    if not months.equals(pd.period_range(months[0], months[-1], freq='M')):
        raise ValueError('Calendar gaps must be explicit NaN rows; never compress AR lags')
    values = frame.to_numpy(dtype=float)
    if np.isinf(values).any():
        raise ValueError('Infinite panel values are invalid')
    return frame.astype(float), np.asarray(months.month)


def _aligned(series, frame):
    if not isinstance(series, pd.Series) or not series.index.equals(frame.index):
        raise ValueError('Anchor/aggregate must be a Series with identical monthly index')
    values = series.to_numpy(dtype=float)
    if np.isinf(values).any():
        raise ValueError('Infinite anchor/aggregate values are invalid')
    return values


def _normalize(A, Q, loading, R, floor, floor_counts):
    """Guard candidate AR and innovation variance BEFORE variance normalization."""
    if not all(np.isfinite(value).all() for value in (A, Q, loading, R)):
        raise RuntimeError('Nonfinite EM candidate parameters')
    ar, innovation = float(A[0, 0]), float(Q[0, 0])
    if abs(ar) >= 1:
        raise RuntimeError('EM candidate AR(1) is not stationary')
    if innovation <= 0:
        raise RuntimeError('EM candidate Q must be positive')
    variance = innovation / (1 - ar * ar)
    if not np.isfinite(variance) or variance <= 0:
        raise RuntimeError('Invalid stationary candidate variance')
    diagonal = np.diag(R).copy()
    floor_counts += diagonal < floor
    diagonal = np.maximum(diagonal, floor)
    return (np.array([[ar]]), np.array([[1 - ar * ar]]),
            loading * np.sqrt(variance), np.diag(diagonal))


def _initial(values, observed, floor, floor_counts):
    """PCA only initializes; missing zeros are masked from every likelihood step."""
    _, singular, vectors = np.linalg.svd(values, full_matrices=False)
    if not singular.size or singular[0] <= 0:
        raise RuntimeError('Factor inputs have no variation')
    factor = values @ vectors[0]
    scale = float(np.std(factor))
    if not np.isfinite(scale) or scale <= 0:
        raise RuntimeError('Degenerate initial factor')
    factor /= scale
    denominator = float(factor[:-1] @ factor[:-1])
    if denominator <= 0:
        raise RuntimeError('Initial AR is unidentified')
    ar = float(factor[:-1] @ factor[1:] / denominator)
    innovation = float(np.mean((factor[1:] - ar * factor[:-1]) ** 2))
    loading = np.empty((values.shape[1], 1)); measurement = np.zeros((values.shape[1], values.shape[1]))
    for state in range(values.shape[1]):
        mask = observed[:, state]
        denominator = float(factor[mask] @ factor[mask])
        if denominator <= 0:
            raise RuntimeError('Initial loading is unidentified')
        loading[state, 0] = factor[mask] @ values[mask, state] / denominator
        measurement[state, state] = np.mean((values[mask, state] - loading[state, 0] * factor[mask]) ** 2)
    return _normalize(np.array([[ar]]), np.array([[innovation]]), loading, measurement, floor, floor_counts)


def fit_factor(rates, anchor=None, transform=True, *, tolerance=1e-6, max_iterations=5000,
               r_floor=1e-4, likelihood_decrease_tolerance=1e-8):
    """Return factor/loadings/transformed/diagnostics; require convergence.

    Intensity: log1p, centered observed calendar-month effects, then observed
    population-standardization. Residual inputs (transform=False) receive only
    observed standardization, with mean residual as the default sign anchor.
    An explicit pooled-rate anchor is required for intensity. Every month remains
    in the AR chain, including entirely missing months; smoothed values in those
    months are model estimates, not observations. Factor stationary variance is 1.
    State columns with fewer than three observations or constant adjusted values
    are explicitly excluded from estimation; at least two informative states are
    required. Full transformed/source panels retain the original state universe.
    Reject likelihood decreases larger than likelihood_decrease_tolerance times
    max(1, abs(previous likelihood)) BEFORE checking convergence. This allowance
    covers numerical drift only; it is not permission for a deteriorating fit.
    """
    frame, calendar = _panel(rates)
    if type(max_iterations) is not int or not 1 <= max_iterations <= 5000:
        raise ValueError('max_iterations must be an integer from 1 to 5000')
    if not np.isfinite(tolerance) or tolerance <= 0 or not np.isfinite(r_floor) or r_floor <= 0:
        raise ValueError('Positive finite tolerance and measurement floor required')
    if not np.isfinite(likelihood_decrease_tolerance) or likelihood_decrease_tolerance < 0:
        raise ValueError('Finite nonnegative likelihood-decrease tolerance required')
    if len(frame) < 3:
        raise ValueError('At least three calendar months required')
    if transform and (frame.to_numpy()[np.isfinite(frame.to_numpy())] < 0).any():
        raise ValueError('Intensity rates must be nonnegative')
    if anchor is None:
        if transform:
            raise ValueError('Intensity requires an explicit pooled-rate anchor')
        anchor = frame.mean(axis=1)
    anchor_values = _aligned(anchor, frame)
    processed = np.log1p(frame) if transform else frame.copy()
    month_effects = pd.DataFrame(index=pd.Index(range(1, 13), name='calendar_month'), columns=frame.columns, dtype=float)
    if transform:
        for state in frame.columns:
            means = processed[state].groupby(calendar).mean()
            effects = means - means.mean()
            month_effects.loc[effects.index, state] = effects
            processed[state] = processed[state] - np.array([effects.get(month, np.nan) for month in calendar])
    source_observed = processed.notna().to_numpy()
    means = processed.mean(); scales = processed.std(ddof=0)
    excluded = {}; included = []
    for state, count in zip(frame.columns, source_observed.sum(axis=0)):
        if count < 3:
            excluded[str(state)] = 'insufficient_observations'
        elif not np.isfinite(scales[state]):
            raise RuntimeError(f'Nonfinite standardization scale: {state}')
        elif scales[state] <= 1e-12:
            excluded[str(state)] = 'constant_adjusted_values'
        else:
            included.append(state)
    if len(included) < 2:
        raise RuntimeError(f'Factor requires at least two informative states; excluded={excluded}')
    transformed = pd.DataFrame(np.nan, index=frame.index, columns=frame.columns)
    transformed[included] = (processed[included] - means[included]) / scales[included]
    observed = transformed[included].notna().to_numpy()
    values = transformed[included].fillna(0).to_numpy()  # Computational zeros are NEVER marked observed.
    states = len(included); mask = np.zeros((states, states, len(frame)))
    for state in range(states):
        mask[state, state, :] = observed[:, state]
    floors = np.zeros(states, dtype=int)
    A, Q, loading, R = _initial(values, observed, r_floor, floors)
    zero = np.zeros((1, 1)); prior = np.ones((1, 1))
    F, P, cov, likelihood = dfm_em.kalman_func(zero, prior, values, loading, R, A, Q, mask)
    history = [float(likelihood)]
    if not np.isfinite(likelihood) or not all(np.isfinite(v).all() for v in (F, P, cov)):
        raise RuntimeError('Nonfinite initial Kalman output')
    converged = False; relative = None
    for iteration in range(1, max_iterations + 1):
        candidate = dfm_em.maximize_func(values, mask, R, F, P, cov)
        A, Q, loading, R = _normalize(*candidate, r_floor, floors)
        F, P, cov, likelihood = dfm_em.kalman_func(zero, prior, values, loading, R, A, Q, mask)
        if not np.isfinite(likelihood) or not all(np.isfinite(v).all() for v in (F, P, cov)):
            raise RuntimeError('Nonfinite Kalman output after EM update')
        change = float(likelihood) - history[-1]
        likelihood_scale = max(1, abs(history[-1]))
        if change < -likelihood_decrease_tolerance * likelihood_scale:
            raise RuntimeError(f'Material EM likelihood decrease: change={change}, scale={likelihood_scale}, tolerance={likelihood_decrease_tolerance}')
        relative = abs(change) / likelihood_scale
        history.append(float(likelihood))
        if relative <= tolerance:
            converged = True
            break
    if not converged:
        raise RuntimeError(f'EM did not converge within {max_iterations} iterations; relative likelihood change={relative}')
    factor = F[0, 1:].copy()
    valid_anchor = np.isfinite(anchor_values) & np.isfinite(factor)
    if valid_anchor.sum() < 3:
        raise RuntimeError('Sign anchor needs at least three jointly observed months')
    centered_factor = factor[valid_anchor] - factor[valid_anchor].mean()
    centered_anchor = anchor_values[valid_anchor] - anchor_values[valid_anchor].mean()
    norm = float(np.linalg.norm(centered_factor) * np.linalg.norm(centered_anchor))
    covariance = float(centered_factor @ centered_anchor)
    if norm <= 0 or not np.isfinite(norm) or abs(covariance) / norm <= 1e-12:
        raise RuntimeError('Sign anchor is constant or orthogonal; orientation unidentified')
    sign = 1 if covariance > 0 else -1
    factor *= sign; loading *= sign
    diagnostics = dict(model='one_factor_stationary_AR1', converged=True, iterations=iteration,
        max_iterations=max_iterations, relative_likelihood_tolerance=tolerance,
        likelihood_decrease_tolerance=likelihood_decrease_tolerance,
        final_relative_likelihood_change=relative, log_likelihood=history,
        log_likelihood_decreases=int(np.sum(np.diff(history) < 0)),
        likelihood_note='K&L Gaussian kernel omits parameter-independent observation constants',
        ar=float(A[0, 0]), Q=float(Q[0, 0]), stationary_factor_variance=1.0,
        r_floor=r_floor, r_floor_events={str(state): int(count) for state, count in zip(included, floors)},
        original_state_universe=[str(state) for state in frame.columns], original_state_count=len(frame.columns),
        informative_states=[str(state) for state in included], informative_state_count=states,
        excluded_states=excluded, minimum_state_observations=3, minimum_adjusted_scale=1e-12,
        state_exclusion_policy='Uninformative factor input columns only; source notice universe and worker allocation unchanged',
        source_observed_cells=int(source_observed.sum()),
        observed_cells=int(observed.sum()), missing_cells=int((~observed).sum()),
        entirely_missing_months=int((~observed.any(axis=1)).sum()),
        observed_by_state={str(state): int(count) for state, count in zip(frame.columns, source_observed.sum(axis=0))},
        transform='log1p_then_centered_calendar_effects_then_observed_standardization' if transform else 'observed_standardization_only',
        anchor='explicit pooled-rate anchor' if transform else 'mean composition residual or explicit residual anchor',
        sign=sign, anchor_correlation=abs(covariance) / norm,
        interpretation='Full-sample descriptive factor; missing-month factor estimates are smoothed, not observed; no pseudo-real-time claim')
    loadings = pd.DataFrame(dict(loading=loading[:, 0], R=np.diag(R),
        observed_mean=means[included], observed_std=scales[included], observed_n=observed.sum(axis=0)), index=frame[included].columns)
    return dict(factor=pd.Series(factor, index=frame.index, name='factor'), loadings=loadings,
                transformed=transformed, diagnostics=diagnostics, calendar_effects=month_effects,
                adjusted=processed, observation_mask=transformed.notna(),
                source_observation_mask=frame.notna())


def composition_residuals(shares, aggregate):
    """OLS state T shares on calendar indicators + aggregate factor, without logs.

    Callers supply NaN shares outside observed positive-total months; zero shares
    with positive totals are genuine observations. Only jointly observed share
    and aggregate months enter each state regression. Residuals/masks remain on
    the full calendar. Coefficients/coverage are JSON-safe in result.attrs.
    """
    frame, calendar = _panel(shares); aggregate_values = _aligned(aggregate, frame)
    observed_values = frame.to_numpy()[np.isfinite(frame.to_numpy())]
    if ((observed_values < 0) | (observed_values > 1)).any():
        raise ValueError('Observed composition shares must lie in [0, 1]')
    residuals = pd.DataFrame(np.nan, index=frame.index, columns=frame.columns)
    diagnostics = {}
    for state in frame.columns:
        values = frame[state].to_numpy()
        valid = np.isfinite(values) & np.isfinite(aggregate_values)
        months = sorted(set(calendar[valid]))
        design = np.column_stack([*(calendar[valid] == month for month in months), aggregate_values[valid]])
        rank = np.linalg.matrix_rank(design) if valid.any() else 0
        if valid.sum() <= design.shape[1] or rank != design.shape[1]:
            raise ValueError(f'Composition regression is unidentified or has no residual degrees of freedom: {state}')
        coefficients = np.linalg.lstsq(design, values[valid], rcond=None)[0]
        residuals.loc[valid, state] = values[valid] - design @ coefficients
        diagnostics[str(state)] = dict(observed_share_months=int(np.isfinite(values).sum()),
            fitted_months=int(valid.sum()), aggregate_unavailable_months=int((np.isfinite(values) & ~np.isfinite(aggregate_values)).sum()),
            rank=int(rank), residual_degrees_of_freedom=int(valid.sum() - rank),
            calendar_coefficients={str(month): float(coef) for month, coef in zip(months, coefficients[:-1])},
            aggregate_loading=float(coefficients[-1]))
    residuals.attrs['diagnostics'] = dict(transform='unlogged share residualized on calendar month and aggregate factor',
        positive_total_policy='Caller supplies shares only for observed positive-total months; missing totals are not zero shares',
        states=diagnostics)
    return residuals
