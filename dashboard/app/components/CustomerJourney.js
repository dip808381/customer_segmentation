'use client';
import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { loadCSV } from '../utils/dataLoader';

export default function CustomerJourney() {
  const [convData, setConvData] = useState(null);
  const [channelMapping, setChannelMapping] = useState(null);

  useEffect(() => {
    loadCSV('Full_Conversion_Probability_Table.csv').then(d => { if (d) setConvData(d); });
    loadCSV('PartA_Channel_Funnel_Mapping.csv').then(d => { if (d) setChannelMapping(d); });
  }, []);

  // Funnel data
  const funnelStages = [
    { stage: 'Awareness', count: 25000, color: '#3b82f6', desc: 'Brand/category exposure via channels (TV, Social, Display, Audio)' },
    { stage: 'Consideration', count: 13642, color: '#8b5cf6', desc: 'Active engagement — clicks, views, app opens across 8 channels' },
    { stage: 'Conversion', count: 4666, color: '#10b981', desc: 'Purchase completed — 26% of total journey base converts' },
    { stage: 'Retention', count: 1693, color: '#f59e0b', desc: 'Repeat purchase / retained customers post-conversion' },
  ];

  const funnelData = [{
    type: 'funnel',
    y: funnelStages.map(s => s.stage),
    x: funnelStages.map(s => s.count),
    textinfo: 'value+percent initial',
    textposition: 'inside',
    textfont: { family: 'Inter, sans-serif', size: 14, color: '#ffffff' },
    marker: {
      color: funnelStages.map(s => s.color),
      line: { width: 0 },
    },
    connector: { line: { color: 'rgba(255,255,255,0.06)', width: 1 } },
    hovertemplate: '<b>%{y}</b><br>Customers: %{x:,.0f}<br>%{percentInitial:.1%} of initial<extra></extra>',
  }];

  // Channel conversion rates by stage
  const conversionStage = convData ? convData.filter(d => d.Stage === 'Conversion') : [];
  const retentionStage = convData ? convData.filter(d => d.Stage === 'Retention') : [];

  const channelConvData = conversionStage.length > 0 ? [{
    type: 'bar',
    name: 'Conversion Stage',
    x: conversionStage.map(d => d.Channel_Display),
    y: conversionStage.map(d => (d.Conv_Prob_vs_Stage * 100)),
    marker: { color: '#10b981' },
    text: conversionStage.map(d => (d.Conv_Prob_vs_Stage * 100).toFixed(1) + '%'),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 10 },
    hovertemplate: '<b>%{x}</b><br>Conv Rate: %{y:.1f}%<br>Users: ' + conversionStage.map(d => d.N_Channel_Users?.toLocaleString()).join(',') + '<extra></extra>',
  }] : [];

  const retentionConvData = retentionStage.length > 0 ? [{
    type: 'bar',
    name: 'Retention Stage',
    x: retentionStage.map(d => d.Channel_Display),
    y: retentionStage.map(d => (d.Conv_Prob_vs_Stage * 100)),
    marker: { color: '#f59e0b' },
    text: retentionStage.map(d => (d.Conv_Prob_vs_Stage * 100).toFixed(1) + '%'),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 10 },
  }] : [];

  // Heatmap of channel × stage conversion
  const stages = ['Conversion', 'Retention'];
  const channels = ['Email', 'SMS', 'TV', 'MobileApp', 'WebDisplay', 'Search', 'Social', 'Audio'];
  const heatmapZ = stages.map(stage => {
    return channels.map(ch => {
      const row = convData?.find(d => d.Stage === stage && d.Channel_Display === ch);
      return row ? (row.Conv_Prob_vs_Stage * 100) : 0;
    });
  });

  const heatmapData = convData ? [{
    type: 'heatmap',
    z: heatmapZ,
    x: channels,
    y: stages,
    colorscale: [[0, '#0a0e1a'], [0.3, '#1e3a5f'], [0.6, '#2563eb'], [1, '#10b981']],
    text: heatmapZ.map(row => row.map(v => v.toFixed(1) + '%')),
    texttemplate: '%{text}',
    textfont: { size: 11, color: '#fff' },
    hovertemplate: '<b>%{x}</b> × %{y}<br>Conv Rate: %{z:.1f}%<extra></extra>',
    showscale: true,
    colorbar: { title: { text: 'Conv %', font: { color: '#94a3b8', size: 11 } }, tickfont: { color: '#94a3b8' } },
  }] : [];

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 7</div>
        <h1 className="step-title">Customer Journey</h1>
        <p className="step-description">
          The journey spans from <strong>Awareness</strong> through <strong>Consideration</strong>, 
          <strong>Conversion</strong>, and <strong>Retention</strong>. Each stage shows channel effectiveness 
          and conversion probabilities.
        </p>
      </div>

      <div className="grid-4">
        {funnelStages.map((s, i) => (
          <div className="stat-card" key={i}>
            <div className="stat-label">{s.stage}</div>
            <div className="stat-value" style={{ color: s.color }}>{s.count.toLocaleString()}</div>
            <div className="stat-sub">{i > 0 ? `${((s.count / funnelStages[0].count) * 100).toFixed(1)}% of initial` : 'Total reach'}</div>
          </div>
        ))}
      </div>

      <div className="full-width card">
        <div className="card-title">🔽 Customer Journey Funnel</div>
        <Plot
          data={funnelData}
          layout={{
            paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
            font: { family: 'Inter, sans-serif', color: '#94a3b8' },
            margin: { t: 20, b: 20, l: 120, r: 20 },
            height: 350,
            funnelmode: 'stack',
          }}
          config={{ displayModeBar: false, responsive: true }}
          style={{ width: '100%' }}
        />
      </div>

      <div className="grid-2">
        {channelConvData.length > 0 && (
          <div className="card">
            <div className="card-title">📗 Conversion Stage — Channel Rates</div>
            <Plot
              data={channelConvData}
              layout={{
                paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                font: { family: 'Inter, sans-serif', color: '#94a3b8' },
                margin: { t: 10, b: 60, l: 50, r: 20 },
                xaxis: { tickangle: -30, tickfont: { size: 11 } },
                yaxis: { title: 'Conv Rate (%)', gridcolor: 'rgba(255,255,255,0.04)' },
                height: 320,
                showlegend: false,
              }}
              config={{ displayModeBar: false, responsive: true }}
              style={{ width: '100%' }}
            />
          </div>
        )}
        {retentionConvData.length > 0 && (
          <div className="card">
            <div className="card-title">📙 Retention Stage — Channel Rates</div>
            <Plot
              data={retentionConvData}
              layout={{
                paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                font: { family: 'Inter, sans-serif', color: '#94a3b8' },
                margin: { t: 10, b: 60, l: 50, r: 20 },
                xaxis: { tickangle: -30, tickfont: { size: 11 } },
                yaxis: { title: 'Conv Rate (%)', gridcolor: 'rgba(255,255,255,0.04)' },
                height: 320,
                showlegend: false,
              }}
              config={{ displayModeBar: false, responsive: true }}
              style={{ width: '100%' }}
            />
          </div>
        )}
      </div>

      {heatmapData.length > 0 && (
        <div className="full-width card">
          <div className="card-title">🔥 Channel × Stage Conversion Heatmap</div>
          <Plot
            data={heatmapData}
            layout={{
              paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
              font: { family: 'Inter, sans-serif', color: '#94a3b8' },
              margin: { t: 20, b: 60, l: 100, r: 80 },
              xaxis: { tickfont: { size: 12 } },
              yaxis: { tickfont: { size: 12 } },
              height: 260,
            }}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      )}

      <div className="full-width card">
        <div className="card-title">📌 Journey Stage Insights</div>
        <ul className="insight-list">
          <li className="insight-item">
            <div className="insight-dot blue" />
            <div className="insight-text"><strong>Awareness → Consideration:</strong> All 8 channels are active in the consideration stage. ~13.6K customers enter consideration from a total reach of ~25K.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot emerald" />
            <div className="insight-text"><strong>Consideration → Conversion:</strong> Email (45.5%) and SMS (44.8%) drive the highest conversion probability. Only 34.2% of consideration-stage customers convert.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot amber" />
            <div className="insight-text"><strong>Conversion → Retention:</strong> SMS (45.5%) and Search (43.5%) lead retention. Retention stage captures 36.3% of converters.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot purple" />
            <div className="insight-text"><strong>Channel efficiency within stage:</strong> All channels in the retention stage achieve nearly 100% conversion probability among their users, indicating strong self-selection.</div>
          </li>
        </ul>
      </div>
    </div>
  );
}
