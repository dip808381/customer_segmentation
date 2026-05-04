'use client';
import Plot from 'react-plotly.js';

const PROCESSING_STEPS = [
  { step: 'Identity Resolution', desc: 'Crosswalk tables bridge anonymous identifiers (LoyaltyCardID, CookieID) to known CustomerID. Many-to-One joins resolve multiple cards/cookies per customer.', icon: '🔑' },
  { step: 'Transaction Stitching', desc: 'Loyalty Card Data is joined with Store POS via TransactionID+StoreID, enriching each transaction with store-level promotion metadata.', icon: '🧵' },
  { step: 'Campaign Attribution', desc: 'Exposure events (keyed on CookieID) are linked to customers via Cookie↔Customer crosswalk, enabling campaign-level attribution analysis.', icon: '📡' },
  { step: 'Product Enrichment', desc: 'ProductID lookup joins add category, brand, flavour, size, and pricing data to every transaction line.', icon: '🏷️' },
  { step: 'Data Cleaning', desc: 'Handle missing promo values (set to 0), validate Total Amount = (UnitPrice − PromoPerUnit) × Quantity, remove duplicates.', icon: '🧹' },
  { step: 'Temporal Alignment', desc: 'All dates normalized and sorted. Transactions, exposures, and promotions aligned on consistent date ranges (Jan 2025 – Mar 2026).', icon: '📅' },
];

const JOIN_FLOW = [
  { label: 'Loyalty Card', color: '#3b82f6' },
  { label: '→', arrow: true },
  { label: 'Crosswalk LCY↔Cust', color: '#64748b' },
  { label: '→', arrow: true },
  { label: 'Demographics', color: '#8b5cf6' },
  { label: '→', arrow: true },
  { label: 'Crosswalk Cookie↔Cust', color: '#64748b' },
  { label: '→', arrow: true },
  { label: 'Campaign Exposure', color: '#10b981' },
];

export default function DataProcessing() {
  // Sankey diagram for data flow
  const sankeyData = [{
    type: 'sankey',
    orientation: 'h',
    node: {
      pad: 20,
      thickness: 20,
      line: { color: 'rgba(255,255,255,0.1)', width: 1 },
      label: ['Loyalty Cards\n(100K)', 'Crosswalk 1\nLCY↔Cust', 'Customer Hub\n(25K)', 'Crosswalk 2\nCookie↔Cust', 'Campaign Exp.\n(100K)', 'Store POS\n(100K)', 'Products\n(200)', 'Unified Customer\nProfile'],
      color: ['#3b82f6', '#475569', '#8b5cf6', '#475569', '#10b981', '#f59e0b', '#06b6d4', '#f43f5e'],
    },
    link: {
      source: [0, 1, 4, 3, 5, 6, 2],
      target: [1, 2, 3, 2, 2, 2, 7],
      value: [100000, 25000, 100000, 30000, 100000, 200, 25000],
      color: ['rgba(59,130,246,0.15)', 'rgba(71,85,105,0.15)', 'rgba(16,185,129,0.15)', 'rgba(71,85,105,0.15)', 'rgba(245,158,11,0.15)', 'rgba(6,182,212,0.15)', 'rgba(139,92,246,0.15)'],
    },
  }];

  return (
    <div>
      <div className="step-header">
        <div className="step-badge">Step 2</div>
        <h1 className="step-title">Data Processing</h1>
        <p className="step-description">
          Raw datasets are stitched together using crosswalk tables and join keys, resolving anonymous identifiers 
          into a unified customer view. Identity resolution is the foundation of the entire pipeline.
        </p>
      </div>

      <div className="full-width card">
        <div className="card-title">🔀 Data Flow — Identity Resolution Pipeline</div>
        <Plot
          data={sankeyData}
          layout={{
            paper_bgcolor: 'transparent',
            plot_bgcolor: 'transparent',
            font: { family: 'Inter, sans-serif', color: '#94a3b8', size: 12 },
            margin: { t: 20, b: 20, l: 20, r: 20 },
            height: 380,
          }}
          config={{ displayModeBar: false, responsive: true }}
          style={{ width: '100%' }}
        />
      </div>

      <h3 className="section-title">Processing Steps</h3>
      <div className="grid-2">
        {PROCESSING_STEPS.map((s, i) => (
          <div className="card" key={i}>
            <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
              <div style={{ fontSize: 24, flexShrink: 0, marginTop: 2 }}>{s.icon}</div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 6 }}>{s.step}</div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>{s.desc}</div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="full-width card">
        <div className="card-title">📐 Join Architecture</div>
        <div className="pipeline-flow" style={{ justifyContent: 'center', padding: '16px 0' }}>
          {JOIN_FLOW.map((item, i) =>
            item.arrow ? (
              <span className="pipeline-arrow" key={i}>→</span>
            ) : (
              <div className="pipeline-node" key={i} style={{ borderLeft: `3px solid ${item.color}` }}>
                {item.label}
              </div>
            )
          )}
        </div>
        <div style={{ textAlign: 'center', fontSize: 13, color: 'var(--text-muted)', marginTop: 8 }}>
          Final unified table: <strong style={{ color: 'var(--text-primary)' }}>CustomerID</strong> as primary key with 
          transaction, demographic, campaign, and product attributes merged.
        </div>
      </div>
    </div>
  );
}
