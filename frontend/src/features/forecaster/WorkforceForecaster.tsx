/**
 * Workforce Forecaster - Dynamic version
 * 
 * Fetches data from API instead of static imports.
 * Exact visual replica of original with dynamic data.
 */
import { useState, useMemo } from 'react';
import { Building2, Zap, Truck, TrendingUp, TrendingDown, Shield, AlertTriangle, BookOpen, ChevronRight, Loader2 } from 'lucide-react';
import { usePolicyCaveat, useDCI, useCertifications, useTransitions, useTasks } from '../../api/hooks';
import { toApiSector, toDisplaySector, type Sector } from '../../config';

const SECTOR_ICONS: Record<Sector, React.ReactNode> = {
  Construction: <Building2 size={24} />,
  Energy: <Zap size={24} />,
  Transportation: <Truck size={24} />,
};

const SECTOR_COLORS: Record<Sector, string> = {
  Construction: 'var(--teal)',
  Energy: 'var(--gold)',
  Transportation: 'var(--indigo)',
};

// Sub-sector counts (static for now, could be fetched from API)
const SECTOR_SUBSECTOR_COUNTS: Record<Sector, number> = {
  Construction: 5,
  Energy: 4,
  Transportation: 3,
};

interface Props {
  onNavigate: (tab: string) => void;
}

export default function WorkforceForecaster({ onNavigate }: Props) {
  const [sector, setSector] = useState<Sector | null>(null);
  const apiSector = toApiSector(sector);
  
  // Fetch DCI for all sectors (used in selector and detail view)
  const { data: dciData, isLoading: dciLoading } = useDCI();
  
  // Fetch policy caveat for selected sector
  const { data: caveatData, isLoading: caveatLoading } = usePolicyCaveat(apiSector);
  
  // Fetch certifications for selected sector
  const { data: certsData, isLoading: certsLoading } = useCertifications(apiSector);
  
  // Fetch transitions
  const { data: transitionsData, isLoading: transitionsLoading } = useTransitions();
  
  // Fetch tasks for supporting statement counts
  const { data: tasksData, isLoading: tasksLoading } = useTasks(apiSector, 1, 200);

  // Get DCI for current sector
  const consistency = useMemo(() => {
    if (!sector || !dciData?.sectors) return null;
    return dciData.sectors.find(r => toDisplaySector(r.sector) === sector);
  }, [sector, dciData]);

  // Generate sector taglines from DCI data
  const getSectorTagline = (s: Sector): string => {
    const dci = dciData?.sectors?.find(r => toDisplaySector(r.sector) === s);
    if (!dci) return 'Loading direction consistency...';
    
    const pct = dci.dci.toFixed(2);
    if (dci.dci > 70) {
      return `${pct}% direction consistency. CA and France agree on nearly every skill signal.`;
    } else if (dci.dci > 30) {
      return `${pct}% direction consistency. Digital skills growing, physical handling declining.`;
    } else {
      return `${pct}% direction consistency. CA and France disagree on most skill directions.`;
    }
  };

  // Transform API data to match original component's expectations
  const skills = useMemo(() => {
    if (!caveatData?.skills) return [];
    return [...caveatData.skills].sort((a, b) => b.ca_growth_pct - a.ca_growth_pct);
  }, [caveatData]);

  // Skills by flag category
  const growingSkills = useMemo(() => {
    const robust = skills.filter(s => s.caveat_flag === 'Robust Growth');
    if (robust.length > 0) return robust;
    // Fallback: show top 3 policy-sensitive if no robust growth exists
    return skills.filter(s => s.caveat_flag === 'Policy-Sensitive Growth').slice(0, 3);
  }, [skills]);

  const policySensitiveSkills = useMemo(() => 
    skills.filter(s => s.caveat_flag === 'Policy-Sensitive Growth'), 
  [skills]);

  const decliningSkills = useMemo(() => 
    skills.filter(s => s.caveat_flag === 'Robust Decline' || s.caveat_flag === 'Policy-Sensitive Decline'), 
  [skills]);

  // Get certifications for sector
  const certs = useMemo(() => {
    if (!certsData) return [];
    const normalizedSector = toApiSector(sector);
    return certsData.filter(c => {
      const certSector = toApiSector(c.sector);
      return certSector === normalizedSector || certSector === 'all';
    });
  }, [certsData, sector]);

  // Count clustered skills for this sector
  const emergingSkillsTotal = skills.length;
  const nearTermTasks = useMemo(() => 
    tasksData?.tasks?.filter(t => t.time_horizon === 'near').length ?? 0, 
  [tasksData]);
  const midTermTasks = useMemo(() => 
    tasksData?.tasks?.filter(t => t.time_horizon === 'mid').length ?? 0, 
  [tasksData]);
  const longTermTasks = useMemo(() => 
    tasksData?.tasks?.filter(t => t.time_horizon === 'far').length ?? 0, 
  [tasksData]);

  // Get transitions involving this sector
  const transitions = useMemo(() => {
    if (!transitionsData || !sector) return [];
    return transitionsData.filter(t => {
      const toLower = t.to_title.toLowerCase();
      if (sector === 'Construction') {
        return toLower.includes('construction') || toLower.includes('electrician') || 
               toLower.includes('welder') || toLower.includes('plumber') || toLower.includes('equipment');
      }
      if (sector === 'Energy') {
        return toLower.includes('wind') || toLower.includes('solar') || 
               toLower.includes('power') || toLower.includes('pipeline');
      }
      return toLower.includes('truck') || toLower.includes('driver');
    });
  }, [transitionsData, sector]);

  // Loading state
  const isLoading = dciLoading || (sector && (caveatLoading || certsLoading || transitionsLoading || tasksLoading));

  // Step 1: Pick sector
  if (!sector) {
    return (
      <div className="fade-in" style={{ paddingBottom: 40, minHeight: '80vh', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        <div className="page-header">
          <div className="page-eyebrow">Workforce Forecaster</div>
          <h1 className="page-title">What Industry Are You Hiring For?</h1>
          <p className="page-desc">Select your sector. We will show you which skills to prioritize, which certifications to require, and where emerging roles have no credential coverage yet.</p>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 16, marginBottom: 24, padding: '0 20px' }}>
          {(['Construction', 'Energy', 'Transportation'] as Sector[]).map((s) => (
            <div
              key={s}
              className="glass"
              onClick={() => setSector(s)}
              style={{ padding: '24px 32px', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 24, transition: 'transform 0.2s ease', border: '1px solid rgba(0,0,0,0.05)' }}
              onMouseEnter={(e) => e.currentTarget.style.transform = 'translateY(-2px)'}
              onMouseLeave={(e) => e.currentTarget.style.transform = 'translateY(0)'}
            >
              <div style={{ color: SECTOR_COLORS[s], display: 'flex', alignItems: 'center', justifyContent: 'center', width: 48, height: 48, borderRadius: '50%', background: 'var(--surface)', border: '1px solid var(--glass-border)' }}>
                {SECTOR_ICONS[s]}
              </div>
              <div style={{ flex: 1 }}>
                <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.4rem', marginBottom: 4 }}>{s}</h3>
                <p style={{ fontSize: '0.85rem', color: 'var(--ink-4)', lineHeight: 1.4 }}>
                  {dciLoading ? (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                      <Loader2 size={12} style={{ animation: 'spin 1s linear infinite' }} />
                      Loading...
                    </span>
                  ) : getSectorTagline(s)}
                </p>
              </div>
              <div style={{ fontSize: '0.75rem', color: SECTOR_COLORS[s], fontWeight: 600, padding: '6px 12px', background: 'var(--surface)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)', whiteSpace: 'nowrap' }}>
                {SECTOR_SUBSECTOR_COUNTS[s]} sub-sectors
              </div>
              <ChevronRight size={20} style={{ color: 'var(--ink-5)', marginLeft: 8 }} />
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Step 2: Sector selected, show hiring brief
  return (
    <div className="fade-in" style={{ paddingBottom: 40 }}>
      {/* Stale data banner */}
      {caveatData?.is_stale && (
        <div className="stale-banner">
          <AlertTriangle size={16} className="stale-banner-icon" />
          <span className="stale-banner-text">Data is being recomputed. Showing cached results.</span>
          <span className="stale-banner-time">Last computed: {new Date(caveatData.computed_at).toLocaleString()}</span>
        </div>
      )}

      {/* Back + header */}
      <div style={{ marginBottom: 28 }}>
        <button
          onClick={() => setSector(null)}
          style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: '0.78rem', color: 'var(--ink-4)', fontFamily: 'var(--sans)', marginBottom: 12, display: 'inline-flex', alignItems: 'center', gap: 6, padding: 0 }}
        >
          &#8592; Back to all sectors
        </button>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <div style={{ color: SECTOR_COLORS[sector], display: 'flex' }}>{SECTOR_ICONS[sector]}</div>
          <div>
            <h1 style={{ fontFamily: 'var(--serif)', fontSize: '2rem', letterSpacing: '-0.5px' }}>Hiring Brief: {sector}</h1>
            <p style={{ fontSize: '0.85rem', color: 'var(--ink-4)', marginTop: 4 }}>{getSectorTagline(sector)}</p>
          </div>
        </div>
      </div>

      {isLoading ? (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 60 }}>
          <Loader2 size={24} style={{ animation: 'spin 1s linear infinite', color: 'var(--teal)' }} />
          <span style={{ marginLeft: 12, color: 'var(--ink-4)' }}>Loading sector data...</span>
        </div>
      ) : (
        <>
          {/* ─── SECTION 1: HIRE FOR THESE SKILLS ─── */}
          <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)', marginBottom: 24 }}>
            <div style={{ padding: '18px 22px 10px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <TrendingUp size={16} style={{ color: 'var(--teal)' }} />
                <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem' }}>Skills Forecasted to Grow</h3>
              </div>
              <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginTop: 4 }}>
                These skills are forecasted to grow in California. Prioritize candidates with these competencies. Note: some growth may be policy-sensitive.
              </p>
            </div>
            {growingSkills.length > 0 ? (
              <table className="glass-table">
                <thead>
                  <tr>
                    <th>Skill to Hire For</th>
                    <th>CA Growth</th>
                    <th>France Confirms</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {growingSkills.slice(0, 5).map((s, i) => (
                    <tr key={i}>
                      <td style={{ fontWeight: 600 }}>{s.skill_name}</td>
                      <td style={{ color: 'var(--teal)', fontWeight: 600 }}>+{s.ca_growth_pct.toFixed(1)}%</td>
                      <td style={{ color: (s.fr_contribution_pct ?? 0) >= 0 ? 'var(--teal)' : 'var(--red)' }}>
                        {(s.fr_contribution_pct ?? 0) > 0 ? '+' : ''}{(s.fr_contribution_pct ?? 0).toFixed(1)}%
                      </td>
                      <td>
                        <span className={`badge ${s.caveat_flag === 'Robust Growth' ? 'badge-green' : 'badge-gold'}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                          {s.caveat_flag === 'Robust Growth' ? <TrendingUp size={11} /> : <AlertTriangle size={11} />} {s.caveat_flag}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div style={{ padding: 24, textAlign: 'center', color: 'var(--ink-4)' }}>
                No skill growth data available for this sector.
              </div>
            )}
          </div>

          {/* ─── SECTION 2: CERTIFICATIONS TO REQUIRE ─── */}
          <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)', marginBottom: 24 }}>
            <div style={{ padding: '18px 22px 10px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <BookOpen size={16} style={{ color: 'var(--ink-2)' }} />
                <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem' }}>Certifications to Look For</h3>
              </div>
              <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginTop: 4 }}>
                Existing credentials for {sector} roles. {certs.length} available, but none cover the {emergingSkillsTotal} clustered emerging skills identified below.
              </p>
            </div>
            {certs.length > 0 ? (
              <table className="glass-table">
                <thead>
                  <tr>
                    <th>Certification</th>
                    <th>Provider</th>
                    <th>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {certs.slice(0, 3).map((c, i) => (
                    <tr key={i}>
                      <td style={{ fontWeight: 600 }}>{c.name}</td>
                      <td style={{ color: 'var(--ink-3)' }}>{c.provider || 'Various'}</td>
                      <td style={{ color: 'var(--ink-3)' }}>{c.duration_label || (c.duration_hours ? `${c.duration_hours} hrs` : 'Varies')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div style={{ padding: 24, textAlign: 'center', color: 'var(--ink-4)' }}>
                No certifications loaded for this sector.
              </div>
            )}
            {certs.length > 3 && (
              <div style={{ padding: '12px 22px', fontSize: '0.78rem', color: 'var(--ink-5)', borderTop: '1px solid rgba(0,0,0,0.04)' }}>
                + {certs.length - 3} more. <button onClick={() => onNavigate('reference')} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--teal)', fontWeight: 600, fontFamily: 'var(--sans)', fontSize: '0.78rem', padding: 0 }}>See full database</button>
              </div>
            )}
          </div>

          {/* ─── SECTION 3: POLICY-SENSITIVE WATCH LIST ─── */}
          {policySensitiveSkills.length > 0 && (
            <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)', marginBottom: 24 }}>
              <div style={{ padding: '18px 22px 10px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Shield size={16} style={{ color: 'var(--gold)' }} />
                  <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem' }}>Policy-Sensitive: Hire with Caution</h3>
                </div>
                <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginTop: 4 }}>
                  These skills are growing in CA but declining in France. Growth depends on local policy, not structural demand. If regulations shift, demand may reverse.
                </p>
              </div>
              <table className="glass-table">
                <thead>
                  <tr>
                    <th>Skill</th>
                    <th>CA Growth</th>
                    <th>France Direction</th>
                    <th>Risk</th>
                  </tr>
                </thead>
                <tbody>
                  {policySensitiveSkills.slice(0, 3).map((s, i) => (
                    <tr key={i}>
                      <td>{s.skill_name}</td>
                      <td style={{ color: 'var(--gold)', fontWeight: 600 }}>+{s.ca_growth_pct.toFixed(1)}%</td>
                      <td style={{ color: 'var(--red)' }}>{(s.fr_contribution_pct ?? 0).toFixed(1)}%</td>
                      <td>
                        <span className="badge badge-gold" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                          <AlertTriangle size={11} /> Policy-Dependent
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* ─── SECTION 4: CREDENTIAL GAPS ─── */}
          {emergingSkillsTotal > 0 && (
            <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)', marginBottom: 24 }}>
              <div style={{ padding: '18px 22px 10px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <AlertTriangle size={16} style={{ color: 'var(--red)' }} />
                  <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem' }}>Credential Gaps: No Certification Exists</h3>
                </div>
                <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginTop: 4 }}>
                  {emergingSkillsTotal} clustered emerging skills identified. None are covered by existing certifications. You may need to assess candidates on experience alone.
                </p>
              </div>
              <table className="glass-table">
                <thead>
                  <tr>
                    <th>Time Horizon</th>
                    <th>Supporting Tasks</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Near-term (2025-2027)</td>
                    <td style={{ fontWeight: 600 }}>{nearTermTasks}</td>
                  </tr>
                  <tr>
                    <td>Mid-term (2027-2030)</td>
                    <td style={{ fontWeight: 600 }}>{midTermTasks}</td>
                  </tr>
                  <tr>
                    <td>Long-term (2030-2035)</td>
                    <td style={{ fontWeight: 600 }}>{longTermTasks}</td>
                  </tr>
                  <tr style={{ borderTop: '1px solid rgba(0,0,0,0.06)' }}>
                    <td style={{ fontWeight: 700 }}>Total</td>
                    <td style={{ fontWeight: 700, color: 'var(--red)' }}>{emergingSkillsTotal}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}

          {/* ─── SECTION 5: DECLINING SKILLS ─── */}
          {decliningSkills.length > 0 && (
            <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)', marginBottom: 24 }}>
              <div style={{ padding: '18px 22px 10px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <TrendingDown size={16} style={{ color: 'var(--red)' }} />
                  <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem' }}>Declining Skills: Reskill or Transition</h3>
                </div>
                <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginTop: 4 }}>
                  These roles are shrinking. If you have workers in these areas, consider the transition pathways below.
                </p>
              </div>
              <table className="glass-table">
                <thead>
                  <tr>
                    <th>Skill</th>
                    <th>CA Growth</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {decliningSkills.slice(0, 3).map((s, i) => (
                    <tr key={i}>
                      <td>{s.skill_name}</td>
                      <td style={{ color: 'var(--red)', fontWeight: 600 }}>
                        {s.ca_growth_pct.toFixed(1)}%
                      </td>
                      <td>
                        <span className={`badge ${s.caveat_flag === 'Robust Decline' ? 'badge-red' : 'badge-orange'}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                          <TrendingDown size={11} /> {s.caveat_flag}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* ─── SECTION 6: TRANSITION PATHWAYS ─── */}
          {transitions.length > 0 && (
            <div className="glass-static" style={{ padding: 24, marginBottom: 24 }}>
              <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem', marginBottom: 6 }}>Reskilling Pathways</h3>
              <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginBottom: 16 }}>How to move workers from declining roles into growing ones.</p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {transitions.slice(0, 3).map((t, i) => (
                  <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 16, padding: '12px 16px', background: 'rgba(0,0,0,0.02)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(0,0,0,0.04)' }}>
                    <span style={{ fontSize: '0.82rem', color: 'var(--ink-3)', minWidth: 130 }}>{t.from_title}</span>
                    <ChevronRight size={14} style={{ color: 'var(--ink-5)' }} />
                    <span style={{ fontSize: '0.82rem', fontWeight: 600, minWidth: 130 }}>{t.to_title}</span>
                    <span className={`badge ${t.difficulty === 'easy' ? 'badge-green' : t.difficulty === 'medium' ? 'badge-blue' : 'badge-gold'}`}>
                      {t.difficulty || 'standard'}
                    </span>
                    <span style={{ fontSize: '0.78rem', color: 'var(--ink-4)', marginLeft: 'auto' }}>
                      {t.cost_label || (t.cost_estimate !== null ? `$${t.cost_estimate}` : 'TBD')} · {t.timeline_label || (t.time_months ? `${t.time_months} mo` : 'Varies')}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* KPI Summary Row */}
          <div className="bento bento-4" style={{ marginBottom: 24 }}>
            <div className="glass-static" style={{ padding: 20, textAlign: 'center' }}>
              <div style={{ fontFamily: 'var(--serif)', fontSize: '2rem', color: SECTOR_COLORS[sector] }}>
                {consistency?.dci.toFixed(1) ?? '—'}%
              </div>
              <div style={{ fontSize: '0.65rem', color: 'var(--ink-5)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginTop: 4 }}>Direction Consistency</div>
            </div>
            <div className="glass-static" style={{ padding: 20, textAlign: 'center' }}>
              <div style={{ fontFamily: 'var(--serif)', fontSize: '2rem', color: 'var(--teal)' }}>
                {growingSkills.length}
              </div>
              <div style={{ fontSize: '0.65rem', color: 'var(--ink-5)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginTop: 4 }}>Hire-Ready Skills</div>
            </div>
            <div className="glass-static" style={{ padding: 20, textAlign: 'center' }}>
              <div style={{ fontFamily: 'var(--serif)', fontSize: '2rem', color: 'var(--gold)' }}>
                {policySensitiveSkills.length}
              </div>
              <div style={{ fontSize: '0.65rem', color: 'var(--ink-5)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginTop: 4 }}>Policy-Dependent</div>
            </div>
            <div className="glass-static" style={{ padding: 20, textAlign: 'center' }}>
              <div style={{ fontFamily: 'var(--serif)', fontSize: '2rem', color: 'var(--red)' }}>
                {emergingSkillsTotal}
              </div>
              <div style={{ fontSize: '0.65rem', color: 'var(--ink-5)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginTop: 4 }}>Uncredentialed Skills</div>
            </div>
          </div>

          {/* CTA */}
          <div style={{ display: 'flex', gap: 12 }}>
            <button className="btn-primary" onClick={() => onNavigate('etd')}>Generate Emerging Skills for {sector}</button>
            <button className="btn-ghost" onClick={() => onNavigate('analysis')}>See Deep Analysis</button>
          </div>
        </>
      )}
    </div>
  );
}
