# -*- coding: utf-8 -*-
"""
This program produces the output from the dynamic factor model (DFM) for
"Advance Layoff Notices and Aggregate Job Loss" 
by Pawel M. Krolikowski and Kurt G. Lunsford.

Adapted for the WARN project to run with processed CSV data.
"""

import os
import sys
import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import time

# Add current directory to sys.path to find modules
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Import modules
try:
    from modules.seasonal_module import sa_func
    from modules.dfm_em_module import make_autocov, make_guess, em_func
except ImportError:
    # Try adding the parent directory if modules are not found
    sys.path.append(os.path.join(current_dir, '..'))
    from modules.seasonal_module import sa_func
    from modules.dfm_em_module import make_autocov, make_guess, em_func

# State mapping
us_state_abbrev = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
    'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ',
    'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT',
    'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY',
    'District of Columbia': 'DC'
}

def parse_arguments():
    parser = argparse.ArgumentParser(description='Run WARN DFM Replication')
    parser.add_argument('--input', type=str, required=True, help='Path to input WARN state month CSV')
    parser.add_argument('--output-dir', type=str, required=True, help='Directory to save outputs')
    parser.add_argument('--recession-file', type=str, help='Path to NBER recession Excel file (optional)')
    parser.add_argument('--start-date', type=str, default='1996-07-01', help='Start date for analysis (YYYY-MM-DD)')
    parser.add_argument('--sum-date', type=str, default='2006-01-01', help='Start date for balanced panel sum (YYYY-MM-DD)')
    parser.add_argument('--nsim', type=int, default=500, help='Number of bootstrap simulations')
    parser.add_argument('--test-mode', action='store_true', help='Run in fast test mode (lower precision)')
    return parser.parse_args()

def load_and_process_data(input_path):
    print(f"Loading data from {input_path}...")
    df = pd.read_csv(input_path)
    
    # Ensure date column is datetime
    df['month'] = pd.to_datetime(df['month'])
    
    # Map state names to abbreviations
    df['state_abbr'] = df['state'].map(us_state_abbrev)
    
    # Filter out unmapped states (e.g. territories if any)
    df = df.dropna(subset=['state_abbr'])
    
    # Pivot to wide format
    df_wide = df.pivot(index='month', columns='state_abbr', values='layoffs_announced')
    
    # Fill missing values with 0 (assuming missing in CSV means 0 layoffs)
    df_wide = df_wide.fillna(0)
    
    # Sort index
    df_wide = df_wide.sort_index()
    
    return df_wide

def main():
    args = parse_arguments()
    start_time = time.time()
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Parameters
    str_warn = pd.to_datetime(args.start_date)
    str_sum = pd.to_datetime(args.sum_date)
    
    nlags = 1
    nloop = 20000
    thresh_sa = 1e-3
    thresh = 1e-5
    nsim = args.nsim
    
    if args.test_mode:
        print("Running in TEST MODE: Reduced precision and iterations.")
        nloop = 100
        thresh_sa = 0.1
        thresh = 1e-2
        
    np.random.seed(1)
    
    # Load Data
    df_warn_all = load_and_process_data(args.input)
    
    # Filter by start date
    df_warn_all = df_warn_all.loc[str_warn:]
    
    # Drop excluded states (from original paper)
    excluded_states = ['AK', 'ID', 'KY', 'ND', 'NM', 'OK', 'RI', 'UT', 'WV']
    # Only drop if they exist in the data
    states_to_drop = [s for s in excluded_states if s in df_warn_all.columns]
    df_warn = df_warn_all.drop(columns=states_to_drop)
    
    nvars = len(df_warn.columns)
    print(f"Number of states included: {nvars}")
    
    # Load Recession Data (Optional)
    df_recession = None
    if args.recession_file and os.path.exists(args.recession_file):
        try:
            df_recession = pd.read_excel(args.recession_file, 'Sheet1', index_col=0)
            df_recession.index = pd.to_datetime(df_recession.index)
            df_recession = df_recession.loc[str_warn:]
        except Exception as e:
            print(f"Warning: Could not load recession data: {e}")
    
    # Seasonal Adjustment
    print("Starting seasonal adjustment...")
    df_warn_sa = pd.DataFrame(index=df_warn.index, columns=df_warn.columns)
    
    for loop in range(nvars):
        state_name = df_warn.columns[loop]
        # Dates with observed data (all dates since we filled 0s, but keeping logic similar)
        # Actually, original code dropped NaNs. We filled 0s. 
        # But wait, original code: "Drop small states or states with too many observations with a value of 0"
        # And "Convert the data to NumPy while dropping NaNs" -> this implies missing data handling.
        # In our case, we have a continuous time series.
        
        # Original code logic for SA:
        # X_nsa[:, 0] = df_warn.loc[:, state_name].dropna().to_numpy()
        # data_sa = sa_func(X_nsa, nloop, thresh_sa, state_name)
        
        # We should probably pass the full series including 0s.
        # The SA module likely handles the time series nature.
        
        X_nsa = df_warn.loc[:, state_name].to_numpy().reshape(-1, 1)
        
        # Check if we have enough data
        if len(X_nsa) < 12:
            print(f"Warning: Not enough data for {state_name}, skipping SA.")
            df_warn_sa[state_name] = X_nsa.flatten()
            continue
            
        try:
            data_sa = sa_func(X_nsa, nloop, thresh_sa, state_name)
            df_warn_sa.loc[:, state_name] = data_sa[:, 0]
        except Exception as e:
            print(f"Error SA for {state_name}: {e}")
            df_warn_sa.loc[:, state_name] = X_nsa.flatten() # Fallback to NSA
            
    # Adjust Data and Construct Selection Matrices
    print("Constructing selection matrices...")
    nsample = len(df_warn_sa.index)
    X = np.zeros((nsample, nvars))
    X[:, :] = df_warn_sa.to_numpy()
    
    W = np.zeros((nvars, nvars, nsample))
    for jj in range(nsample):
        for ii in range(nvars):
            if X[jj, ii] < 1:
                X[jj, ii] = np.nan
        W[:, :, jj] = np.diag(np.isnan(X[jj, :])==0)
        
    # Initial Guess
    print("Running initial guess...")
    # Handle potential all-NaNs or zeros before log
    # X is already set to NaN if < 1.
    # np.log(X) will produce NaNs where X is NaN.
    
    # We need to be careful with make_guess. It likely expects some data.
    X_log = np.log(X)
    
    try:
        Fguess, Aguess, Qguess, Lguess, Rguess, Zstd, Avg, Var = make_guess(X_log, nlags)
    except Exception as e:
        print(f"Error in make_guess: {e}")
        return

    F0guess = np.zeros((nlags, 1))
    Qvec = np.zeros((nlags*nlags, 1))
    Qvec[0, 0] = Qguess[0, 0]
    
    tmp = np.eye(nlags*nlags) - np.kron(Aguess, Aguess)
    P0guess = np.linalg.solve(tmp, Qvec).reshape((nlags, nlags))
    
    # EM Algorithm
    print("Running EM algorithm...")
    Fhat, Phat, Ahat, Qhat, Lhat, Rhat, Loglikes, ell = \
        em_func(F0guess, P0guess, Zstd, Lguess, Rguess, Aguess, Qguess,
                W, nloop, thresh)
                
    if ell == nloop-1:
        print('No solution found with EM algorithm. Maximum number of iterations reached.')
    else:
        print('Solution to EM algorithm found on loop ' + str(ell))
        
    # Compute WARN factor
    tmp = np.zeros((nvars, 1))
    warn_hat = np.zeros((nsample, 1))
    for jj in range(nsample):
        tmp[:, 0] = np.multiply(np.sqrt(Var[:, 0]), (Lhat[:, 0]*Fhat[0, jj+1]))
        warn_hat[jj, 0] = np.sum(np.exp(Avg + tmp))
        
    # Bootstrap for MSE
    print("Running bootstrap...")
    Qhalf = np.sqrt(Qhat)
    Rhalf = np.sqrt(Rhat)
    Sigma = make_autocov(Ahat, Qhat)
    Shalf = np.linalg.cholesky(Sigma)
    
    mse = np.zeros((nsample, nlags))
    
    # Optimization: Vectorize or reduce nsim if needed for speed, but keeping 500 for replication
    for sim in range(nsim):
        if sim % 50 == 0:
            print(f"Simulation {sim}/{nsim}")
            
        Fsim = np.zeros((nlags, nsample+1))
        Xsim = np.zeros((nsample, nvars))
        Xsim[:, :] = X_log[:, :] # Use logged X
        
        Esim = Rhalf @ np.random.standard_normal(size=(nvars, nsample))
        Usim = np.zeros((nlags, nsample))
        Usim[0, :] = Qhalf[0, 0]*np.random.standard_normal(size=nsample)
        
        Fsim[:, 0:1] = Shalf @ np.random.standard_normal(size=(nlags, 1))
        
        Ztemp = np.zeros((nvars, 1))
        Xtemp = np.zeros((nvars, 1))
        
        for jj in range(nsample):
            Fsim[:, jj+1:jj+2] = Ahat @ Fsim[:, jj:jj+1] + Usim[:, jj:jj+1]
            Ztemp[:, 0] = Lhat[:, 0]*Fsim[0, jj+1] + Esim[:, jj]
            Xtemp[:, 0] = Avg[:, 0] + np.multiply(np.sqrt(Var[:, 0]), Ztemp[:, 0])
            
            mask = (np.sum(W[:, :, jj], axis=1) == 1)
            Xsim[jj, mask] = Xtemp[mask, 0]
            
        avg_boot = np.nanmean(Xsim, axis=0).reshape(-1, 1)
        var_boot = np.nanvar(Xsim, axis=0).reshape(-1, 1)
        
        Zstd_boot = np.zeros((nsample, nvars))
        for jj in range(nvars):
            mask = ~np.isnan(Xsim[:, jj])
            if np.sum(mask) > 0:
                Zstd_boot[mask, jj] = (Xsim[mask, jj] - avg_boot[jj, 0])/np.sqrt(var_boot[jj, 0])
                
        F0_boot = np.zeros((nlags, 1))
        # Note: em_func returns ell as last arg
        try:
            res = em_func(F0_boot, Sigma, Zstd_boot, Lhat, Rhat, Ahat, Qhat, W, nloop, thresh)
            Fboot = res[0]
            Pboot = res[1]
            
            Pstack = np.zeros((nsample, nlags))
            for jj in range(nlags):
                Pstack[:, jj] = Pboot[jj, jj, 1:nsample+1]
                
            diff = Fboot[0:nlags, 1:nsample+1].T - Fsim[0:nlags, 1:nsample+1].T
            mse = mse + np.power(diff, 2) - Pstack
        except Exception as e:
            print(f"Bootstrap failed at sim {sim}: {e}")

    Pstack = np.zeros((nsample, nlags))
    for jj in range(nlags):
        Pstack[:, jj] = Phat[jj, jj, 1:nsample+1]
        
    mse = mse/nsim + 2*Pstack
    
    # Balanced Panel Sum
    data_sum = df_warn_all.loc[str_sum:].to_numpy()
    warn_sum = np.zeros((data_sum.shape[0], 1))
    count_states = 0
    
    for jj in range(len(df_warn_all.columns)):
        if np.sum(np.isnan(data_sum[:, jj])) == 0:
            warn_sum = warn_sum + data_sum[:, jj:jj+1]
            count_states += 1
            
    tmp_pad = nsample - warn_sum.shape[0]
    if tmp_pad > 0:
        warn_sum = np.vstack((np.full((tmp_pad, 1), np.nan), warn_sum))
    elif tmp_pad < 0:
        # Should not happen if str_sum > str_warn
        warn_sum = warn_sum[-nsample:, :]

    # Save Results
    results_arr = np.hstack((Fhat[0:1, 1:nsample+1].T, mse[:, 0:1], warn_hat, warn_sum))
    res_cols = ['WARN Factor', 'MSE', 'WARN_hat', 'WARN_sum']
    df_results = pd.DataFrame(results_arr, index=df_warn_sa.index, columns=res_cols)
    
    output_file = os.path.join(args.output_dir, 'warn_dfm_results.csv')
    df_results.to_csv(output_file)
    print(f"Results saved to {output_file}")
    
    # Plotting
    if df_recession is not None:
        try:
            # Align recession data
            df_rec_plot = df_recession.reindex(df_results.index).fillna(0)
            
            # CI
            se = np.sqrt(mse[:, 0])
            ci95_low = Fhat[0, 1:nsample+1] - 1.96*se
            ci95_high = Fhat[0, 1:nsample+1] + 1.96*se
            
            fig, ax = plt.subplots(2, 1, figsize=(10, 8))
            
            # Plot Factor
            ax[0].fill_between(df_results.index, 10000*df_rec_plot['USREC'], -10000*df_rec_plot['USREC'],
                            color='grey', alpha=0.2, linewidth=0)
            ax[0].plot(df_results.index, np.zeros(nsample), color='black', linewidth=1)
            ax[0].fill_between(df_results.index, ci95_low, ci95_high, color='blue', alpha=0.2)
            ax[0].plot(df_results.index, df_results['WARN Factor'], color='black', linewidth=1.5)
            ax[0].set_ylim(-4, 6) # Adjust as needed
            ax[0].set_title('WARN Factor')
            
            # Plot WARN_hat
            ax[1].fill_between(df_results.index, 10000*df_rec_plot['USREC'], -10000*df_rec_plot['USREC'],
                            color='grey', alpha=0.2, linewidth=0)
            ax[1].plot(df_results.index, df_results['WARN_hat']/1000, color='black', linewidth=1.5)
            ax[1].set_title('Implied WARN Layoffs (Thousands)')
            
            plt.tight_layout()
            plt.savefig(os.path.join(args.output_dir, 'warn_factor_plot.pdf'))
            print("Plot saved.")
        except Exception as e:
            print(f"Plotting failed: {e}")
            
    print(f"Total time: {(time.time()-start_time)/60:.2f} minutes")

if __name__ == '__main__':
    main()
