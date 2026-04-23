'use client';

import { useState } from 'react';
import dynamic from 'next/dynamic';

const DataOverview = dynamic(() => import('./components/DataOverview'), { ssr: false });
const DataProcessing = dynamic(() => import('./components/DataProcessing'), { ssr: false });
const FeatureEngineering = dynamic(() => import('./components/FeatureEngineering'), { ssr: false });
const AnalysisModelLogic = dynamic(() => import('./components/AnalysisModelLogic'), { ssr: false });
const ResultsInsights = dynamic(() => import('./components/ResultsInsights'), { ssr: false });
const CustomerSegmentation = dynamic(() => import('./components/CustomerSegmentation'), { ssr: false });
const CustomerJourney = dynamic(() => import('./components/CustomerJourney'), { ssr: false });
const NextBestAction = dynamic(() => import('./components/NextBestAction'), { ssr: false });

const STEPS = [
  { id: 1, label: 'Data Overview', icon: '📊' },
  { id: 2, label: 'Data Processing', icon: '⚙️' },
  { id: 3, label: 'Feature Engineering', icon: '🔧' },
  { id: 4, label: 'Analysis / Model Logic', icon: '🧠' },
  { id: 5, label: 'Results & Insights', icon: '💡' },
  { id: 6, label: 'Customer Segmentation', icon: '👥' },
  { id: 7, label: 'Customer Journey', icon: '🗺️' },
  { id: 8, label: 'Next Best Action', icon: '🎯' },
];

const COMPONENTS = {
  1: DataOverview,
  2: DataProcessing,
  3: FeatureEngineering,
  4: AnalysisModelLogic,
  5: ResultsInsights,
  6: CustomerSegmentation,
  7: CustomerJourney,
  8: NextBestAction,
};

export default function Home() {
  const [activeStep, setActiveStep] = useState(1);
  const ActiveComponent = COMPONENTS[activeStep];

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="sidebar-logo">Analytics Pipeline</div>
          <div className="sidebar-title">Customer Segmentation Intelligence</div>
        </div>
        <nav className="sidebar-nav">
          {STEPS.map((step) => (
            <div
              key={step.id}
              className={`nav-item ${activeStep === step.id ? 'active' : ''}`}
              onClick={() => setActiveStep(step.id)}
            >
              <div className="nav-step-num">{step.id}</div>
              <span className="nav-label">{step.label}</span>
            </div>
          ))}
        </nav>
      </aside>
      <main className="main-content">
        <ActiveComponent />
      </main>
    </div>
  );
}
