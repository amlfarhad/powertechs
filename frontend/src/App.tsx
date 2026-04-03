/**
 * Dynamic PowerTechsOS - Main Application
 * 
 * Exact visual replica of original PowerTechsOS with dynamic data from API.
 */
import { useState } from 'react';
import './index.css';
import { FileText, BarChart3, Zap, BookOpen, Compass, RefreshCw } from 'lucide-react';
import {
  useComputationStatus,
  useTriggerRecompute,
  useEmergingSkillSummary,
} from './api/hooks';
import { useCertifications } from './api/hooks';

// Feature components (will be created/updated)
import ExecutiveBriefing from './features/briefing/ExecutiveBriefing';
import WorkforceForecaster from './features/forecaster/WorkforceForecaster';
import DeepAnalysis from './features/analysis/DeepAnalysis';
import ETDWorkbench from './features/etd/ETDWorkbench';
import Reference from './features/reference/Reference';

type Tab = {
  id: string;
  label: string;
  icon: React.ReactNode;
  section: string;
  desc: string;
};

const tabs: Tab[] = [
  { id: 'briefing', label: 'Executive Briefing', icon: <FileText size={16} />, section: 'Dashboards', desc: 'Key findings' },
  { id: 'forecaster', label: 'Workforce Forecaster', icon: <Compass size={16} />, section: 'Dashboards', desc: 'What do I hire?' },
  { id: 'analysis', label: 'Deep Analysis', icon: <BarChart3 size={16} />, section: 'Research', desc: 'Full datasets' },
  { id: 'etd', label: 'Generate Skills', icon: <Zap size={16} />, section: 'Research', desc: 'AI pipeline' },
  { id: 'reference', label: 'Reference', icon: <BookOpen size={16} />, section: 'Reference', desc: 'Certs & sources' },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('briefing');
  
  // Global data for sidebar stats
  const { data: emergingSkillSummary } = useEmergingSkillSummary();
  const { data: certsData } = useCertifications();
  const { data: status } = useComputationStatus();
  const recomputeMutation = useTriggerRecompute();

  const sections = [...new Set(tabs.map(t => t.section))];
  
  // Calculate stats from API data
  const skillCount = emergingSkillSummary?.total_skills ?? 0;
  const certCount = certsData?.length ?? 0;

  return (
    <div className="app-layout">
      {/* Sidebar */}
      <div className="sidebar">
        <div className="sidebar-logo">Power<span>Techs</span> OS</div>
        {sections.map(section => (
          <div className="sidebar-section" key={section}>
            <div className="sidebar-label">{section}</div>
            {tabs.filter(t => t.section === section).map(tab => (
              <div
                key={tab.id}
                className={`sidebar-item ${activeTab === tab.id ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.icon}
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <span>{tab.label}</span>
                </div>
              </div>
            ))}
          </div>
        ))}

        {/* Sidebar footer */}
        <div style={{ marginTop: 'auto', padding: '16px 24px', borderTop: '1px solid rgba(0,0,0,0.04)' }}>
          <div style={{ fontSize: '0.62rem', color: 'var(--ink-5)', lineHeight: 1.6, textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginBottom: 4 }}>Platform</div>
          <div style={{ fontSize: '0.72rem', color: 'var(--ink-4)', lineHeight: 1.5 }}>
            5 modules · 3 sectors<br />
            {skillCount} emerging skills<br />
            {certCount} certifications
          </div>
          
          {/* Recompute button */}
          <button
            onClick={() => recomputeMutation.mutate()}
            disabled={recomputeMutation.isPending || status?.status === 'running'}
            style={{
              marginTop: 12,
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 12px',
              background: 'transparent',
              border: '1px solid var(--glass-border)',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.72rem',
              color: status?.status === 'running' ? 'var(--teal)' : 'var(--ink-4)',
              cursor: status?.status === 'running' ? 'not-allowed' : 'pointer',
              width: '100%',
              justifyContent: 'center',
              fontFamily: 'var(--sans)',
              fontWeight: 500,
              transition: 'all 0.2s',
            }}
          >
            <RefreshCw 
              size={12} 
              style={{ 
                animation: status?.status === 'running' ? 'spin 1s linear infinite' : 'none' 
              }} 
            />
            {status?.status === 'running' ? 'Computing...' : 'Recompute'}
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="main-content">
        <div style={{ maxWidth: 1200, margin: '0 auto', width: '100%' }}>
          {activeTab === 'briefing' && <ExecutiveBriefing onNavigate={setActiveTab} />}
          {activeTab === 'forecaster' && <WorkforceForecaster onNavigate={setActiveTab} />}
          {activeTab === 'analysis' && <DeepAnalysis />}
          {activeTab === 'etd' && <ETDWorkbench />}
          {activeTab === 'reference' && <Reference />}
        </div>
      </div>
      
      {/* Recomputing overlay */}
      {status?.status === 'running' && (
        <div className="recomputing-overlay">
          <div className="recomputing-spinner" />
          <div>
            <div className="recomputing-text">Recomputing analysis...</div>
            {status.current_step && (
              <div className="recomputing-step">{status.current_step}</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
