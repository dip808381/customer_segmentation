"""
================================================================
TRAIN & PREDICT LAYS REVENUE — SEGMENT-WISE XGBOOST
================================================================
Trains 8 two-stage (classifier + regressor) models using ONLY
demographic features to predict Lays_Revenue per segment.
Can also be used to predict revenue on a new dataset.

Usage:
    # Train models
    python xgboost_lays.py train Customer_Master_Lays_25K_Segmented.xlsx

    # Predict using trained models
    python xgboost_lays.py predict new_customers.csv predictions.csv

Output:
    models/
    ├── model_metadata.json
    ├── High-Risk_Declining_Buyers_clf.json
    ├── High-Risk_Declining_Buyers_reg.json
    └── ... (16 model files total: 8 segments × 2 stages)
================================================================
"""

import pandas as pd, numpy as np, json, os, sys, warnings
warnings.filterwarnings('ignore')
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import xgboost as xgb

# ============================================================
# CONFIG & MAPPINGS
# ============================================================
MODEL_DIR = 'models'

AGE_MAP = {'18-24':0,'25-34':1,'35-44':2,'45-54':3,'55-64':4,'65+':5}
INCOME_MAP = {'<$30k':0,'$30k-$50k':1,'$50k-$75k':2,'$75k-$100k':3,'$100k+':4}
EDU_MAP = {'High School':0,'Some College':1,"Bachelor's":2,"Master's":3,'Doctorate':4}
SOURCE_MAP = {'Loyalty Card':0,'Survey':1,'Third-Party':2}

FEATURE_NAMES = [
    'Age_Ord','Income_Ord','Edu_Ord','Source_Ord','State_Freq',
    'Household Size','Number of Children','Children_per_Adult',
    'Is_High_Income','Is_Young','Is_Large_HH','Is_Young_Family',
    'Is_Senior','Is_Educated','HH_minus_Children',
    'Income_x_HHSize','Income_x_Age','Age_x_Children','Income_x_Edu',
    'Age_x_HHSize','Edu_x_Children','Income_x_Children',
    'Income_sq','Age_sq','HHSize_sq',
    'Demo_Group_RevPrior'
]

SEGMENT_CONFIGS = {
    'High-Risk Declining Buyers':           {'type':'Engagement_Retention',   'weight':3,'thresh':0.5},
    'Lapsed High-Value Customers':          {'type':'Engagement_Retention',   'weight':1,'thresh':0.0},
    'Lapsed Acquisition (One-Time Triers)': {'type':'Engagement_Retention',   'weight':3,'thresh':0.5},
    'Transaction Light Buyers':             {'type':'Engagement_Retention',   'weight':1,'thresh':0.0},
    'Brand Loyalists':                      {'type':'Loyalty_Brand_Affinity', 'weight':5,'thresh':0.6},
    'Omnichannel Switchers':                {'type':'Loyalty_Brand_Affinity', 'weight':3,'thresh':0.6},
    'Category Entrants (Non-Brand)':        {'type':'Loyalty_Brand_Affinity', 'weight':0,'thresh':0.0},
    'Single-Unit Purchasers':               {'type':'Loyalty_Brand_Affinity', 'weight':5,'thresh':0.5},
}

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def circana_auc(y_true, y_pred):
    """Circana-style AUC: cumulative lift from ranking by predicted."""
    if not isinstance(y_true, pd.Series):
        y_true = pd.Series(y_true, name='y_true')
    if not isinstance(y_pred, pd.Series):
        y_pred = pd.Series(y_pred, name='y_pred')
    s = pd.concat([y_true.reset_index(drop=True), y_pred.reset_index(drop=True)], axis=1)
    s.columns = ['y_true', 'y_pred']
    s.sort_values(by='y_pred', ascending=False, inplace=True)
    if s.y_true.sum() == 0:
        return np.nan
    return (s.y_true.cumsum() / s.y_true.sum()).mean() * 100

def engineer_features(df, metadata):
    """Engineer 26 demographic features from raw columns."""
    d = df.copy()
    d['Age_Ord'] = d['Age Group'].map(metadata.get('age_map', AGE_MAP)).fillna(2).astype(int)
    d['Income_Ord'] = d['Income Bracket'].map(metadata.get('income_map', INCOME_MAP)).fillna(2).astype(int)
    d['Edu_Ord'] = d['Education Level'].map(metadata.get('edu_map', EDU_MAP)).fillna(2).astype(int)
    d['Source_Ord'] = d['Data Source'].map(metadata.get('source_map', SOURCE_MAP)).fillna(1).astype(int)

    state_freq_map = metadata.get('state_freq_map')
    if state_freq_map is not None:
        d['State_Freq'] = d['State'].map(state_freq_map).fillna(0.05)
    else:
        sf = d['State'].value_counts(normalize=True)
        d['State_Freq'] = d['State'].map(sf)
        metadata['state_freq_map'] = sf.to_dict()

    d['Children_per_Adult'] = d['Number of Children'] / d['Household Size'].clip(lower=1)
    d['Is_High_Income'] = (d['Income_Ord'] >= 3).astype(int)
    d['Is_Young'] = (d['Age_Ord'] <= 1).astype(int)
    d['Is_Large_HH'] = (d['Household Size'] >= 4).astype(int)
    d['Is_Young_Family'] = ((d['Age_Ord'] <= 2) & (d['Number of Children'] >= 1)).astype(int)
    d['Is_Senior'] = (d['Age_Ord'] >= 4).astype(int)
    d['Is_Educated'] = (d['Edu_Ord'] >= 3).astype(int)
    d['HH_minus_Children'] = d['Household Size'] - d['Number of Children']
    
    d['Income_x_HHSize'] = d['Income_Ord'] * d['Household Size']
    d['Income_x_Age'] = d['Income_Ord'] * d['Age_Ord']
    d['Age_x_Children'] = d['Age_Ord'] * d['Number of Children']
    d['Income_x_Edu'] = d['Income_Ord'] * d['Edu_Ord']
    d['Age_x_HHSize'] = d['Age_Ord'] * d['Household Size']
    d['Edu_x_Children'] = d['Edu_Ord'] * d['Number of Children']
    d['Income_x_Children'] = d['Income_Ord'] * d['Number of Children']
    
    d['Income_sq'] = d['Income_Ord'] ** 2
    d['Age_sq'] = d['Age_Ord'] ** 2
    d['HHSize_sq'] = d['Household Size'] ** 2
    return d

def add_loo_prior(df_eng, y_raw):
    """Add leave-one-out group revenue prior."""
    gk = df_eng[['Income_Ord','Age_Ord','Household Size']].apply(tuple, axis=1)
    ys = pd.Series(y_raw)
    gs = ys.groupby(gk).transform('sum')
    gc = ys.groupby(gk).transform('count')
    return ((gs - y_raw) / np.maximum(gc - 1, 1)).values

def compute_group_prior(df_eng, group_prior_means, seg_name):
    """Look up pre-computed group-level revenue prior from training."""
    gp = group_prior_means.get(seg_name, {})
    keys = df_eng[['Income_Ord', 'Age_Ord', 'Household Size']].apply(
        lambda row: str((int(row['Income_Ord']), int(row['Age_Ord']), int(row['Household Size']))),
        axis=1
    )
    return keys.map(gp).fillna(0.0).values

# ============================================================
# TRAIN PIPELINE
# ============================================================
def train_models(train_file):
    os.makedirs(MODEL_DIR, exist_ok=True)
    print(f"Loading training data from {train_file}...")
    if train_file.endswith('.csv'):
        df = pd.read_csv(train_file)
    else:
        df = pd.read_excel(train_file)
    print(f"  {df.shape[0]:,} rows x {df.shape[1]} cols")

    metadata = {'age_map': AGE_MAP, 'income_map': INCOME_MAP, 'edu_map': EDU_MAP, 'source_map': SOURCE_MAP}
    df_eng = engineer_features(df, metadata)

    print(f"\nTraining 8 segment models → {MODEL_DIR}/\n")
    report_rows = []
    group_prior_means = {}

    for seg_name, cfg in SEGMENT_CONFIGS.items():
        seg_type = cfg['type']
        wr = cfg['weight']
        thresh = cfg['thresh']
        safe_name = seg_name.replace(' ','_').replace('(','').replace(')','').replace('-','_')

        print(f"{'─'*60}\n  {seg_name}")

        mask = df[seg_type] == seg_name
        seg_count = mask.sum()
        y_raw = np.where(mask, df['Lays_Revenue'].values, 0.0)

        if seg_count == 0 or y_raw.max() == 0:
            print(f"  → SKIPPED (all targets $0)")
            report_rows.append({'Segment': seg_name, 'Status': 'Skipped'})
            continue

        loo = add_loo_prior(df_eng, y_raw)
        df_eng['Demo_Group_RevPrior'] = loo
        X = df_eng[FEATURE_NAMES].values

        gk = df_eng[['Income_Ord','Age_Ord','Household Size']].apply(tuple, axis=1)
        gp_means = pd.Series(y_raw).groupby(gk).mean().to_dict()
        group_prior_means[seg_name] = {str(k): v for k, v in gp_means.items()}

        stratify = (y_raw > 0).astype(int)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y_raw, test_size=0.2, random_state=42, stratify=stratify)

        if seg_count < 200: depth,n_est,lr = 3,800,0.01
        elif seg_count < 1000: depth,n_est,lr = 4,700,0.02
        else: depth,n_est,lr = 5,600,0.03

        w_tr = np.ones(len(y_tr))
        pos_tr = y_tr > 0
        w_tr[pos_tr] = wr

        clf = xgb.XGBClassifier(
            objective='binary:logistic', n_estimators=n_est, max_depth=depth,
            learning_rate=lr, subsample=0.8, colsample_bytree=0.9,
            scale_pos_weight=wr, reg_alpha=1.5, reg_lambda=8.0,
            min_child_weight=15, gamma=0.5, random_state=42, n_jobs=-1, verbosity=0)
        clf.fit(X_tr, pos_tr.astype(int), sample_weight=w_tr, verbose=False)

        has_reg = False
        if pos_tr.sum() > 10:
            reg = xgb.XGBRegressor(
                objective='reg:squarederror', n_estimators=n_est, max_depth=depth,
                learning_rate=lr, subsample=0.8, colsample_bytree=0.9,
                reg_alpha=1.0, reg_lambda=5.0, min_child_weight=10, gamma=0.3,
                random_state=42, n_jobs=-1, verbosity=0)
            reg.fit(X_tr[pos_tr], np.log1p(y_tr[pos_tr]), verbose=False)
            has_reg = True

        clf_path = os.path.join(MODEL_DIR, f"{safe_name}_clf.json")
        clf.save_model(clf_path)

        if has_reg:
            reg_path = os.path.join(MODEL_DIR, f"{safe_name}_reg.json")
            reg.save_model(reg_path)

        prob_te = clf.predict_proba(X_te)[:,1]
        if has_reg:
            y_reg_te = np.expm1(np.maximum(reg.predict(X_te), 0))
        else:
            y_reg_te = np.full(len(X_te), y_raw[mask].mean())

        y_pred_te = np.maximum(np.where(prob_te > thresh, prob_te * y_reg_te, 0), 0)

        r2_te = r2_score(y_te, y_pred_te)
        rmse_te = np.sqrt(mean_squared_error(y_te, y_pred_te))
        auc_te = circana_auc(y_te, y_pred_te)

        print(f"  → R²={r2_te:.4f} | AUC={auc_te:.2f} | RMSE={rmse_te:.2f} | Saved ✓")
        report_rows.append({'Segment': seg_name, 'Status': 'Trained', 'R2_Test': round(r2_te, 4), 'AUC_Test': round(auc_te, 2)})

    metadata['feature_names'] = FEATURE_NAMES
    metadata['segment_configs'] = SEGMENT_CONFIGS
    metadata['group_prior_means'] = group_prior_means

    with open(os.path.join(MODEL_DIR, 'model_metadata.json'), 'w') as f:
        json.dump(metadata, f, indent=2, default=str)

    pd.DataFrame(report_rows).to_csv(os.path.join(MODEL_DIR, 'training_report.csv'), index=False)
    print(f"\nTraining Complete. Models saved to {MODEL_DIR}/")

# ============================================================
# PREDICT PIPELINE
# ============================================================
def predict_revenue(input_file, output_file):
    meta_path = os.path.join(MODEL_DIR, 'model_metadata.json')
    if not os.path.exists(meta_path):
        print(f"ERROR: {meta_path} not found. Run training first.")
        return

    with open(meta_path, 'r') as f:
        metadata = json.load(f)

    print(f"Loading input: {input_file}")
    df = pd.read_csv(input_file) if input_file.endswith('.csv') else pd.read_excel(input_file)
    print("Engineering features...")
    df_eng = engineer_features(df, metadata)
    feature_names = metadata['feature_names']
    
    print("\nPredicting Lays Revenue across 8 segments...")
    for seg_name, cfg in metadata['segment_configs'].items():
        thresh = cfg['thresh']
        safe = seg_name.replace(' ', '_').replace('(', '').replace(')', '').replace('-', '_')
        pred_col = f"Pred_Rev_{safe}"

        clf_path = os.path.join(MODEL_DIR, f"{safe}_clf.json")
        reg_path = os.path.join(MODEL_DIR, f"{safe}_reg.json")

        if not os.path.exists(clf_path):
            df[pred_col] = 0.0
            continue

        df_eng['Demo_Group_RevPrior'] = compute_group_prior(df_eng, metadata['group_prior_means'], seg_name)
        X = df_eng[feature_names].values

        clf = xgb.XGBClassifier()
        clf.load_model(clf_path)
        prob = clf.predict_proba(X)[:, 1]

        if os.path.exists(reg_path):
            reg = xgb.XGBRegressor()
            reg.load_model(reg_path)
            y_reg = np.expm1(np.maximum(reg.predict(X), 0))
        else:
            all_vals = list(metadata['group_prior_means'].get(seg_name, {}).values())
            y_reg = np.full(len(X), np.mean(all_vals) if all_vals else 0)

        y_pred = np.maximum(np.where(prob > thresh, prob * y_reg, 0), 0)
        df[pred_col] = np.round(y_pred, 2)
        nz = (y_pred > 0).sum()
        print(f"  {seg_name:<45} → {nz:>6,} non-zero preds")

    df.to_csv(output_file, index=False)
    print(f"\nSaved predictions to {output_file}")

# ============================================================
# CLI ENTRY POINT
# ============================================================
if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage:")
        print("  python xgboost_lays.py train <train_file.xlsx>")
        print("  python xgboost_lays.py predict <input_file.csv> <output_file.csv>")
        sys.exit(1)

    cmd = sys.argv[1].lower()
    if cmd == 'train':
        train_models(sys.argv[2])
    elif cmd == 'predict':
        out_file = sys.argv[3] if len(sys.argv) > 3 else "predictions_output.csv"
        predict_revenue(sys.argv[2], out_file)
    else:
        print("Unknown command. Use 'train' or 'predict'.")
