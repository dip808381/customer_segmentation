'use client';
import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { loadCSV } from '../utils/dataLoader';

const FEATURE_GROUPS = [
  {
    name: 'Brand (Target) KPIs', count: 5, color: '#3b82f6',
    features: ['Brand_Sales_INR', 'Brand_Units', 'Brand_Trips', 'Brand_Avg_Basket_INR', 'Brand_Avg_Unit_Price_INR'],
    desc: 'Aggregated purchase metrics for the target brand (Dove/Lay\'s) — sales, units, trips, basket size, unit price.',
  },
  {
    name: 'Category KPIs', count: 5, color: '#10b981',
    features: ['Category_Sales_INR', 'Category_Units', 'Category_Trips', 'Category_Avg_Basket_INR', 'Category_Avg_Unit_Price_INR'],
    desc: 'Same aggregated metrics across the full product category (Shampoo/Chips) for competitive context.',
  },
  {
    name: 'Brand Share', count: 2, color: '#8b5cf6',
    features: ['Brand_Share_of_Category_Sales_%', 'Brand_Share_of_Category_Units_%'],
    desc: 'Share of wallet — brand\'s percentage of the total category spend and volume per customer.',
  },
  {
    name: 'Promo & Discount (Brand)', count: 7, color: '#f59e0b',
    features: ['Brand_Promo_Trips', 'Brand_Promo_Units', 'Brand_Discount_Saved_INR', 'Brand_Pct_Trips_On_Promo', 'Brand_Pct_Units_On_Promo', 'Brand_Avg_Discount_Depth_%', 'Brand_Dominant_Promo_Mechanic'],
    desc: 'Promotion sensitivity for the target brand — promo trips, discount depth, dominant mechanic.',
  },
  {
    name: 'Promo & Discount (Category)', count: 7, color: '#f97316',
    features: ['Category_Promo_Trips', 'Category_Promo_Units', 'Category_Discount_Saved_INR', 'Category_Pct_Trips_On_Promo', 'Category_Pct_Units_On_Promo', 'Category_Avg_Discount_Depth_%', 'Category_Dominant_Promo_Mechanic'],
    desc: 'Promotion sensitivity across the full category for comparison.',
  },
  {
    name: 'Demographics', count: 8, color: '#64748b',
    features: ['State', 'Zip_Code', 'Age_Group', 'Income_Bracket', 'Household_Size', 'Num_Children', 'Education_Level', 'Data_Source'],
    desc: 'Socio-demographic attributes — location, age band, income, household composition, education.',
  },
  {
    name: 'Engineered Interactions', count: 14, color: '#06b6d4',
    features: ['Children_per_Adult', 'Is_High_Income', 'Is_Young', 'Is_Large_HH', 'Is_Young_Family', 'Is_Senior', 'Is_Educated', 'HH_minus_Children', 'Income_x_HHSize', 'Income_x_Age', 'Age_x_Children', 'Income_x_Edu', 'Age_x_HHSize', 'Edu_x_Children'],
    desc: 'Second-order features: cross-terms, binary flags, polynomial features from demographics.',
  },
];

export default function FeatureEngineering() {
  const [featureImp, setFeatureImp] = useState(null);

  useEffect(() => {
    loadCSV('Feature_Importance.csv').then(d => { if (d) setFeatureImp(d); });
  }, []);

  const groupData = [{
    type: 'bar',
    y: FEATURE_GROUPS.map(g => g.name),
    x: FEATURE_GROUPS.map(g => g.count),
    orientation: 'h',
    marker: { color: FEATURE_GROUPS.map(g => g.color) },
    text: FEATURE_GROUPS.map(g => g.count),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 12 },
    hovertemplate: '<b>%{y}</b><br>Features: %{x}<extra></extra>',
  }];

  const top15 = featureImp ? featureImp.filter(f => f.Pct > 0).slice(0, 15) : [];
  const impData = top15.length > 0 ? [{
    type: 'bar',
    y: top15.map(f => f.Feature).reverse(),
    x: top15.map(f => f.Pct).reverse(),
    orientation: 'h',
    marker: {
      color: top15.map((_, i) => {
        const t = 1 - i / top15.length;
        return `rgba(59, 130, 246, ${0.3 + t * 0.7})`;
      }).reverse(),
    },
    text: top15.map(f => f.Pct + '%').reverse(),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 11 },
    hovertemplate: '<b>%{y}</b><br>Importance: %{x:.2f}%<extra></extra>',
  }] : [];

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 3</div>
        <h1 className="step-title">Feature Engineering</h1>
        <p className="step-description">
          Customer-level aggregation produces <strong>48+ features</strong> grouped into brand KPIs, category KPIs, 
          share metrics, promotion behavior, demographics, and engineered interaction terms.
        </p>
      </div>

      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Feature Groups</div>
          <div className="stat-value blue">7</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Features</div>
          <div className="stat-value purple">48+</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Interaction Terms</div>
          <div className="stat-value emerald">14</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Customers</div>
          <div className="stat-value amber">10,000</div>
        </div>
      </div>

      <div className="full-width card">
        <div className="card-title">📦 Features per Group</div>
        <Plot
          data={groupData}
          layout={{
            paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
            font: { family: 'Inter, sans-serif', color: '#94a3b8' },
            margin: { t: 20, b: 30, l: 200, r: 60 },
            xaxis: { title: 'Number of Features', gridcolor: 'rgba(255,255,255,0.04)' },
            yaxis: { automargin: true, tickfont: { size: 12 } },
            height: 320,
          }}
          config={{ displayModeBar: false, responsive: true }}
          style={{ width: '100%' }}
        />
      </div>

      <div className="grid-2">
        {FEATURE_GROUPS.map((g, i) => (
          <div className="card" key={i}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
              <div style={{ width: 4, height: 28, borderRadius: 2, background: g.color }} />
              <div style={{ fontWeight: 700, fontSize: 14 }}>{g.name}</div>
              <span className="tag blue" style={{ marginLeft: 'auto' }}>{g.count} features</span>
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, marginBottom: 10 }}>{g.desc}</div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'monospace', lineHeight: 1.7 }}>
              {g.features.slice(0, 5).join(' · ')}{g.features.length > 5 ? ' · …' : ''}
            </div>
          </div>
        ))}
      </div>

      {impData.length > 0 && (
        <div className="full-width card" style={{ marginTop: 24 }}>
          <div className="card-title">🏆 Top Feature Importance (Sequence Conversion Model)</div>
          <Plot
            data={impData}
            layout={{
              paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
              font: { family: 'Inter, sans-serif', color: '#94a3b8' },
              margin: { t: 20, b: 40, l: 180, r: 60 },
              xaxis: { title: 'Importance (%)', gridcolor: 'rgba(255,255,255,0.04)' },
              yaxis: { automargin: true, tickfont: { size: 11 } },
              height: 420,
            }}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      )}
    </div>
  );
}
