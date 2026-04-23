'use client';
import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { loadCSV } from '../utils/dataLoader';

const SEGMENT_PROFILES = [
  { name: 'Brand Loyalists', desc: 'Consistent target brand buyers with high share-of-wallet. Highest per-customer value.', strategy: 'Reward & retain. Cross-sell premium SKUs, loyalty programs.', color: '#3b82f6', icon: '💎' },
  { name: 'Omnichannel Switchers', desc: 'Active category buyers who split purchases across brands. High engagement but low loyalty.', strategy: 'Competitive offers, brand differentiation campaigns, targeted promotions.', color: '#8b5cf6', icon: '🔄' },
  { name: 'High-Risk Declining Buyers', desc: 'Previously active buyers with declining purchase frequency and/or value.', strategy: 'Win-back campaigns, personalized discounts, re-engagement emails.', color: '#f43f5e', icon: '⚠️' },
  { name: 'Lapsed Acquisition (One-Time Triers)', desc: 'Tried the brand once but never returned. Large addressable audience.', strategy: 'Second-purchase incentives, trial bundles, targeted remarketing.', color: '#eab308', icon: '🔁' },
  { name: 'Category Entrants (Non-Brand)', desc: 'Active category buyers who have never purchased the target brand.', strategy: 'Awareness campaigns, sampling, competitive switch offers.', color: '#64748b', icon: '🆕' },
  { name: 'Single-Unit Purchasers', desc: 'Buy the brand but only single units per trip. Growth headroom via basket building.', strategy: 'Bundle offers, multi-buy promotions, larger size education.', color: '#06b6d4', icon: '1️⃣' },
  { name: 'Lapsed High-Value Customers', desc: 'Previously high-value buyers now completely lapsed. Small but valuable recovery pool.', strategy: 'Premium win-back offers, VIP outreach, personalized re-engagement.', color: '#f97316', icon: '👑' },
  { name: 'Transaction Light Buyers', desc: 'Very low transaction frequency and value. Marginal engagement.', strategy: 'Low-cost nudges, email reminders, cost-efficient digital retargeting.', color: '#84cc16', icon: '🪶' },
];

export default function CustomerSegmentation() {
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    loadCSV('_selection_summary.csv').then(d => { if (d) setSummary(d); });
  }, []);

  const treeData = summary ? [{
    type: 'treemap',
    labels: summary.map(s => s.Segment),
    parents: summary.map(() => ''),
    values: summary.map(s => s.Selected_N || s.Train_Count || 1),
    text: summary.map(s => `${s.Selected_N?.toLocaleString()} customers<br>Avg Rev: $${s.Mean_Pred?.toFixed(1)}`),
    textinfo: 'label+text',
    marker: {
      colors: ['#f43f5e', '#f97316', '#eab308', '#84cc16', '#3b82f6', '#8b5cf6', '#64748b', '#06b6d4'],
    },
    textfont: { family: 'Inter, sans-serif', size: 13, color: '#ffffff' },
    hovertemplate: '<b>%{label}</b><br>Customers: %{value:,.0f}<br>Train %: %{customdata:.1f}%<extra></extra>',
    customdata: summary.map(s => s.Train_Pct || 0),
  }] : [];

  const pieData = summary ? [{
    type: 'pie',
    labels: summary.map(s => s.Segment.length > 22 ? s.Segment.substring(0, 22) + '…' : s.Segment),
    values: summary.map(s => s.Train_Count || 0),
    marker: { colors: ['#f43f5e', '#f97316', '#eab308', '#84cc16', '#3b82f6', '#8b5cf6', '#64748b', '#06b6d4'] },
    hole: 0.45,
    textinfo: 'percent',
    textfont: { family: 'Inter, sans-serif', size: 11, color: '#fff' },
    hovertemplate: '<b>%{label}</b><br>Count: %{value:,.0f}<br>Share: %{percent}<extra></extra>',
  }] : [];

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 6</div>
        <h1 className="step-title">Customer Segmentation</h1>
        <p className="step-description">
          Customers are classified into <strong>8 behavioral segments</strong> based on purchase patterns, 
          brand loyalty, and engagement level. Each segment receives tailored XGBoost predictions.
        </p>
      </div>

      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Total Segments</div>
          <div className="stat-value blue">8</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Largest Segment</div>
          <div className="stat-value purple">35.1%</div>
          <div className="stat-sub">Category Entrants</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Highest Value</div>
          <div className="stat-value emerald">$39.50</div>
          <div className="stat-sub">Brand Loyalists avg</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Selected</div>
          <div className="stat-value amber">{summary ? summary.reduce((a, s) => a + (s.Selected_N || 0), 0).toLocaleString() : '82,380'}</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">🗂️ Segment Size (Treemap)</div>
          {treeData.length > 0 && (
            <Plot
              data={treeData}
              layout={{
                paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                margin: { t: 10, b: 10, l: 10, r: 10 },
                height: 380,
                font: { family: 'Inter, sans-serif' },
              }}
              config={{ displayModeBar: false, responsive: true }}
              style={{ width: '100%' }}
            />
          )}
        </div>
        <div className="card">
          <div className="card-title">📊 Segment Distribution</div>
          {pieData.length > 0 && (
            <Plot
              data={pieData}
              layout={{
                paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                margin: { t: 10, b: 10, l: 10, r: 10 },
                height: 380,
                font: { family: 'Inter, sans-serif', color: '#94a3b8' },
                showlegend: true,
                legend: { font: { size: 10, color: '#94a3b8' }, x: 1, y: 0.5 },
              }}
              config={{ displayModeBar: false, responsive: true }}
              style={{ width: '100%' }}
            />
          )}
        </div>
      </div>

      <h3 className="section-title">Segment Profiles & Strategies</h3>
      <div className="grid-2">
        {SEGMENT_PROFILES.map((seg, i) => (
          <div className="card" key={i}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
              <span style={{ fontSize: 22 }}>{seg.icon}</span>
              <div>
                <div style={{ fontWeight: 700, fontSize: 14 }}>{seg.name}</div>
              </div>
              <div style={{ marginLeft: 'auto', width: 8, height: 8, borderRadius: '50%', background: seg.color, boxShadow: `0 0 8px ${seg.color}50` }} />
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, marginBottom: 10 }}>{seg.desc}</div>
            <div style={{ fontSize: 12, color: 'var(--accent-emerald)', lineHeight: 1.5 }}>
              <strong>Strategy:</strong> {seg.strategy}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
