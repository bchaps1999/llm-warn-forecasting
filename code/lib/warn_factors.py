"""Fit descriptive one-factor AR(1) WARN intensity and composition models.

Python extends the existing K&L Kalman/EM numerical code rather than introducing
an R implementation. Inputs: monthly pandas T-by-state rate/share panels with
NaN observation masks, and an aligned pooled-rate or mean-residual sign anchor.
Outputs: factor Series, conditional posterior standard errors, loadings, transformed inputs and JSON-safe
numerical diagnostics; composition residuals preserve missing months. No files,
network, API keys or paid calls. Full-sample descriptive estimation is not a
pseudo-real-time forecast; forecast_pipeline passes strictly origin-truncated
panels and recomputes calendar effects and composition regressions. No failed-fit fallback or unobserved-history zeros.
"""

import numpy as np
import pandas as pd

import dfm_em

AR_BOUNDS = (-.999, .999)
ROOT_REAL_TOLERANCE = 1e-9


def _transition_objective(ar, transitions, s00, s11, s10):
    variance = 1 - ar * ar
    return transitions * np.log(variance) + (s11 - 2 * ar * s10 + ar * ar * s00) / variance


def _constrained_transition(F, P, cov, previous_ar):
    """Globally minimize the stationary-unit-variance transition objective.

    Include all T transitions from smoothed F0 through FT, even missing months.
    The fixed N(0,1) initial prior has no parameter-dependent objective term.
    All real derivative-cubic roots in the frozen bounds and both endpoints
    are compared with the previous feasible AR, ensuring no objective increase.
    Roots are numerically real when abs(imag)<=1e-9*max(1,abs(real)).
    """
    transitions = F.shape[1] - 1
    if (F.shape != (1, transitions + 1) or P.shape != (1, 1, transitions + 1)
            or cov.shape != (1, 1, transitions) or transitions < 1
            or not all(np.isfinite(v).all() for v in (F, P, cov))):
        raise RuntimeError('Invalid smoothed transition moments')
    if not np.isfinite(previous_ar) or not AR_BOUNDS[0] <= previous_ar <= AR_BOUNDS[1]:
        raise RuntimeError('Previous AR must be feasible within frozen bounds')
    s00 = float(np.sum(F[0, :-1] ** 2 + P[0, 0, :-1]))
    s11 = float(np.sum(F[0, 1:] ** 2 + P[0, 0, 1:]))
    s10 = float(np.sum(F[0, :-1] * F[0, 1:] + cov[0, 0, :]))
    if not np.isfinite([s00, s11, s10]).all():
        raise RuntimeError('Nonfinite summed transition moments')
    roots = np.roots([transitions, -s10, s00 + s11 - transitions, -s10])
    candidates = [previous_ar, *AR_BOUNDS]
    for root in roots:
        if abs(root.imag) <= ROOT_REAL_TOLERANCE * max(1, abs(root.real)) and AR_BOUNDS[0] <= root.real <= AR_BOUNDS[1]:
            candidates.append(float(root.real))
    objectives = [_transition_objective(a, transitions, s00, s11, s10) for a in candidates]
    if not np.isfinite(objectives[0]):
        raise RuntimeError('Nonfinite previous transition objective')
    feasible = [(float(value), float(ar)) for ar, value in zip(candidates, objectives) if np.isfinite(value)]
    objective, ar = min(feasible, key=lambda item: item[0])
    details = dict(transitions=transitions, S00=s00, S11=s11, S10=s10,
                   previous_objective=float(objectives[0]), objective=objective,
                   objective_change=objective - float(objectives[0]),
                   boundary=ar in AR_BOUNDS)
    return np.array([[ar]]), np.array([[1 - ar * ar]]), details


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
    # Unit-PCA loadings stay unchanged: constrain only the initialization AR.
    initial_ols_ar = float(factor[:-1] @ factor[1:] / denominator)
    ar = float(np.clip(initial_ols_ar, *AR_BOUNDS))
    loading = np.empty((values.shape[1], 1)); measurement = np.zeros((values.shape[1], values.shape[1]))
    for state in range(values.shape[1]):
        mask = observed[:, state]
        denominator = float(factor[mask] @ factor[mask])
        if denominator <= 0:
            raise RuntimeError('Initial loading is unidentified')
        loading[state, 0] = factor[mask] @ values[mask, state] / denominator
        measurement[state, state] = np.mean((values[mask, state] - loading[state, 0] * factor[mask]) ** 2)
    parameters = _normalize(np.array([[ar]]), np.array([[1 - ar * ar]]), loading, measurement, floor, floor_counts)
    return (*parameters, dict(initial_ar=ar, initial_ols_ar=initial_ols_ar,
                              initial_ar_clipped=ar != initial_ols_ar))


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
    Each M-step globally solves the constrained AR transition objective on
    [-.999,.999], with Q=1-a² and fixed initial N(0,1). Initialization uses a
    unit-PCA factor and bounded OLS AR; loadings are never iteratively rescaled.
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
    A, Q, loading, R, initialization = _initial(values, observed, r_floor, floors)
    zero = np.zeros((1, 1)); prior = np.ones((1, 1))
    F, P, cov, likelihood = dfm_em.kalman_func(zero, prior, values, loading, R, A, Q, mask)
    history = [float(likelihood)]
    if not np.isfinite(likelihood) or not all(np.isfinite(v).all() for v in (F, P, cov)):
        raise RuntimeError('Nonfinite initial Kalman output')
    converged = False; relative = None; transition_updates = []
    for iteration in range(1, max_iterations + 1):
        # Reuse only the measurement M-step; unconstrained A/Q are discarded.
        _, _, candidate_loading, candidate_R = dfm_em.maximize_func(values, mask, R, F, P, cov)
        A, Q, update = _constrained_transition(F, P, cov, float(A[0, 0]))
        transition_updates.append(update)
        # Q/(1-a²) is exactly one, so this guard/floor cannot rescale loadings.
        A, Q, loading, R = _normalize(A, Q, candidate_loading, candidate_R, r_floor, floors)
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
        ar_bounds=list(AR_BOUNDS), ar_boundary_estimate=float(A[0, 0]) in AR_BOUNDS,
        initialization=initialization, root_real_tolerance=ROOT_REAL_TOLERANCE,
        ar_boundary_iterations=sum(update['boundary'] for update in transition_updates),
        transition_m_step='Global derivative-cubic roots and endpoints; Q=1-a²; fixed N(0,1) prior; no iterative loading rescaling',
        transition_updates=transition_updates,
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
    return dict(factor=pd.Series(factor, index=frame.index, name='factor'),
                standard_error=pd.Series(np.sqrt(np.maximum(P[0, 0, 1:], 0)), index=frame.index, name='standard_error'), loadings=loadings,
                transformed=transformed, diagnostics=diagnostics, calendar_effects=month_effects,
                adjusted=processed, observation_mask=transformed.notna(),
                source_observation_mask=frame.notna())


def composition_residuals(shares, aggregate, *, exclude_unidentified=False):
    """OLS state T shares on calendar indicators + aggregate factor, without logs.

    Callers supply NaN shares outside observed positive-total months; zero shares
    with positive totals are genuine observations. Only jointly observed share
    and aggregate months enter each state regression. Residuals/masks remain on
    the full calendar. Coefficients/coverage are JSON-safe in result.attrs. With explicit
    exclude_unidentified=True, an unidentified state remains all-NaN and is
    recorded; the source universe/worker allocation is never changed.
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
            if not exclude_unidentified:
                raise ValueError(f'Composition regression is unidentified or has no residual degrees of freedom: {state}')
            diagnostics[str(state)] = dict(excluded='unidentified_origin_regression',
                observed_share_months=int(np.isfinite(values).sum()), fitted_months=int(valid.sum()),
                rank=int(rank), required_columns=int(design.shape[1]))
            continue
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
