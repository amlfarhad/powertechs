/**
 * Reference - Dynamic PowerTechsOS
 * 
 * Reference data views: Certifications, Workforce Transitions, Data Sources.
 * All data fetched from API.
 */
import { useState } from 'react';
import { BookOpen, FileText, Database, ExternalLink, Clock, DollarSign, Award, ArrowRight } from 'lucide-react';
import { useCertifications, useTransitions, useOccupations, useIndustries, useTechTrends } from '../../api/hooks';
import { SECTORS } from '../../config';

type RefView = 'certs' | 'transitions' | 'sources';

const REF_VIEWS: { id: RefView; label: string; icon: React.ReactNode }[] = [
  { id: 'certs', label: 'Certifications', icon: <BookOpen size={14} /> },
  { id: 'transitions', label: 'Workforce Transitions', icon: <FileText size={14} /> },
  { id: 'sources', label: 'Data Sources', icon: <Database size={14} /> },
];

// ─── CERTIFICATIONS VIEW ───

function CertificationDatabase() {
  const [selectedSector, setSelectedSector] = useState<string>('');
  const { data: certifications, isLoading } = useCertifications(selectedSector || undefined);

  const certs = certifications ?? [];
  const sectors = ['All Sectors', ...SECTORS];

  if (isLoading) {
    return (
      <div style={{ padding: 40, textAlign: 'center' }}>
        <div className="loading-spinner" style={{ margin: '0 auto 16px', width: 24, height: 24, border: '2px solid var(--glass-border)', borderTopColor: 'var(--teal)', borderRadius: '50%', animation: 'spin 1s linear infinite' }} />
        <p style={{ fontSize: '0.85rem', color: 'var(--ink-4)' }}>Loading certifications...</p>
      </div>
    );
  }

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.4rem', marginBottom: 8 }}>Certification Database</h2>
        <p style={{ fontSize: '0.88rem', color: 'var(--ink-4)', lineHeight: 1.6, marginBottom: 20 }}>
          Industry certifications and credentials mapped to workforce sectors. {certs.length} certifications available.
        </p>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {sectors.map(sector => (
            <button
              key={sector}
              onClick={() => setSelectedSector(sector === 'All Sectors' ? '' : sector.toLowerCase())}
              style={{
                padding: '8px 16px',
                borderRadius: 100,
                fontSize: '0.78rem',
                fontWeight: 600,
                cursor: 'pointer',
                border: (selectedSector === '' && sector === 'All Sectors') || selectedSector === sector.toLowerCase()
                  ? '1px solid rgba(26,107,90,0.25)'
                  : '1px solid var(--glass-border)',
                background: (selectedSector === '' && sector === 'All Sectors') || selectedSector === sector.toLowerCase()
                  ? 'var(--teal-soft)'
                  : 'transparent',
                color: (selectedSector === '' && sector === 'All Sectors') || selectedSector === sector.toLowerCase()
                  ? 'var(--teal)'
                  : 'var(--ink-4)',
                fontFamily: 'var(--sans)',
                transition: 'all 0.2s',
              }}
            >
              {sector}
            </button>
          ))}
        </div>
      </div>

      {certs.length === 0 ? (
        <div className="glass-static" style={{ padding: 40, textAlign: 'center' }}>
          <Award size={32} style={{ color: 'var(--ink-5)', marginBottom: 12 }} />
          <p style={{ fontSize: '0.9rem', color: 'var(--ink-4)' }}>No certifications found for this sector.</p>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 16 }}>
          {certs.map(cert => (
            <div key={cert.id} className="glass-static" style={{ padding: 20 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
                <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.98rem', lineHeight: 1.3, flex: 1 }}>{cert.name}</h4>
                {cert.url && (
                  <a href={cert.url} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--teal)', marginLeft: 8 }}>
                    <ExternalLink size={14} />
                  </a>
                )}
              </div>
              
              {cert.provider && (
                <p style={{ fontSize: '0.78rem', color: 'var(--ink-4)', marginBottom: 8 }}>
                  Provider: {cert.provider}
                </p>
              )}

              {cert.description && (
                <p style={{ fontSize: '0.8rem', color: 'var(--ink-3)', lineHeight: 1.55, marginBottom: 12 }}>
                  {cert.description}
                </p>
              )}
              
              <div style={{ display: 'flex', gap: 16, fontSize: '0.75rem', color: 'var(--ink-4)', marginBottom: 12 }}>
                {(cert.duration_label || cert.duration_hours) && (
                  <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                    <Clock size={12} /> {cert.duration_label ?? `${cert.duration_hours}h`}
                  </span>
                )}
                {(cert.cost_label || cert.cost_estimate !== null) && (
                  <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                    <DollarSign size={12} /> {cert.cost_label ?? `$${cert.cost_estimate?.toLocaleString()}`}
                  </span>
                )}
              </div>

              {cert.fast_track && (
                <div style={{ marginBottom: 12 }}>
                  <span style={{ padding: '4px 10px', background: 'rgba(0,0,0,0.04)', color: 'var(--ink-3)', fontSize: '0.68rem', borderRadius: 100, fontWeight: 600, letterSpacing: '0.4px', textTransform: 'uppercase' }}>
                    {cert.fast_track}
                  </span>
                </div>
              )}
              
              {cert.skills_covered && cert.skills_covered.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {cert.skills_covered.slice(0, 4).map((skill, i) => (
                    <span key={i} style={{ padding: '4px 10px', background: 'var(--teal-soft)', color: 'var(--teal)', fontSize: '0.7rem', borderRadius: 100, fontWeight: 500 }}>
                      {skill}
                    </span>
                  ))}
                  {cert.skills_covered.length > 4 && (
                    <span style={{ padding: '4px 10px', background: 'rgba(0,0,0,0.04)', color: 'var(--ink-4)', fontSize: '0.7rem', borderRadius: 100 }}>
                      +{cert.skills_covered.length - 4} more
                    </span>
                  )}
                </div>
              )}
              
              <div style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--glass-border)' }}>
                <span style={{ padding: '4px 10px', background: cert.sector === 'construction' ? 'var(--teal-soft)' : cert.sector === 'energy' ? 'var(--gold-soft)' : 'var(--purple-soft)', color: cert.sector === 'construction' ? 'var(--teal)' : cert.sector === 'energy' ? 'var(--gold)' : 'var(--indigo)', fontSize: '0.68rem', borderRadius: 100, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                  {cert.sector}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── WORKFORCE TRANSITIONS VIEW ───

function WorkforceTransitions() {
  const [selectedArchetype, setSelectedArchetype] = useState<string>('');
  const { data: transitions, isLoading } = useTransitions(selectedArchetype || undefined);

  const transitionList = transitions ?? [];
  
  // Get unique archetypes
  const archetypes = [...new Set(transitionList.map(t => t.archetype))].filter(Boolean);

  if (isLoading) {
    return (
      <div style={{ padding: 40, textAlign: 'center' }}>
        <div className="loading-spinner" style={{ margin: '0 auto 16px', width: 24, height: 24, border: '2px solid var(--glass-border)', borderTopColor: 'var(--teal)', borderRadius: '50%', animation: 'spin 1s linear infinite' }} />
        <p style={{ fontSize: '0.85rem', color: 'var(--ink-4)' }}>Loading transitions...</p>
      </div>
    );
  }

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.4rem', marginBottom: 8 }}>Workforce Transitions</h2>
        <p style={{ fontSize: '0.88rem', color: 'var(--ink-4)', lineHeight: 1.6, marginBottom: 20 }}>
          Career transition pathways showing skills to learn, skills to unlearn, time investment, and cost estimates. {transitionList.length} transitions mapped.
        </p>

        {archetypes.length > 0 && (
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              onClick={() => setSelectedArchetype('')}
              style={{
                padding: '8px 16px',
                borderRadius: 100,
                fontSize: '0.78rem',
                fontWeight: 600,
                cursor: 'pointer',
                border: selectedArchetype === '' ? '1px solid rgba(26,107,90,0.25)' : '1px solid var(--glass-border)',
                background: selectedArchetype === '' ? 'var(--teal-soft)' : 'transparent',
                color: selectedArchetype === '' ? 'var(--teal)' : 'var(--ink-4)',
                fontFamily: 'var(--sans)',
              }}
            >
              All Archetypes
            </button>
            {archetypes.map(archetype => (
              <button
                key={archetype}
                onClick={() => setSelectedArchetype(archetype)}
                style={{
                  padding: '8px 16px',
                  borderRadius: 100,
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  border: selectedArchetype === archetype ? '1px solid rgba(26,107,90,0.25)' : '1px solid var(--glass-border)',
                  background: selectedArchetype === archetype ? 'var(--teal-soft)' : 'transparent',
                  color: selectedArchetype === archetype ? 'var(--teal)' : 'var(--ink-4)',
                  fontFamily: 'var(--sans)',
                }}
              >
                {archetype}
              </button>
            ))}
          </div>
        )}
      </div>

      {transitionList.length === 0 ? (
        <div className="glass-static" style={{ padding: 40, textAlign: 'center' }}>
          <FileText size={32} style={{ color: 'var(--ink-5)', marginBottom: 12 }} />
          <p style={{ fontSize: '0.9rem', color: 'var(--ink-4)' }}>No transitions found.</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {transitionList.map(transition => (
            <div key={transition.id} className="glass-static" style={{ padding: 24 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                <div style={{ flex: 1 }}>
                  <span style={{ fontSize: '0.72rem', color: 'var(--teal)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '1px' }}>{transition.archetype}</span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 8 }}>
                    <div>
                      <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)' }}>{transition.from_soc_code}</p>
                      <p style={{ fontFamily: 'var(--serif)', fontSize: '1rem' }}>{transition.from_title}</p>
                    </div>
                    <ArrowRight size={20} style={{ color: 'var(--teal)' }} />
                    <div>
                      <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)' }}>{transition.to_soc_code}</p>
                      <p style={{ fontFamily: 'var(--serif)', fontSize: '1rem' }}>{transition.to_title}</p>
                    </div>
                  </div>
                </div>
                
                <div style={{ display: 'flex', gap: 16, fontSize: '0.82rem' }}>
                  {transition.fit_pct && (
                    <div style={{ textAlign: 'center' }}>
                      <p style={{ color: 'var(--ink-5)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Fit</p>
                      <p style={{ fontWeight: 600, color: 'var(--ink-2)' }}>{transition.fit_pct}%</p>
                    </div>
                  )}
                  {transition.time_months && (
                    <div style={{ textAlign: 'center' }}>
                      <p style={{ color: 'var(--ink-5)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Duration</p>
                      <p style={{ fontWeight: 600, color: 'var(--ink-2)' }}>{transition.timeline_label ?? `${transition.time_months} mo`}</p>
                    </div>
                  )}
                  {(transition.cost_label || transition.cost_estimate !== null) && (
                    <div style={{ textAlign: 'center' }}>
                      <p style={{ color: 'var(--ink-5)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Cost</p>
                      <p style={{ fontWeight: 600, color: 'var(--ink-2)' }}>{transition.cost_label ?? `$${transition.cost_estimate?.toLocaleString()}`}</p>
                    </div>
                  )}
                  {transition.certs_needed !== null && transition.certs_needed !== undefined && (
                    <div style={{ textAlign: 'center' }}>
                      <p style={{ color: 'var(--ink-5)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Certs</p>
                      <p style={{ fontWeight: 600, color: 'var(--ink-2)' }}>{transition.certs_needed}</p>
                    </div>
                  )}
                  {transition.difficulty && (
                    <div style={{ textAlign: 'center' }}>
                      <p style={{ color: 'var(--ink-5)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Difficulty</p>
                      <p style={{ fontWeight: 600, color: transition.difficulty === 'High' ? 'var(--red)' : transition.difficulty === 'Medium' ? 'var(--gold)' : 'var(--green)' }}>{transition.difficulty}</p>
                    </div>
                  )}
                </div>
              </div>

              {(transition.fast_track || (transition.certs_required && transition.certs_required.length > 0) || (transition.certs_held && transition.certs_held.length > 0)) && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 16 }}>
                  {transition.fast_track && (
                    <span style={{ padding: '4px 10px', background: 'var(--teal-soft)', color: 'var(--teal)', fontSize: '0.68rem', borderRadius: 100, fontWeight: 600, letterSpacing: '0.4px' }}>
                      {transition.fast_track}
                    </span>
                  )}
                  {(transition.certs_required ?? []).map((cert, i) => (
                    <span key={`req-${i}`} style={{ padding: '4px 10px', background: 'rgba(58,110,165,0.1)', color: 'var(--indigo)', fontSize: '0.68rem', borderRadius: 100, fontWeight: 500 }}>
                      Need: {cert}
                    </span>
                  ))}
                  {(transition.certs_held ?? []).map((cert, i) => (
                    <span key={`held-${i}`} style={{ padding: '4px 10px', background: 'rgba(0,0,0,0.04)', color: 'var(--ink-3)', fontSize: '0.68rem', borderRadius: 100, fontWeight: 500 }}>
                      Held: {cert}
                    </span>
                  ))}
                </div>
              )}
              
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
                {transition.skills_to_learn && transition.skills_to_learn.length > 0 && (
                  <div>
                    <p style={{ fontSize: '0.72rem', color: 'var(--green)', fontWeight: 600, marginBottom: 8, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Skills to Learn</p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {transition.skills_to_learn.map((skill, i) => (
                        <span key={i} style={{ padding: '4px 10px', background: 'rgba(42,124,95,0.1)', color: 'var(--green)', fontSize: '0.72rem', borderRadius: 100 }}>
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                
                {transition.skills_to_unlearn && transition.skills_to_unlearn.length > 0 && (
                  <div>
                    <p style={{ fontSize: '0.72rem', color: 'var(--red)', fontWeight: 600, marginBottom: 8, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Skills to Unlearn</p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {transition.skills_to_unlearn.map((skill, i) => (
                        <span key={i} style={{ padding: '4px 10px', background: 'rgba(161,64,52,0.1)', color: 'var(--red)', fontSize: '0.72rem', borderRadius: 100 }}>
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── DATA SOURCES VIEW ───

function DataSources() {
  const { data: occupations } = useOccupations();
  const { data: industries } = useIndustries();
  const { data: techTrends } = useTechTrends();
  const { data: certifications } = useCertifications();
  const { data: transitions } = useTransitions();

  const dataSources = [
    {
      name: 'O*NET Database',
      description: 'Occupational Information Network - comprehensive database of worker attributes and job characteristics.',
      url: 'https://www.onetonline.org/',
      coverage: `${occupations?.length ?? 0} occupations`,
      updateFrequency: 'Annual',
      color: 'var(--teal)',
    },
    {
      name: 'California BLS',
      description: 'Bureau of Labor Statistics employment projections for California 2019-2029.',
      url: 'https://www.bls.gov/',
      coverage: `${industries?.length ?? 0} industries`,
      updateFrequency: 'Biennial',
      color: 'var(--indigo)',
    },
    {
      name: 'France DARES',
      description: 'Direction de l\'Animation de la Recherche, des Études et des Statistiques - French labor market baseline.',
      url: 'https://dares.travail-emploi.gouv.fr/',
      coverage: '3 macro sectors',
      updateFrequency: 'Annual',
      color: 'var(--gold)',
    },
    {
      name: 'Technology Trend Analysis',
      description: 'Curated list of emerging technology trends affecting workforce skills.',
      url: null,
      coverage: `${techTrends?.length ?? 0} technology trends`,
      updateFrequency: 'Quarterly',
      color: 'var(--purple)',
    },
    {
      name: 'Certification Catalog',
      description: 'Industry certifications and credentials from issuing bodies.',
      url: null,
      coverage: `${certifications?.length ?? 0} certifications`,
      updateFrequency: 'Monthly',
      color: 'var(--green)',
    },
    {
      name: 'Transition Pathways',
      description: 'Career transition mappings with skill gap analysis.',
      url: null,
      coverage: `${transitions?.length ?? 0} pathways`,
      updateFrequency: 'Quarterly',
      color: 'var(--orange)',
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.4rem', marginBottom: 8 }}>Data Sources</h2>
        <p style={{ fontSize: '0.88rem', color: 'var(--ink-4)', lineHeight: 1.6 }}>
          Primary data sources powering the PowerTechs OS workforce intelligence platform.
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(340px, 1fr))', gap: 16 }}>
        {dataSources.map((source, i) => (
          <div key={i} className="glass-static" style={{ padding: 24 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 8, height: 8, borderRadius: '50%', background: source.color }} />
                <h4 style={{ fontFamily: 'var(--serif)', fontSize: '1.02rem' }}>{source.name}</h4>
              </div>
              {source.url && (
                <a href={source.url} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--teal)' }}>
                  <ExternalLink size={14} />
                </a>
              )}
            </div>
            
            <p style={{ fontSize: '0.85rem', color: 'var(--ink-4)', lineHeight: 1.6, marginBottom: 16 }}>
              {source.description}
            </p>
            
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingTop: 12, borderTop: '1px solid var(--glass-border)', fontSize: '0.78rem' }}>
              <span style={{ color: 'var(--ink-3)' }}>
                <strong style={{ color: 'var(--ink-2)' }}>{source.coverage}</strong>
              </span>
              <span style={{ color: 'var(--ink-5)' }}>
                Updated: {source.updateFrequency}
              </span>
            </div>
          </div>
        ))}
      </div>

      <div style={{ marginTop: 32, padding: 20, background: 'rgba(0,0,0,0.02)', borderRadius: 'var(--radius)', border: '1px solid var(--glass-border)' }}>
        <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 8 }}>Methodology Notes</h4>
        <p style={{ fontSize: '0.82rem', color: 'var(--ink-4)', lineHeight: 1.7 }}>
          <strong>Direction Consistency Index (DCI):</strong> Measures alignment between California and France skill growth signals. Higher values indicate structural (non-policy) growth patterns.<br /><br />
          <strong>Policy Caveat Flags:</strong> Skills are classified as Robust Growth, Policy-Sensitive Growth, Policy-Sensitive Decline, or Robust Decline based on CA-France signal comparison.<br /><br />
          <strong>Macro Decomposition:</strong> Separates employment changes into Scale Effect (overall sector growth) and Mix Effect (compositional shift within sector).<br /><br />
          <strong>ETD Pipeline:</strong> Emerging Skill Detection uses GPT-4o-mini for generation and GPT-4o for O*NET validation.
        </p>
      </div>
    </div>
  );
}

// ─── MAIN COMPONENT ───

export default function Reference() {
  const [view, setView] = useState<RefView>('certs');

  return (
    <div className="fade-in">
      <div style={{ marginBottom: 32 }}>
        <div style={{ fontSize: '0.72rem', color: 'var(--teal)', textTransform: 'uppercase', letterSpacing: '1.5px', fontWeight: 600, marginBottom: 12 }}>Reference Materials</div>
        <h1 style={{ fontFamily: 'var(--serif)', fontSize: 'clamp(1.8rem, 3vw, 2.4rem)', fontWeight: 400, marginBottom: 12 }}>Reference</h1>
        <p style={{ fontSize: '0.92rem', color: 'var(--ink-3)', lineHeight: 1.7, maxWidth: 700 }}>
          Explore certifications, workforce transition pathways, and data sources powering the platform.
        </p>
      </div>

      {/* Sub-navigation pills */}
      <div style={{ marginBottom: 28, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {REF_VIEWS.map((rv) => (
          <button
            key={rv.id}
            onClick={() => setView(rv.id)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 7,
              padding: '9px 18px',
              borderRadius: 100,
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              border: view === rv.id
                ? '1px solid rgba(26,107,90,0.25)'
                : '1px solid var(--glass-border)',
              background: view === rv.id ? 'var(--teal-soft)' : 'transparent',
              color: view === rv.id ? 'var(--teal)' : 'var(--ink-4)',
              fontFamily: 'var(--sans)',
              transition: 'all 0.2s',
            }}
          >
            {rv.icon}
            {rv.label}
          </button>
        ))}
      </div>

      {view === 'certs' && <CertificationDatabase />}
      {view === 'transitions' && <WorkforceTransitions />}
      {view === 'sources' && <DataSources />}
    </div>
  );
}
