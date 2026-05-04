'use client';
import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { loadCSV } from '../utils/dataLoader';

const RECOMMENDATIONS = [
  {
    segment: 'Brand Loyalists',
    priority: 'high',
    action: 'Activate loyalty program with tiered rewards. Introduce premium/limited-edition SKUs. Cross-sell complementary categories.',
    channel: 'Email → SMS → MobileApp',
    expected: '+15-20% basket size, +10% retention lift',
    icon: '💎',
  },
  {
    segment: 'Omnichannel Switchers',
    priority: 'high',
    action: 'Competitive switch offers triggered by competitor purchase signals. Brand differentiation campaigns emphasizing unique value.',
    channel: 'TV → Email → SMS',
    expected: '+8-12% brand share shift',
    icon: '🔄',
  },
  {
    segment: 'High-Risk Declining',
    priority: 'high',
    action: 'Immediate win-back campaign with personalized discount (15-20% off). Re-engagement email sequence + SMS follow-up.',
    channel: 'Email → Audio → SMS',
    expected: 'Recover 25-30% of at-risk revenue',
    icon: '⚠️',
  },
  {
    segment: 'Lapsed One-Time Triers',
    priority: 'medium',
    action: 'Second-purchase incentive bundles. Targeted remarketing within 30 days of first trial. Share reviews & social proof.',
    channel: 'Search → SMS → Email',
    expected: '+5-8% repeat purchase rate',
    icon: '🔁',
  },
  {
    segment: 'Category Entrants',
    priority: 'medium',
    action: 'Brand awareness campaigns: sampling, trial packs, in-store demos. Digital display ads for brand education.',
    channel: 'TV → Social → WebDisplay',
    expected: 'Acquire 3-5% as new brand triers',
    icon: '🆕',
  },
  {
    segment: 'Single-Unit Purchasers',
    priority: 'low',
    action: 'Multi-buy promotions (Buy 2 Get 1). Larger size education campaigns. Bundle with complementary products.',
    channel: 'SMS → WebDisplay → Email',
    expected: '+20-30% units per trip',
    icon: '1️⃣',
  },
];

export default function NextBestAction() {
  const [optSeq, setOptSeq] = useState(null);
  const [pairData, setPairData] = useState(null);
  const [bestSeq, setBestSeq] = useState(null);
  const [featData, setFeatData] = useState(null);
  const [recData, setRecData] = useState(null);

  // Customer lookup state
  const [lookupId, setLookupId] = useState('');
  const [lookupResult, setLookupResult] = useState(null);
  const [lookupError, setLookupError] = useState('');

  useEffect(() => {
    loadCSV('Optimal_Sequence_Recommendations.csv').then(d => { if (d) setOptSeq(d); });
    loadCSV('Channel_Pair_Conversion_Rates.csv').then(d => { if (d) setPairData(d); });
    loadCSV('Best_Converting_Sequences.csv').then(d => { if (d) setBestSeq(d); });
    loadCSV('Feature_Importance.csv').then(d => { if (d) setFeatData(d); });
    loadCSV('NonConverted_Recommendations.csv').then(d => { if (d) setRecData(d); });
  }, []);

  // Customer lookup handler
  const handleLookup = () => {
    setLookupError('');
    setLookupResult(null);
    if (!lookupId.trim()) { setLookupError('Please enter a Customer ID.'); return; }
    if (!recData) { setLookupError('Data is still loading. Please wait.'); return; }

    const id = lookupId.trim();
    const match = recData.find(r => String(r['Customer ID']) === id);
    if (!match) {
      setLookupError(`Customer ID "${id}" not found. This customer may have already converted. Try IDs like 10002, 10005, 10006.`);
      return;
    }

    // Find best matching sequences for this customer's channels
    const channels = match.current_sequence ? match.current_sequence.split(' → ') : [];
    let matchingSeqs = [];
    if (bestSeq) {
      matchingSeqs = bestSeq
        .filter(s => {
          const seqChannels = s.channel_sequence ? s.channel_sequence.split(' → ') : [];
          return channels.some(ch => seqChannels.includes(ch));
        })
        .slice(0, 5);
    }

    // Match to a segment recommendation
    const segMatch = RECOMMENDATIONS.find(rec => {
      const lc = (match.current_sequence || '').toLowerCase();
      if (rec.segment === 'Brand Loyalists' && channels.includes('Email')) return true;
      if (rec.segment === 'Category Entrants' && channels.includes('TV')) return true;
      return false;
    }) || RECOMMENDATIONS[0];

    setLookupResult({ customer: match, channels, matchingSeqs, segMatch });
  };

  const handleKeyDown = (e) => { if (e.key === 'Enter') handleLookup(); };

  // Optimal sequences chart
  const seqChartData = optSeq ? [{
    type: 'bar',
    y: optSeq.map(s => s.Sequence.length > 42 ? s.Sequence.substring(0, 42) + '…' : s.Sequence).reverse(),
    x: optSeq.map(s => (s.Model_Prob * 100)).reverse(),
    orientation: 'h',
    marker: {
      color: optSeq.map((s, i) => {
        const t = 1 - i / optSeq.length;
        return `rgba(16, 185, 129, ${0.3 + t * 0.7})`;
      }).reverse(),
    },
    text: optSeq.map(s => (s.Model_Prob * 100).toFixed(1) + '%').reverse(),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 10 },
    hovertemplate: '<b>%{y}</b><br>Model Prob: %{x:.1f}%<extra></extra>',
  }] : [];

  // Channel pairs chart
  const topPairs = pairData ? pairData.slice(0, 12) : [];
  const pairChartData = topPairs.length > 0 ? [{
    type: 'bar',
    y: topPairs.map(p => p.Pair).reverse(),
    x: topPairs.map(p => (p.Conv_Rate * 100)).reverse(),
    orientation: 'h',
    marker: {
      color: topPairs.map((_, i) => {
        const t = 1 - i / topPairs.length;
        return `rgba(139, 92, 246, ${0.3 + t * 0.7})`;
      }).reverse(),
    },
    text: topPairs.map(p => (p.Conv_Rate * 100).toFixed(1) + '%').reverse(),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 10 },
    hovertemplate: '<b>%{y}</b><br>Conv Rate: %{x:.1f}%<br>N: ' + topPairs.map(p => p.N).reverse().join(', ') + '<extra></extra>',
  }] : [];

  // Feature Importance chart
  const topFeats = featData ? featData.slice(0, 15) : [];
  const featChartData = topFeats.length > 0 ? [{
    type: 'bar',
    y: topFeats.map(f => f.Feature).reverse(),
    x: topFeats.map(f => parseFloat(f.Pct)).reverse(),
    orientation: 'h',
    marker: {
      color: topFeats.map((_, i) => {
        const t = 1 - i / topFeats.length;
        return `rgba(56, 189, 248, ${0.3 + t * 0.7})`;
      }).reverse(),
    },
    text: topFeats.map(f => f.Pct + '%').reverse(),
    textposition: 'outside',
    textfont: { color: '#94a3b8', size: 10 },
    hovertemplate: '<b>%{y}</b><br>Importance: %{x}%<extra></extra>',
  }] : [];

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 8</div>
        <h1 className="step-title">Next Best Action</h1>
        <p className="step-description">
          Data-driven recommendations combining segment predictions, channel sequence analysis, 
          and conversion probability models into actionable marketing playbooks.
        </p>
      </div>

      {/* ── Customer Intelligence Lookup ── */}
      <div className="lookup-section">
        <div className="lookup-title">🔍 Customer Intelligence Lookup</div>
        <div className="lookup-sub">Enter a Customer ID to view their current journey, recommended next channel, and predicted conversion lift.</div>
        <div className="lookup-input-row">
          <div className="lookup-field">
            <label>Customer ID</label>
            <input
              type="text"
              placeholder="e.g. 10002"
              value={lookupId}
              onChange={e => setLookupId(e.target.value)}
              onKeyDown={handleKeyDown}
            />
          </div>
          <button className="lookup-btn" onClick={handleLookup} disabled={!recData}>
            {!recData ? '⏳ Loading…' : '🔎 Lookup'}
          </button>
        </div>

        {lookupError && <div className="lookup-error">⚠️ {lookupError}</div>}

        {lookupResult && (
          <div className="lookup-result">
            <div className="lookup-result-header">
              <div>
                <div className="lookup-cust-id">Customer #{lookupResult.customer['Customer ID']}</div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>
                  Journey length: {lookupResult.customer.current_length} touchpoints
                </div>
              </div>
              <span className="lookup-segment-tag">
                🎯 {lookupResult.segMatch.icon} {lookupResult.segMatch.segment}
              </span>
            </div>

            <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8, textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Current Journey → Recommended Next Channel
            </div>
            <div className="lookup-journey-flow">
              {lookupResult.channels.map((ch, i) => (
                <span key={i} style={{ display: 'contents' }}>
                  {i > 0 && <span className="journey-arrow">→</span>}
                  <span className="journey-channel">{ch}</span>
                </span>
              ))}
              <span className="journey-arrow">→</span>
              <span className="journey-channel recommended">
                ✨ {lookupResult.customer.recommended_next_channel}
              </span>
            </div>

            <div className="lookup-metrics">
              <div className="lookup-metric">
                <div className="lookup-metric-label">Current Probability</div>
                <div className="lookup-metric-value blue">
                  {(lookupResult.customer.current_probability * 100).toFixed(2)}%
                </div>
              </div>
              <div className="lookup-metric">
                <div className="lookup-metric-label">New Probability</div>
                <div className="lookup-metric-value emerald">
                  {(lookupResult.customer.new_probability * 100).toFixed(2)}%
                </div>
              </div>
              <div className="lookup-metric">
                <div className="lookup-metric-label">Predicted Lift</div>
                <div className="lookup-metric-value amber">
                  +{(lookupResult.customer.probability_lift * 100).toFixed(2)}%
                </div>
              </div>
            </div>

            {lookupResult.matchingSeqs.length > 0 && (
              <div style={{ marginTop: 20 }}>
                <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 10, color: 'var(--text-primary)' }}>
                  🏆 Top Converting Sequences Using Similar Channels
                </div>
                <table className="data-table">
                  <thead>
                    <tr><th>Sequence</th><th>Conv Rate</th><th>Model Prob</th><th>Avg Revenue</th></tr>
                  </thead>
                  <tbody>
                    {lookupResult.matchingSeqs.map((s, i) => (
                      <tr key={i}>
                        <td style={{ fontSize: 12, whiteSpace: 'normal', maxWidth: 250 }}>{s.channel_sequence}</td>
                        <td style={{ fontFamily: 'monospace' }}>{s.observed_conv_rate != null ? (s.observed_conv_rate * 100).toFixed(1) + '%' : '—'}</td>
                        <td style={{ fontFamily: 'monospace' }}>{s.model_conv_prob != null ? (s.model_conv_prob * 100).toFixed(1) + '%' : '—'}</td>
                        <td style={{ fontFamily: 'monospace' }}>${s.avg_revenue != null ? s.avg_revenue.toFixed(2) : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div style={{ marginTop: 16, padding: '12px 16px', background: 'rgba(16,185,129,0.08)', borderRadius: 8, border: '1px solid rgba(16,185,129,0.15)' }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--accent-emerald)', marginBottom: 4 }}>
                📋 Recommended Action — {lookupResult.segMatch.segment}
              </div>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                {lookupResult.segMatch.action}
              </div>
              <div style={{ fontSize: 12, color: 'var(--accent-emerald)', marginTop: 6 }}>
                📈 Expected: {lookupResult.segMatch.expected}
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="grid-3">
        <div className="stat-card">
          <div className="stat-label">Recommended Actions</div>
          <div className="stat-value blue">{RECOMMENDATIONS.length}</div>
          <div className="stat-sub">Segment-specific playbooks</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Top Sequence</div>
          <div className="stat-value emerald">{optSeq ? (optSeq[0]?.Model_Prob * 100).toFixed(1) + '%' : '47.5%'}</div>
          <div className="stat-sub">Predicted conversion prob</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Best 2-Step</div>
          <div className="stat-value purple">Email → SMS</div>
          <div className="stat-sub">48.6% observed conv rate</div>
        </div>
      </div>

      <h3 className="section-title">🎯 Segment-Level Recommendations</h3>
      <div className="grid-2">
        {RECOMMENDATIONS.map((rec, i) => (
          <div className="rec-card" key={i}>
            <div className={`rec-priority ${rec.priority}`}>{rec.priority} priority</div>
            <h4>{rec.icon} {rec.segment}</h4>
            <p style={{ marginBottom: 10 }}>{rec.action}</p>
            <div style={{ display: 'flex', gap: 16, fontSize: 12 }}>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Channel: </span>
                <span className="tag blue">{rec.channel}</span>
              </div>
            </div>
            <div style={{ fontSize: 12, color: 'var(--accent-emerald)', marginTop: 8 }}>
              📈 Expected: {rec.expected}
            </div>
          </div>
        ))}
      </div>

      {seqChartData.length > 0 && (
        <div className="full-width card" style={{ marginTop: 24 }}>
          <div className="card-title">🔗 Optimal Channel Sequences (Model-Scored)</div>
          <Plot
            data={seqChartData}
            layout={{
              paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
              font: { family: 'Inter, sans-serif', color: '#94a3b8' },
              margin: { t: 10, b: 40, l: 300, r: 60 },
              xaxis: { title: 'Predicted Conv. Prob (%)', gridcolor: 'rgba(255,255,255,0.04)' },
              yaxis: { automargin: true, tickfont: { size: 11 } },
              height: 450,
            }}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      )}

      {pairChartData.length > 0 && (
        <div className="full-width card">
          <div className="card-title">🔀 Top Channel Pair Conversion Rates</div>
          <Plot
            data={pairChartData}
            layout={{
              paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
              font: { family: 'Inter, sans-serif', color: '#94a3b8' },
              margin: { t: 10, b: 40, l: 200, r: 60 },
              xaxis: { title: 'Conversion Rate (%)', gridcolor: 'rgba(255,255,255,0.04)' },
              yaxis: { automargin: true, tickfont: { size: 11 } },
              height: 400,
            }}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      )}

      {bestSeq && (
        <div className="full-width card">
          <div className="card-title">🏆 Top Observed Converting Sequences</div>
          <table className="data-table">
            <thead>
              <tr><th>Sequence</th><th>Customers</th><th>Converted</th><th>Conv Rate</th><th>Model Prob</th><th>Avg Revenue</th></tr>
            </thead>
            <tbody>
              {bestSeq.slice(0, 15).map((s, i) => (
                <tr key={i}>
                  <td style={{ fontWeight: 500, maxWidth: 300, whiteSpace: 'normal', fontSize: 12 }}>{s.channel_sequence}</td>
                  <td>{s.n_customers}</td>
                  <td>{s.n_converted}</td>
                  <td style={{ fontFamily: 'monospace', fontWeight: 600 }}>
                    {s.observed_conv_rate != null ? (s.observed_conv_rate * 100).toFixed(1) + '%' : '—'}
                  </td>
                  <td style={{ fontFamily: 'monospace' }}>
                    {s.model_conv_prob != null ? (s.model_conv_prob * 100).toFixed(1) + '%' : '—'}
                  </td>
                  <td style={{ fontFamily: 'monospace' }}>
                    ${s.avg_revenue != null ? s.avg_revenue.toFixed(2) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {featChartData.length > 0 && (
        <div className="full-width card" style={{ marginTop: 24 }}>
          <div className="card-title">🔍 Sequence Feature Importance</div>
          <Plot
            data={featChartData}
            layout={{
              paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
              font: { family: 'Inter, sans-serif', color: '#94a3b8' },
              margin: { t: 10, b: 40, l: 150, r: 60 },
              xaxis: { title: 'Relative Importance (%)', gridcolor: 'rgba(255,255,255,0.04)' },
              yaxis: { automargin: true, tickfont: { size: 11 } },
              height: 450,
            }}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      )}

      {recData && (
        <div className="full-width card" style={{ marginTop: 24 }}>
          <div className="card-title">🚀 Next Best Action (Per-Customer Recommendations)</div>
          <table className="data-table">
            <thead>
              <tr><th>Customer ID</th><th>Current Journey</th><th>Recommended Next Channel</th><th>Current Prob</th><th>New Prob</th><th>Lift</th></tr>
            </thead>
            <tbody>
              {recData.slice(0, 10).map((r, i) => (
                <tr key={i}>
                  <td style={{ fontFamily: 'monospace' }}>{r['Customer ID']}</td>
                  <td style={{ fontSize: 12, maxWidth: 200, whiteSpace: 'normal', color: '#94a3b8' }}>{r.current_sequence}</td>
                  <td><span className="tag blue">{r.recommended_next_channel}</span></td>
                  <td style={{ fontFamily: 'monospace' }}>{(r.current_probability * 100).toFixed(2)}%</td>
                  <td style={{ fontFamily: 'monospace', color: 'var(--accent-emerald)' }}>{(r.new_probability * 100).toFixed(2)}%</td>
                  <td style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--accent-emerald)' }}>+{(r.probability_lift * 100).toFixed(2)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="full-width card" style={{ marginTop: 24 }}>
        <div className="card-title">📋 Key Takeaways</div>
        <ul className="insight-list">
          <li className="insight-item">
            <div className="insight-dot blue" />
            <div className="insight-text"><strong>Push channels dominate:</strong> SMS, Email, and MobileApp appear in nearly all top-converting sequences. These should anchor every campaign.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot emerald" />
            <div className="insight-text"><strong>Broadcast → Direct works best:</strong> Sequences starting with TV/Audio and ending with SMS/Email follow the classic funnel and achieve highest model probabilities.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot amber" />
            <div className="insight-text"><strong>Optimal length is 2-5 touches:</strong> Sequences with 2-5 channels strike the best balance between reach and conversion probability.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot purple" />
            <div className="insight-text"><strong>Personalization is key:</strong> Each segment requires a tailored channel mix — Brand Loyalists respond to email nurture while Category Entrants need broadcast awareness.</div>
          </li>
          <li className="insight-item">
            <div className="insight-dot rose" />
            <div className="insight-text"><strong>Act on declining buyers fast:</strong> High-Risk Declining Buyers represent 9.3% of the base with $23 avg predicted revenue — immediate win-back can recover significant value.</div>
          </li>
        </ul>
      </div>
    </div>
  );
}
