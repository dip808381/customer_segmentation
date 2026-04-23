"""
================================================================
CHANNEL SEQUENCE → CONVERSION MODEL
================================================================
Models the relationship between channel touchpoint sequences
and conversion outcomes.

Architecture:
  1. Feature Engineering from sequences
  2. XGBoost Classifier (primary — interpretable + strong)
  3. Best Sequence Analysis
  4. Recommendations for Non-Converted Customers
  5. Per-Customer Conversion Probability

Output:
  - Trained model with evaluation metrics
  - Best converting sequences ranked
  - Per-customer: conversion probability + recommended next channels
  - Actionable recommendations for non-converted customers
================================================================
"""

import pandas as pd, numpy as np, os, warnings
warnings.filterwarnings('ignore')
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.metrics import (roc_auc_score, precision_score, recall_score,
                             f1_score, classification_report, confusion_matrix)
from sklearn.preprocessing import LabelEncoder
import xgboost as xgb
from itertools import combinations

np.random.seed(42)
OUTPUT_DIR = 'sequence_model_output'
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ============================================================
# 1. LOAD DATA
# ============================================================
print("=" * 80)
print("CHANNEL SEQUENCE CONVERSION MODEL")
print("=" * 80)

jp = pd.read_csv('journey_framework_output/Customer_Journey_Paths.csv')
print(f"Loaded: {jp.shape[0]:,} journeys | {jp['converted'].mean():.2%} conversion rate")

CHANNEL_VOCAB = ['Audio', 'Email', 'MobileApp', 'SMS', 'Search', 'Social', 'TV', 'WebDisplay']
MAX_SEQ_LEN = 8

# ============================================================
# 2. FEATURE ENGINEERING FROM SEQUENCES
# ============================================================
print(f"\n{'='*80}")
print("FEATURE ENGINEERING FROM CHANNEL SEQUENCES")
print("=" * 80)

def extract_sequence_features(row):
    """Extract rich features from a channel sequence string."""
    seq = row['channel_sequence']
    channels = [ch.strip() for ch in seq.split(' → ')]
    n = len(channels)

    features = {}

    # ── Length features ──
    features['seq_length'] = n
    features['unique_channels'] = len(set(channels))
    features['channel_diversity'] = len(set(channels)) / len(CHANNEL_VOCAB)

    # ── Channel presence (binary) ──
    for ch in CHANNEL_VOCAB:
        features[f'has_{ch}'] = int(ch in channels)

    # ── Channel count (frequency in sequence) ──
    for ch in CHANNEL_VOCAB:
        features[f'count_{ch}'] = channels.count(ch)

    # ── Position features ──
    # First touch channel (one-hot)
    for ch in CHANNEL_VOCAB:
        features[f'first_{ch}'] = int(channels[0] == ch)

    # Last touch channel (one-hot)
    for ch in CHANNEL_VOCAB:
        features[f'last_{ch}'] = int(channels[-1] == ch)

    # ── Positional encoding (where in sequence each channel appears) ──
    for ch in CHANNEL_VOCAB:
        positions = [i / max(n - 1, 1) for i, c in enumerate(channels) if c == ch]
        features[f'avg_pos_{ch}'] = np.mean(positions) if positions else -1
        features[f'first_pos_{ch}'] = positions[0] if positions else -1

    # ── Transition features (channel pairs) ──
    bigrams = set()
    for i in range(len(channels) - 1):
        bigram = f"{channels[i]}_{channels[i+1]}"
        bigrams.add(bigram)

    # Top channel pair indicators
    important_pairs = [
        'Email_SMS', 'SMS_Email', 'Email_MobileApp', 'Search_Email',
        'TV_Email', 'TV_SMS', 'SMS_WebDisplay', 'WebDisplay_SMS',
        'Search_SMS', 'Search_MobileApp', 'Email_Audio', 'TV_Audio',
        'MobileApp_SMS', 'Social_Email', 'WebDisplay_Email',
        'Audio_Email', 'SMS_MobileApp', 'Email_Search',
    ]
    for pair in important_pairs:
        features[f'pair_{pair}'] = int(pair in bigrams)

    # ── Channel category features ──
    # Push channels (direct, interruptive)
    push = sum(1 for ch in channels if ch in ['SMS', 'Email', 'MobileApp'])
    # Pull channels (user-initiated)
    pull = sum(1 for ch in channels if ch in ['Search', 'WebDisplay'])
    # Broadcast channels (mass reach)
    broadcast = sum(1 for ch in channels if ch in ['TV', 'Audio', 'Social'])

    features['push_count'] = push
    features['pull_count'] = pull
    features['broadcast_count'] = broadcast
    features['push_ratio'] = push / n if n > 0 else 0
    features['pull_ratio'] = pull / n if n > 0 else 0
    features['broadcast_ratio'] = broadcast / n if n > 0 else 0

    # ── Sequence pattern features ──
    # Does sequence start with broadcast and end with push? (classic funnel)
    features['classic_funnel'] = int(
        channels[0] in ['TV', 'Audio', 'Social'] and
        channels[-1] in ['SMS', 'Email', 'MobileApp']
    )

    # Does sequence contain search? (intent signal)
    features['has_intent_signal'] = int('Search' in channels)

    # Does sequence end with Email or SMS? (direct response ending)
    features['ends_direct'] = int(channels[-1] in ['Email', 'SMS'])

    return features

print("  Extracting features from sequences...")
feat_records = [extract_sequence_features(row) for _, row in jp.iterrows()]
feat_df = pd.DataFrame(feat_records)

# Add customer metadata
feat_df['journey_stage'] = jp['journey_stage'].map(
    {'Consideration': 0, 'Conversion': 1, 'Retention': 2}
).fillna(0).astype(int)
feat_df['revenue'] = jp['revenue'].fillna(0)

FEATURE_COLS = feat_df.columns.tolist()
X = feat_df[FEATURE_COLS].values
y = jp['converted'].values

print(f"  Features extracted: {len(FEATURE_COLS)}")
print(f"  Feature categories:")
print(f"    Sequence structure:  seq_length, unique_channels, channel_diversity")
print(f"    Channel presence:    {len(CHANNEL_VOCAB)} has_* flags")
print(f"    Channel frequency:   {len(CHANNEL_VOCAB)} count_* features")
print(f"    First/Last touch:    {len(CHANNEL_VOCAB)*2} positional one-hots")
print(f"    Positional encoding: {len(CHANNEL_VOCAB)*2} avg/first position")
print(f"    Transition pairs:    18 bigram indicators")
print(f"    Channel category:    6 push/pull/broadcast features")
print(f"    Pattern flags:       3 structural patterns")
print(f"    Metadata:            journey_stage, revenue")
print(f"  Total: {len(FEATURE_COLS)} features")

# ============================================================
# 3. MODEL TRAINING — XGBOOST CLASSIFIER
# ============================================================
print(f"\n{'='*80}")
print("MODEL TRAINING — XGBoost Classifier")
print("=" * 80)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y)

# Class imbalance handling
pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
print(f"\n  Train: {len(X_train):,} | Test: {len(X_test):,}")
print(f"  Positive class weight: {pos_weight:.2f}")

model = xgb.XGBClassifier(
    n_estimators=500,
    max_depth=6,
    learning_rate=0.03,
    subsample=0.8,
    colsample_bytree=0.8,
    scale_pos_weight=pos_weight,
    reg_alpha=1.0,
    reg_lambda=5.0,
    min_child_weight=10,
    gamma=0.5,
    random_state=42,
    n_jobs=-1,
    verbosity=0,
    eval_metric='auc'
)

model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)

# ── Evaluation ──
y_prob_test = model.predict_proba(X_test)[:, 1]
y_pred_test = model.predict(X_test)
y_prob_train = model.predict_proba(X_train)[:, 1]

auc_test = roc_auc_score(y_test, y_prob_test)
auc_train = roc_auc_score(y_train, y_prob_train)
prec = precision_score(y_test, y_pred_test)
rec = recall_score(y_test, y_pred_test)
f1 = f1_score(y_test, y_pred_test)

print(f"\n  {'Metric':<25} {'Train':>10} {'Test':>10}")
print(f"  {'─'*47}")
print(f"  {'AUC-ROC':<25} {auc_train:>10.4f} {auc_test:>10.4f}")
print(f"  {'Precision':<25} {'':>10} {prec:>10.4f}")
print(f"  {'Recall':<25} {'':>10} {rec:>10.4f}")
print(f"  {'F1 Score':<25} {'':>10} {f1:>10.4f}")

# Cross-validation
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_scores = cross_val_score(model, X, y, cv=cv, scoring='roc_auc')
print(f"\n  5-Fold CV AUC: {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")
print(f"  Folds: {', '.join(f'{s:.4f}' for s in cv_scores)}")

print(f"\n  Classification Report:")
print(classification_report(y_test, y_pred_test, target_names=['Not Converted', 'Converted']))

# Confusion Matrix
cm = confusion_matrix(y_test, y_pred_test)
print(f"  Confusion Matrix:")
print(f"    Predicted:     Not Conv    Converted")
print(f"    Actual Not Conv  {cm[0][0]:>7,}      {cm[0][1]:>7,}")
print(f"    Actual Converted {cm[1][0]:>7,}      {cm[1][1]:>7,}")

# ── Feature Importance ──
imp = pd.DataFrame({
    'Feature': FEATURE_COLS,
    'Importance': model.feature_importances_
}).sort_values('Importance', ascending=False)
imp['Rank'] = range(1, len(imp) + 1)
imp['Pct'] = (imp['Importance'] / imp['Importance'].sum() * 100).round(2)

print(f"\n  Top 20 Feature Importance:")
print(f"  {'Rank':<6}{'Feature':<30}{'Share':>8}")
for _, r in imp.head(20).iterrows():
    bar = '█' * int(r['Pct'] / 1.5)
    print(f"  {int(r['Rank']):<6}{r['Feature']:<30}{r['Pct']:>7.2f}%  {bar}")

# ============================================================
# 4. BEST CONVERTING SEQUENCES
# ============================================================
print(f"\n{'='*80}")
print("BEST CONVERTING CHANNEL SEQUENCES")
print("=" * 80)

# Score every observed sequence
seq_stats = jp.groupby('channel_sequence').agg(
    n_customers=('Customer ID', 'count'),
    n_converted=('converted', 'sum'),
    observed_conv_rate=('converted', 'mean'),
    avg_revenue=('revenue', 'mean'),
).reset_index()

# For each sequence, compute the model's predicted probability
seq_probs = []
for _, row in seq_stats.iterrows():
    # Create a dummy row for this sequence
    dummy = pd.DataFrame([{'channel_sequence': row['channel_sequence'],
                           'journey_stage': 'Conversion', 'revenue': 0,
                           'n_touchpoints': len(row['channel_sequence'].split(' → '))}])
    feat = extract_sequence_features(dummy.iloc[0])
    feat['journey_stage'] = 1  # Conversion stage
    feat['revenue'] = row['avg_revenue']
    feat_vec = pd.DataFrame([feat])[FEATURE_COLS].values
    prob = model.predict_proba(feat_vec)[0][1]
    seq_probs.append(prob)

seq_stats['model_conv_prob'] = seq_probs

# Filter: minimum 5 customers for statistical reliability
reliable = seq_stats[seq_stats['n_customers'] >= 5].copy()
reliable = reliable.sort_values('observed_conv_rate', ascending=False)

print(f"\n  Reliable sequences (n≥5 customers): {len(reliable):,}")
print(f"\n  TOP 25 CONVERTING SEQUENCES:")
print(f"  {'─'*105}")
print(f"  {'Rank':<5} {'Sequence':<55} {'N':>5} {'Conv':>5} {'Rate':>7} {'Model P':>8} {'Avg Rev':>8}")
print(f"  {'─'*105}")

for rank, (_, row) in enumerate(reliable.head(25).iterrows(), 1):
    print(f"  {rank:<5} {row['channel_sequence']:<55} {row['n_customers']:>5} "
          f"{row['n_converted']:>5} {row['observed_conv_rate']:>6.1%} "
          f"{row['model_conv_prob']:>7.2%} ${row['avg_revenue']:>7.2f}")

# Bottom sequences (avoid these)
print(f"\n  BOTTOM 10 SEQUENCES (lowest conversion):")
print(f"  {'─'*105}")
bottom = reliable.sort_values('observed_conv_rate').head(10)
for rank, (_, row) in enumerate(bottom.iterrows(), 1):
    print(f"  {rank:<5} {row['channel_sequence']:<55} {row['n_customers']:>5} "
          f"{row['n_converted']:>5} {row['observed_conv_rate']:>6.1%} "
          f"{row['model_conv_prob']:>7.2%} ${row['avg_revenue']:>7.2f}")

# ============================================================
# 5. CHANNEL SEQUENCE RECOMMENDATIONS
# ============================================================
print(f"\n{'='*80}")
print("OPTIMAL SEQUENCE RECOMMENDATIONS")
print("=" * 80)

# Analyze what makes sequences convert
# A) Which channels appearing ANYWHERE boost conversion most?
print("\n  A) Channel Presence Impact on Conversion:")
print(f"  {'─'*60}")
channel_impact = []
for ch in CHANNEL_VOCAB:
    has = jp[jp['channel_sequence'].str.contains(ch)]
    no = jp[~jp['channel_sequence'].str.contains(ch)]
    cr_has = has['converted'].mean() if len(has) > 0 else 0
    cr_no = no['converted'].mean() if len(no) > 0 else 0
    lift = cr_has - cr_no
    channel_impact.append({'Channel': ch, 'With': cr_has, 'Without': cr_no,
                          'Lift': lift, 'N_With': len(has)})
    print(f"    {ch:<15} With: {cr_has:.2%} | Without: {cr_no:.2%} | Lift: {lift:+.2%}")

# B) Best channel PAIRS (bigrams)
print(f"\n  B) Best Channel Pair Transitions:")
print(f"  {'─'*60}")
pair_stats = {}
for _, row in jp.iterrows():
    channels = [ch.strip() for ch in row['channel_sequence'].split(' → ')]
    for i in range(len(channels) - 1):
        pair = f"{channels[i]} → {channels[i+1]}"
        if pair not in pair_stats:
            pair_stats[pair] = {'n': 0, 'conv': 0}
        pair_stats[pair]['n'] += 1
        pair_stats[pair]['conv'] += row['converted']

pair_df = pd.DataFrame([
    {'Pair': k, 'N': v['n'], 'Converted': v['conv'],
     'Conv_Rate': v['conv']/v['n'] if v['n'] > 0 else 0}
    for k, v in pair_stats.items()
])
pair_df = pair_df[pair_df['N'] >= 20].sort_values('Conv_Rate', ascending=False)

print(f"  {'Pair':<30} {'N':>6} {'Conv':>6} {'Rate':>8}")
for _, row in pair_df.head(15).iterrows():
    print(f"    {row['Pair']:<30} {row['N']:>6} {row['Converted']:>6} {row['Conv_Rate']:>7.1%}")

# C) Synthesize optimal sequences
print(f"\n  C) Recommended Optimal Sequences (synthesized from patterns):")
print(f"  {'─'*70}")

# Build recommended sequences by combining best-performing patterns
# Score synthetic sequences through the model
synthetic_sequences = [
    'SMS → WebDisplay',
    'Email → Audio',
    'TV → Email',
    'Email → SMS',
    'SMS → WebDisplay → Email',
    'TV → Email → SMS',
    'Search → SMS → Email',
    'Email → Audio → SMS',
    'TV → Email → SMS → MobileApp',
    'Search → Email → SMS → WebDisplay',
    'TV → Audio → Email → SMS',
    'Search → TV → Email → SMS → MobileApp',
    'TV → Audio → SMS → WebDisplay → Email',
    'TV → Audio → Email → SMS → MobileApp → WebDisplay',
    'Search → TV → Audio → Email → SMS → MobileApp → WebDisplay',
]

synth_results = []
for seq in synthetic_sequences:
    # Check if this sequence exists in data
    match = jp[jp['channel_sequence'] == seq]
    obs_rate = match['converted'].mean() if len(match) > 0 else None
    obs_n = len(match)

    # Model prediction
    dummy = pd.Series({'channel_sequence': seq})
    feat = extract_sequence_features(dummy)
    feat['journey_stage'] = 1
    feat['revenue'] = 0
    feat_vec = pd.DataFrame([feat])[FEATURE_COLS].values
    prob = model.predict_proba(feat_vec)[0][1]

    synth_results.append({
        'Sequence': seq,
        'Length': len(seq.split(' → ')),
        'Model_Prob': prob,
        'Observed_Rate': obs_rate,
        'Observed_N': obs_n,
    })

synth_df = pd.DataFrame(synth_results).sort_values('Model_Prob', ascending=False)

print(f"  {'Rank':<5} {'Sequence':<55} {'Len':>4} {'Model P':>8} {'Obs Rate':>9} {'Obs N':>6}")
print(f"  {'─'*90}")
for rank, (_, row) in enumerate(synth_df.iterrows(), 1):
    obs = f"{row['Observed_Rate']:.1%}" if row['Observed_Rate'] is not None else '—'
    print(f"  {rank:<5} {row['Sequence']:<55} {row['Length']:>4} "
          f"{row['Model_Prob']:>7.2%} {obs:>9} {row['Observed_N']:>6}")

# ============================================================
# 6. PER-CUSTOMER PREDICTIONS & RECOMMENDATIONS
# ============================================================
print(f"\n{'='*80}")
print("PER-CUSTOMER CONVERSION PROBABILITY & RECOMMENDATIONS")
print("=" * 80)

# Score ALL customers
y_prob_all = model.predict_proba(X)[:, 1]
jp['conversion_probability'] = np.round(y_prob_all, 4)
jp['conversion_risk'] = pd.cut(y_prob_all,
    bins=[0, 0.2, 0.4, 0.6, 0.8, 1.0],
    labels=['Very Low', 'Low', 'Medium', 'High', 'Very High'])

# For non-converted customers: recommend next channel to add
non_converted = jp[jp['converted'] == 0].copy()
print(f"\n  Non-converted customers: {len(non_converted):,}")
print(f"  Their current conversion probability distribution:")
print(non_converted['conversion_risk'].value_counts().sort_index().to_string())

# For each non-converted customer, simulate adding each channel
# and find which addition maximizes conversion probability
print(f"\n  Computing optimal next channel for non-converted customers...")
print(f"  (vectorized batch processing)")

# Pre-compute features for all non-converted + each channel appended
stage_enc_map = {'Consideration': 0, 'Conversion': 1, 'Retention': 2}

rec_rows = []
batch_size = 2000
total = len(non_converted)

for batch_start in range(0, total, batch_size):
    batch = non_converted.iloc[batch_start:batch_start+batch_size]
    if batch_start % 4000 == 0:
        print(f"    Processing {batch_start:,} / {total:,}...")

    for idx, row in batch.iterrows():
        current_seq = row['channel_sequence']
        current_prob = row['conversion_probability']
        stage_enc = stage_enc_map.get(row['journey_stage'], 0)
        rev = row['revenue']

        # Build feature vectors for all 8 channel additions at once
        new_feats = []
        for ch in CHANNEL_VOCAB:
            new_seq = current_seq + ' → ' + ch
            dummy = pd.Series({'channel_sequence': new_seq})
            feat = extract_sequence_features(dummy)
            feat['journey_stage'] = stage_enc
            feat['revenue'] = rev
            new_feats.append(feat)

        feat_matrix = pd.DataFrame(new_feats)[FEATURE_COLS].values.astype(np.float32)
        probs = model.predict_proba(feat_matrix)[:, 1]

        best_idx = np.argmax(probs)
        best_prob = probs[best_idx]
        best_ch = CHANNEL_VOCAB[best_idx]
        best_lift = best_prob - current_prob

        if best_prob <= current_prob:
            best_ch = 'Current_Sequence_Optimal'
            best_lift = 0
            best_prob = current_prob

        rec_rows.append({
            'Customer ID': row['Customer ID'],
            'current_sequence': current_seq,
            'current_probability': current_prob,
            'recommended_next_channel': best_ch,
            'new_probability': round(float(best_prob), 4),
            'probability_lift': round(float(best_lift), 4),
            'current_length': len(current_seq.split(' → ')),
        })

rec_df = pd.DataFrame(rec_rows)

# Summary
print(f"\n  Recommended Next Channel Distribution:")
print(rec_df['recommended_next_channel'].value_counts().to_string())

print(f"\n  Average Probability Lift by Recommended Channel:")
for ch in rec_df['recommended_next_channel'].unique():
    subset = rec_df[rec_df['recommended_next_channel'] == ch]
    print(f"    {ch:<20} n={len(subset):>6,} | avg_lift: {subset['probability_lift'].mean():+.4f} "
          f"| avg_new_prob: {subset['new_probability'].mean():.4f}")

# ============================================================
# 7. SAVE ALL OUTPUTS
# ============================================================
print(f"\n{'='*80}")
print("SAVING OUTPUTS")
print("=" * 80)

# 1. Customer predictions
jp.to_csv(os.path.join(OUTPUT_DIR, 'Customer_Conversion_Probabilities.csv'), index=False)

# 2. Non-converted recommendations
rec_df.to_csv(os.path.join(OUTPUT_DIR, 'NonConverted_Recommendations.csv'), index=False)

# 3. Best sequences
reliable.to_csv(os.path.join(OUTPUT_DIR, 'Best_Converting_Sequences.csv'), index=False)

# 4. Synthesized optimal sequences
synth_df.to_csv(os.path.join(OUTPUT_DIR, 'Optimal_Sequence_Recommendations.csv'), index=False)

# 5. Feature importance
imp.to_csv(os.path.join(OUTPUT_DIR, 'Feature_Importance.csv'), index=False)

# 6. Channel pair analysis
pair_df.to_csv(os.path.join(OUTPUT_DIR, 'Channel_Pair_Conversion_Rates.csv'), index=False)

# 7. Model metrics summary
metrics = pd.DataFrame([
    {'Metric': 'AUC_ROC_Train', 'Value': round(auc_train, 4)},
    {'Metric': 'AUC_ROC_Test', 'Value': round(auc_test, 4)},
    {'Metric': 'AUC_ROC_CV_Mean', 'Value': round(cv_scores.mean(), 4)},
    {'Metric': 'AUC_ROC_CV_Std', 'Value': round(cv_scores.std(), 4)},
    {'Metric': 'Precision', 'Value': round(prec, 4)},
    {'Metric': 'Recall', 'Value': round(rec, 4)},
    {'Metric': 'F1_Score', 'Value': round(f1, 4)},
    {'Metric': 'Total_Customers', 'Value': len(jp)},
    {'Metric': 'Conversion_Rate', 'Value': round(jp['converted'].mean(), 4)},
    {'Metric': 'N_Features', 'Value': len(FEATURE_COLS)},
])
metrics.to_csv(os.path.join(OUTPUT_DIR, 'Model_Metrics.csv'), index=False)

# 8. Save model
model.save_model(os.path.join(OUTPUT_DIR, 'sequence_conversion_model.json'))

print(f"\n  Files saved to {OUTPUT_DIR}/:")
for fn in sorted(os.listdir(OUTPUT_DIR)):
    sz = os.path.getsize(os.path.join(OUTPUT_DIR, fn)) / 1024
    print(f"    {fn:<50} {sz:>8.1f} KB")

print(f"\n{'='*80}")
print("SEQUENCE CONVERSION MODEL COMPLETE")
print("=" * 80)