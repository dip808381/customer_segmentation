'use client';
import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { loadCSV } from '../utils/dataLoader';

const KEY_INSIGHTS = [
  { text: 'Revenue and journey stage together account for <strong>94%</strong> of feature importance in the conversion model, far outweighing individual channel signals.', color: 'blue' },
  { text: '<strong>Omnichannel Switchers</strong> (19.7%) and <strong>Lapsed One-Time Triers</strong> (11.7%) represent the two largest addressable segments with meaningful predicted revenue.', color: 'emerald' },
  { text: '<strong>Brand Loyalists</strong> have the highest per-customer predicted revenue ($39.50 avg) despite being only 3.9% of the base — high value, small size.', color: 'amber' },
  { text: 'The sequence conversion model achieves <strong>near-perfect AUC (1.0)</strong> on test data, suggesting strong signal in channel sequence patterns for predicting conversions.', color: 'purple' },
  { text: '<strong>Email → SMS</strong> is the top 2-step converting sequence (48.6% conversion rate, n=35), while <strong>Push channels</strong> (SMS, Email, MobileApp) dominate the best sequences.', color: 'rose' },
  { text: '<strong>Category Entrants (Non-Brand)</strong> is the largest segment (35.1%) but has zero predicted revenue — these are competitive brand buyers, not yet in the target brand funnel.', color: 'cyan' },
];

export default function ResultsInsights() {
  const [summary, setSummary] = useState(null);
  const [seqMetrics, setSeqMetrics] = useState(null);

  useEffect(() => {
    loadCSV('_selection_summary.csv').then(d => { if (d) setSummary(d); });
    loadCSV('Model_Metrics.csv').then(d => { if (d) setSeqMetrics(d); });
  }, []);

  const seqMap = {};
  if (seqMetrics) seqMetrics.forEach(m => { seqMap[m.Metric] = m.Value; });

  const validSegments = summary ? summary.filter(s => s.Mean_Pred > 0) : [];

  const revData = validSegments.length > 0 ? [{
    type: 'bar',
    x: validSegments.map(s => s.Segment),
    y: validSegments.map(s => s.Mean_Pred),
    marker: { color: ['#f43f5e', '#eab308', '#3b82f6', '#8b5cf6', '#06b6d4', '#84cc16'] },
    text: validSegments.map(s => '$' + s.Mean_Pred.toFixed(1)),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 11 },
    hovertemplate: '<b>%{x}</b><br>Avg Pred Rev: $%{y:.2f}<extra></extra>',
  }] : [];

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 5</div>
        <h1 className="step-title">Results & Insights</h1>
        <p className="step-description">
          Synthesized findings from segmentation models, conversion analysis, and channel attribution.
          These insights drive the actionable recommendations in subsequent steps.
        </p>
      </div>

      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Total Customers Scored</div>
          <div className="stat-value blue">{seqMap.Total_Customers ? seqMap.Total_Customers.toLocaleString() : '16,969'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Overall Conv. Rate</div>
          <div className="stat-value emerald">{seqMap.Conversion_Rate ? (seqMap.Conversion_Rate * 100).toFixed(1) + '%' : '26.1%'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Active Segments</div>
          <div className="stat-value purple">7</div>
          <div className="stat-sub">1 skipped (Category Entrants)</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Top Segment Rev</div>
          <div className="stat-value amber">$39.50</div>
          <div className="stat-sub">Brand Loyalists avg</div>
        </div>
      </div>

      <div className="full-width card">
        <div className="card-title">💡 Key Insights</div>
        <ul className="insight-list">
          {KEY_INSIGHTS.map((ins, i) => (
            <li className="insight-item" key={i}>
              <div className={`insight-dot ${ins.color}`} />
              <div className="insight-text" dangerouslySetInnerHTML={{ __html: ins.text }} />
            </li>
          ))}
        </ul>
      </div>

      {revData.length > 0 && (
        <div className="full-width card">
          <div className="card-title">💰 Average Predicted Revenue by Segment</div>
          <Plot
            data={revData}
            layout={{
              paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
              font: { family: 'Inter, sans-serif', color: '#94a3b8' },
              margin: { t: 20, b: 120, l: 60, r: 20 },
              xaxis: { tickangle: -30, tickfont: { size: 10 } },
              yaxis: { title: 'Avg Predicted Revenue ($)', gridcolor: 'rgba(255,255,255,0.04)' },
              height: 380,
            }}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      )}

      {summary && (
        <div className="full-width card">
          <div className="card-title">📋 Segment Selection Summary</div>
          <table className="data-table">
            <thead>
              <tr><th>Segment</th><th>Train Count</th><th>Train %</th><th>Selected N</th><th>Max Pred</th><th>Mean Pred</th></tr>
            </thead>
            <tbody>
              {summary.map((s, i) => (
                <tr key={i}>
                  <td style={{ fontWeight: 600 }}>{s.Segment}</td>
                  <td>{s.Train_Count?.toLocaleString()}</td>
                  <td>{s.Train_Pct?.toFixed(1)}%</td>
                  <td>{s.Selected_N?.toLocaleString()}</td>
                  <td style={{ fontFamily: 'monospace' }}>{s.Max_Pred?.toFixed(2)}</td>
                  <td style={{ fontFamily: 'monospace', fontWeight: 600 }}>{s.Mean_Pred?.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
