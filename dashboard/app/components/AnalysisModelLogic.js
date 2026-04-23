'use client';
import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { loadCSV } from '../utils/dataLoader';

const SEGMENT_CONFIGS = [
  { name: 'High-Risk Declining Buyers', type: 'Engagement_Retention', weight: 3, thresh: 0.5, color: '#f43f5e' },
  { name: 'Lapsed High-Value Customers', type: 'Engagement_Retention', weight: 1, thresh: 0.0, color: '#f97316' },
  { name: 'Lapsed Acquisition (One-Time Triers)', type: 'Engagement_Retention', weight: 3, thresh: 0.5, color: '#eab308' },
  { name: 'Transaction Light Buyers', type: 'Engagement_Retention', weight: 1, thresh: 0.0, color: '#84cc16' },
  { name: 'Brand Loyalists', type: 'Loyalty_Brand_Affinity', weight: 5, thresh: 0.6, color: '#3b82f6' },
  { name: 'Omnichannel Switchers', type: 'Loyalty_Brand_Affinity', weight: 3, thresh: 0.6, color: '#8b5cf6' },
  { name: 'Category Entrants (Non-Brand)', type: 'Loyalty_Brand_Affinity', weight: 0, thresh: 0.0, color: '#64748b' },
  { name: 'Single-Unit Purchasers', type: 'Loyalty_Brand_Affinity', weight: 5, thresh: 0.5, color: '#06b6d4' },
];

export default function AnalysisModelLogic() {
  const [training, setTraining] = useState(null);
  const [seqMetrics, setSeqMetrics] = useState(null);

  useEffect(() => {
    loadCSV('training_report.csv').then(d => { if (d) setTraining(d); });
    loadCSV('Model_Metrics.csv').then(d => { if (d) setSeqMetrics(d); });
  }, []);

  const trainedModels = training ? training.filter(t => t.Status === 'Trained') : [];

  const aucData = trainedModels.length > 0 ? [{
    type: 'bar',
    y: trainedModels.map(t => t.Segment.length > 25 ? t.Segment.substring(0, 25) + '…' : t.Segment).reverse(),
    x: trainedModels.map(t => t.AUC_Test).reverse(),
    orientation: 'h',
    marker: {
      color: trainedModels.map(t => {
        if (t.AUC_Test >= 85) return '#10b981';
        if (t.AUC_Test >= 65) return '#f59e0b';
        return '#f43f5e';
      }).reverse(),
    },
    text: trainedModels.map(t => t.AUC_Test ? t.AUC_Test.toFixed(1) : 'N/A').reverse(),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 11 },
    hovertemplate: '<b>%{y}</b><br>AUC: %{x:.1f}<extra></extra>',
  }] : [];

  const r2Data = trainedModels.length > 0 ? [{
    type: 'bar',
    y: trainedModels.map(t => t.Segment.length > 25 ? t.Segment.substring(0, 25) + '…' : t.Segment).reverse(),
    x: trainedModels.map(t => t.R2_Test).reverse(),
    orientation: 'h',
    marker: {
      color: trainedModels.map(t => {
        if (t.R2_Test >= 0.4) return '#10b981';
        if (t.R2_Test >= 0.1) return '#f59e0b';
        return '#f43f5e';
      }).reverse(),
    },
    text: trainedModels.map(t => t.R2_Test != null ? t.R2_Test.toFixed(3) : 'N/A').reverse(),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 11 },
    hovertemplate: '<b>%{y}</b><br>R²: %{x:.4f}<extra></extra>',
  }] : [];

  const seqMetricsMap = {};
  if (seqMetrics) seqMetrics.forEach(m => { seqMetricsMap[m.Metric] = m.Value; });

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 4</div>
        <h1 className="step-title">Analysis / Model Logic</h1>
        <p className="step-description">
          Two model families power the pipeline: <strong>Per-segment XGBoost classifiers + regressors</strong> for revenue prediction, 
          and a <strong>Channel Sequence XGBoost classifier</strong> for conversion probability scoring.
        </p>
      </div>

      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Segments Modeled</div>
          <div className="stat-value blue">{trainedModels.length || 7}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Model Types</div>
          <div className="stat-value purple">2</div>
          <div className="stat-sub">Classifier + Regressor</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Seq. Model AUC</div>
          <div className="stat-value emerald">{seqMetricsMap.AUC_ROC_Test ? (seqMetricsMap.AUC_ROC_Test * 100).toFixed(1) + '%' : '100%'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Seq. Features</div>
          <div className="stat-value amber">{seqMetricsMap.N_Features || 80}</div>
        </div>
      </div>

      {aucData.length > 0 && (
        <div className="grid-2">
          <div className="card">
            <div className="card-title">🎯 Classifier AUC by Segment</div>
            <Plot
              data={aucData}
              layout={{
                paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                font: { family: 'Inter, sans-serif', color: '#94a3b8' },
                margin: { t: 10, b: 40, l: 200, r: 60 },
                xaxis: { title: 'AUC Score', gridcolor: 'rgba(255,255,255,0.04)', range: [0, 100] },
                yaxis: { automargin: true, tickfont: { size: 11 } },
                height: 320,
              }}
              config={{ displayModeBar: false, responsive: true }}
              style={{ width: '100%' }}
            />
          </div>
          <div className="card">
            <div className="card-title">📈 Regressor R² by Segment</div>
            <Plot
              data={r2Data}
              layout={{
                paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                font: { family: 'Inter, sans-serif', color: '#94a3b8' },
                margin: { t: 10, b: 40, l: 200, r: 60 },
                xaxis: { title: 'R² Score', gridcolor: 'rgba(255,255,255,0.04)' },
                yaxis: { automargin: true, tickfont: { size: 11 } },
                height: 320,
              }}
              config={{ displayModeBar: false, responsive: true }}
              style={{ width: '100%' }}
            />
          </div>
        </div>
      )}

      <div className="full-width card">
        <div className="card-title">⚙️ Segment Model Configurations</div>
        <table className="data-table">
          <thead>
            <tr><th>Segment</th><th>Type</th><th>Weight</th><th>Threshold</th><th>Status</th></tr>
          </thead>
          <tbody>
            {SEGMENT_CONFIGS.map((s, i) => (
              <tr key={i}>
                <td style={{ fontWeight: 600 }}>{s.name}</td>
                <td><span className="tag purple">{s.type}</span></td>
                <td>{s.weight}</td>
                <td>{s.thresh}</td>
                <td><span className="tag green">{s.name === 'Category Entrants (Non-Brand)' ? 'Skipped' : 'Trained'}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {seqMetrics && (
        <div className="full-width card">
          <div className="card-title">🔗 Sequence Conversion Model Metrics</div>
          <table className="data-table">
            <thead><tr><th>Metric</th><th>Value</th></tr></thead>
            <tbody>
              {seqMetrics.map((m, i) => (
                <tr key={i}>
                  <td>{m.Metric}</td>
                  <td style={{ fontWeight: 600, fontFamily: 'monospace' }}>
                    {typeof m.Value === 'number' ? (m.Value < 10 ? m.Value.toFixed(4) : m.Value.toLocaleString()) : m.Value}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
