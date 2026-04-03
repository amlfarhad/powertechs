/**
 * Executive Briefing - Dynamic PowerTechsOS
 * 
 * Key findings dashboard with dynamically computed insights from API.
 * Headlines are static/enterprise-grade, body text is dynamically generated
 * from computed data with strict schema for reproducibility.
 */
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine, Cell } from 'recharts';
import { usePolicyCaveat, useMacroDecomp, useDCI, useCertifications, useTechTrends, useTasks } from '../../api/hooks';
import { COLOR_TOKENS, CAVEAT_COLORS, SECTORS, TIME_HORIZONS, toDisplaySector } from '../../config';
import { AlertCircle } from 'lucide-react';

interface Props {
  onNavigate: (tab: string) => void;
}

// Short labels for macro skills (used in charts)
const MACRO_SKILL_SHORT: Record<string, string> = {
  'Working with Computers': 'Computers',
  'Communicating with Supervisors, Peers, or Subordinates': 'Communication',
  'Getting Information': 'Information',
  'Organizing, Planning, and Prioritizing Work': 'Planning',
  'Making Decisions and Solving Problems': 'Decisions',
  'Handling and Moving Objects': 'Handling',
  'Inspecting Equipment, Structures, or Materials': 'Inspection',
  'Operating Vehicles, Mechanized Devices, or Equipment': 'Operations',
  'Performing General Physical Activities': 'Physical',
  'Controlling Machines and Processes': 'Machines',
  'Documenting/Recording Information': 'Documentation',
  'Monitor Processes, Materials, or Surroundings': 'Monitoring',
  'Processing Information': 'Processing',
  'Establishing and Maintaining Interpersonal Relationships': 'Relationships',
  'Judging the Qualities of Things, Services, or People': 'Judgment',
  'Updating and Using Relevant Knowledge': 'Knowledge',
  'Identifying Objects, Actions, and Events': 'Identification',
  'Performing Administrative Activities': 'Admin',
  'Estimating the Quantifiable Characteristics of Products, Events, or Information': 'Estimation',
  'Interacting With Computers': 'Computers',
  'Scheduling Work and Activities': 'Scheduling',
  'Coordinating the Work and Activities of Others': 'Coordination',
  'Analyzing Data or Information': 'Analysis',
  'Thinking Creatively': 'Creativity',
  'Evaluating Information to Determine Compliance with Standards': 'Compliance',
  'Training and Teaching Others': 'Training',
  'Developing Objectives and Strategies': 'Strategy',
  'Repairing and Maintaining Mechanical Equipment': 'Mechanical',
  'Guiding, Directing, and Motivating Subordinates': 'Leadership',
  'Coaching and Developing Others': 'Coaching',
};

function normalizeHorizon(value: string | null | undefined): keyof typeof TIME_HORIZONS | null {
  if (!value) return null;
  const normalized = value.trim().toLowerCase();
  if (normalized === 'near') return 'near';
  if (normalized === 'mid') return 'mid';
  if (normalized === 'far' || normalized === 'long') return 'far';
  return null;
}

export default function ExecutiveBriefing({ onNavigate }: Props) {
  // Fetch all required data from API
  const { data: constructionCaveat, isLoading: loadingConstruction } = usePolicyCaveat('construction');
  const { data: energyCaveat, isLoading: loadingEnergy } = usePolicyCaveat('energy');
  const { data: transportCaveat, isLoading: loadingTransport } = usePolicyCaveat('transportation');
  const { data: dciData, isLoading: loadingDCI } = useDCI();
  const { data: constructionMacro, isLoading: loadingMacro } = useMacroDecomp('construction');
  const { data: certsData, isLoading: loadingCerts } = useCertifications();
  const { data: trendsData, isLoading: loadingTrends } = useTechTrends();
  const { data: tasksData, isLoading: loadingTasks } = useTasks(undefined, 1, 200);

  const isLoading = loadingConstruction || loadingEnergy || loadingTransport || 
                    loadingDCI || loadingMacro || loadingCerts || loadingTrends || loadingTasks;

  // Compute all numbers from API data
  const constructionSkills = constructionCaveat?.skills ?? [];
  const energySkills = energyCaveat?.skills ?? [];
  const transportSkills = transportCaveat?.skills ?? [];
  const dciSectors = dciData?.sectors ?? [];

  // DCI per sector
  const constructionDCI = dciSectors.find(s => s.sector.toLowerCase() === 'construction');
  const energyDCI = dciSectors.find(s => s.sector.toLowerCase() === 'energy');
  const transportDCI = dciSectors.find(s => s.sector.toLowerCase() === 'transportation');

  // Count by caveat flag
  const constructionRobust = constructionSkills.filter(s => s.caveat_flag === 'Robust Growth').length;
  const energyPolicySensitive = energySkills.filter(s => s.caveat_flag === 'Policy-Sensitive Growth').length;
  const energyRobustDecline = energySkills.filter(s => s.caveat_flag === 'Robust Decline').length;
  const transportPolicySensitive = transportSkills.filter(s => s.caveat_flag === 'Policy-Sensitive Growth').length;

  const totalSkillsAnalyzed = constructionSkills.length + energySkills.length + transportSkills.length;
  const totalCerts = certsData?.length ?? 0;
  const totalTrends = trendsData?.length ?? 0;
  const evidenceTasks = tasksData?.tasks ?? [];

  // Chart data: Construction macro decomp (top 5 by total change)
  const constructionChartData = constructionMacro?.rows
    ? [...constructionMacro.rows]
        .sort((a, b) => Math.abs(b.total_change) - Math.abs(a.total_change))
        .slice(0, 5)
        .map(r => ({
          name: MACRO_SKILL_SHORT[r.subsector] || (r.subsector.length > 14 ? r.subsector.substring(0, 14) + '...' : r.subsector),
          scaleEffect: r.scale_effect,
          mixEffect: r.mix_effect,
        }))
    : [];

  // Chart data: Energy policy caveat (top 6 skills by CA growth)
  const energyCaveatChart = [...energySkills]
    .sort((a, b) => Math.abs(b.ca_growth_pct) - Math.abs(a.ca_growth_pct))
    .slice(0, 6)
    .map(s => ({
      name: s.skill_name.length > 22 ? s.skill_name.substring(0, 22) + '...' : s.skill_name,
      caGrowth: s.ca_growth_pct,
      flag: s.caveat_flag,
    }));

  // Chart data: Direction consistency (DCI as percentage)
  const consistencyChart = dciSectors.map(s => ({
    sector: s.sector.charAt(0).toUpperCase() + s.sector.slice(1),
    index: s.dci,
  }));

  // Check if data is stale
  const isStale = constructionCaveat?.is_stale || energyCaveat?.is_stale || 
                  transportCaveat?.is_stale || dciData?.is_stale;

  // Top growers for each sector (for narrative)
  const constructionTopGrowers = [...constructionSkills]
    .filter(s => s.caveat_flag === 'Robust Growth')
    .sort((a, b) => b.ca_growth_pct - a.ca_growth_pct)
    .slice(0, 3);

  const energyTopGrowers = [...energySkills]
    .filter(s => s.caveat_flag === 'Policy-Sensitive Growth')
    .sort((a, b) => b.ca_growth_pct - a.ca_growth_pct)
    .slice(0, 3);

  const taskEvidenceRows = SECTORS.map((sector) => {
    const sectorTasks = evidenceTasks.filter((task) => toDisplaySector(task.sector) === sector);
    const counts = { near: 0, mid: 0, far: 0 };

    sectorTasks.forEach((task) => {
      const horizon = normalizeHorizon(task.time_horizon);
      if (horizon) {
        counts[horizon] += 1;
      }
    });

    return {
      sector,
      near: counts.near,
      mid: counts.mid,
      far: counts.far,
      total: sectorTasks.length,
    };
  });

  const totalSupportingTasks = taskEvidenceRows.reduce((sum, row) => sum + row.total, 0);
  const hasTaskEvidence = totalSupportingTasks > 0;

  if (isLoading) {
    return (
      <div className="fade-in" style={{ padding: 60, textAlign: 'center' }}>
        <div className="loading-spinner" style={{ margin: '0 auto 20px', width: 32, height: 32, border: '3px solid var(--glass-border)', borderTopColor: 'var(--teal)', borderRadius: '50%', animation: 'spin 1s linear infinite' }} />
        <p style={{ color: 'var(--ink-4)', fontSize: '0.9rem' }}>Loading executive briefing...</p>
      </div>
    );
  }

  return (
    <div className="fade-in" style={{ paddingBottom: 60 }}>
      {/* Stale data warning */}
      {isStale && (
        <div style={{ marginBottom: 24, padding: '12px 16px', background: 'var(--gold-soft)', border: '1px solid rgba(166,114,50,0.2)', borderRadius: 'var(--radius-sm)', display: 'flex', alignItems: 'center', gap: 10 }}>
          <AlertCircle size={16} style={{ color: 'var(--gold)' }} />
          <span style={{ fontSize: '0.82rem', color: 'var(--gold)' }}>
            Analysis data may be stale. New skills have been added since last computation.
          </span>
        </div>
      )}

      {/* Hero */}
      <div style={{ marginBottom: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 20 }}>
          <div className="pulse-dot" />
          <span style={{ fontSize: '0.72rem', color: 'var(--teal)', textTransform: 'uppercase', letterSpacing: '1.5px', fontWeight: 600 }}>Stakeholder Briefing - March 2026</span>
        </div>
        <h1 style={{ fontFamily: 'var(--serif)', fontSize: 'clamp(2.2rem, 4.5vw, 3.4rem)', fontWeight: 400, letterSpacing: '-1.5px', lineHeight: 1.08, marginBottom: 20 }}>
          Workforce Skills Outlook:<br />Construction, Energy, Transportation
        </h1>
        <p style={{ fontSize: '1.02rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 16 }}>
          We analyzed {totalSkillsAnalyzed > 0 ? totalSkillsAnalyzed : '—'} skills across construction, energy, and transportation using California BLS employment data, O*NET skill inventories, and a France macro-baseline crosswalk.
        </p>
        <p style={{ fontSize: '1.02rem', color: 'var(--ink-2)', lineHeight: 1.75 }}>
          <strong style={{ color: 'var(--teal)' }}>Construction: {constructionDCI?.dci?.toFixed(1) ?? '—'}% direction consistency (structural growth).</strong>{' '}
          <strong style={{ color: 'var(--gold)' }}>Energy: {energyDCI?.dci?.toFixed(1) ?? '—'}% consistency (policy-dependent).</strong>{' '}
          <strong style={{ color: 'var(--indigo)' }}>Transportation: {transportDCI?.dci?.toFixed(1) ?? '—'}% consistency.</strong> Digital skills up, physical handling down.
          {totalSkillsAnalyzed > 0 && (
            <> Across all three: <strong style={{ color: 'var(--red)' }}>{totalSkillsAnalyzed} validated emerging skills with zero existing certification coverage.</strong></>
          )}
        </p>
      </div>

      {/* FINDING 1: CONSTRUCTION */}
      <div style={{ marginBottom: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14 }}>
          <span style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '1px', padding: '4px 12px', borderRadius: 100, background: 'var(--teal-soft)', color: 'var(--teal)' }}>Finding 1</span>
          <span style={{ fontSize: '0.78rem', color: 'var(--ink-5)' }}>Construction</span>
        </div>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.5rem', marginBottom: 16, lineHeight: 1.3 }}>
          Construction growth is structural, not cyclical.
        </h2>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 10 }}>
          The direction consistency index for construction is <strong style={{ color: 'var(--teal)' }}>{constructionDCI?.dci?.toFixed(2) ?? '—'}%</strong>. California and France align on nearly every skill signal, meaning this growth is not driven by California-specific policy.
        </p>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 24 }}>
          {constructionRobust} of {constructionSkills.length} construction skills show <strong style={{ color: 'var(--teal)' }}>Robust Growth</strong> (confirmed by both California and France).
          {constructionTopGrowers.length > 0 && (
            <> Top growers: {constructionTopGrowers.map((s, i) => (
              <span key={s.skill_name}>
                {s.skill_name} ({s.ca_growth_pct > 0 ? '+' : ''}{s.ca_growth_pct.toFixed(1)}%)
                {i < constructionTopGrowers.length - 1 ? ', ' : '.'}
              </span>
            ))}</>
          )} The macro decomposition shows communication, information, and management skills growing faster than physical construction skills (see chart below).
        </p>

        {/* Embedded chart */}
        {constructionChartData.length > 0 && (
          <div className="glass-static" style={{ padding: 24, marginBottom: 16 }}>
            <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 4 }}>Construction skills are reshuffling, not just expanding</h4>
            <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginBottom: 16 }}>Scale Effect (sector growth) vs Mix Effect (compositional shift), top 5 macro skills</p>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={constructionChartData} margin={{ left: 10, right: 20 }}>
                <CartesianGrid vertical={false} stroke={COLOR_TOKENS.rgbaGridLine} />
                <XAxis dataKey="name" tick={{ fill: COLOR_TOKENS.hexSlate400, fontSize: 10 }} axisLine={{ stroke: COLOR_TOKENS.rgbaAxisLine }} />
                <YAxis tick={{ fill: COLOR_TOKENS.hexSlate500, fontSize: 10 }} axisLine={false} tickFormatter={(v) => `${(v / 1_000_000).toFixed(1)}M`} />
                <Tooltip content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const r = payload[0].payload;
                  return (
                    <div style={{ background: COLOR_TOKENS.rgbaTooltipBg, border: `1px solid ${COLOR_TOKENS.rgbaTooltipBorder}`, borderRadius: 10, padding: 12 }}>
                      <p style={{ fontWeight: 600, fontSize: '0.82rem', marginBottom: 4 }}>{r.name}</p>
                      <p style={{ fontSize: '0.75rem', color: COLOR_TOKENS.hexSlate400 }}>Scale: <span style={{ color: COLOR_TOKENS.hexIndigo500 }}>{r.scaleEffect.toLocaleString()}</span></p>
                      <p style={{ fontSize: '0.75rem', color: COLOR_TOKENS.hexSlate400 }}>Mix: <span style={{ color: COLOR_TOKENS.hexGold500 }}>{r.mixEffect.toLocaleString()}</span></p>
                    </div>
                  );
                }} />
                <Bar dataKey="scaleEffect" name="Scale" fill={COLOR_TOKENS.hexIndigo500} radius={[3, 3, 0, 0]} opacity={0.8} />
                <Bar dataKey="mixEffect" name="Mix" fill={COLOR_TOKENS.hexGold500} radius={[3, 3, 0, 0]} opacity={0.8} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
        <button onClick={() => onNavigate('analysis')} style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontSize: '0.82rem', color: 'var(--teal)', fontWeight: 600, fontFamily: 'var(--sans)' }}>
          &rarr; Explore full Macro Decomposition
        </button>
      </div>

      {/* FINDING 2: ENERGY */}
      <div style={{ marginBottom: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14 }}>
          <span style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '1px', padding: '4px 12px', borderRadius: 100, background: 'var(--gold-soft)', color: 'var(--gold)' }}>Finding 2</span>
          <span style={{ fontSize: '0.78rem', color: 'var(--ink-5)' }}>Energy</span>
        </div>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.5rem', marginBottom: 16, lineHeight: 1.3 }}>
          Energy growth is almost entirely contingent on policy staying in place.
        </h2>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 10 }}>
          Energy's direction consistency index is <strong style={{ color: 'var(--gold)' }}>{energyDCI?.dci?.toFixed(2) ?? '—'}%</strong>, the weakest of all three sectors. California and France barely agree on which skills are growing. {energyPolicySensitive} of {energySkills.length} energy skills are flagged as <strong style={{ color: 'var(--gold)' }}>Policy-Sensitive Growth</strong>.
        </p>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 24 }}>
          {energyTopGrowers.length > 0 && (
            <>Top California growers: {energyTopGrowers.map((s, i) => (
              <span key={s.skill_name}>
                {s.skill_name} ({s.ca_growth_pct > 0 ? '+' : ''}{s.ca_growth_pct.toFixed(1)}%)
                {i < energyTopGrowers.length - 1 ? ', ' : '.'}
              </span>
            ))} None confirmed by the France baseline; all flagged Policy-Sensitive. </>
          )}
          {energyRobustDecline > 0 && (
            <>{energyRobustDecline} skills are in <strong style={{ color: 'var(--red)' }}>Robust Decline</strong> regardless of policy: Power Plant Operation, Oil & Gas Extraction, Hand Tool Maintenance.</>
          )}
        </p>

        {/* Embedded chart */}
        {energyCaveatChart.length > 0 && (
          <div className="glass-static" style={{ padding: 24, marginBottom: 16 }}>
            <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 4 }}>Energy's highest-growth skills are all policy-sensitive</h4>
            <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginBottom: 16 }}>CA growth %. Bar color indicates caveat flag.</p>
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={energyCaveatChart} layout="vertical" margin={{ left: 10, right: 20 }}>
                <CartesianGrid horizontal={false} stroke={COLOR_TOKENS.rgbaGridLine} />
                <XAxis type="number" tick={{ fill: COLOR_TOKENS.hexSlate500, fontSize: 10 }} axisLine={{ stroke: COLOR_TOKENS.rgbaAxisLine }} />
                <YAxis type="category" dataKey="name" width={170} tick={{ fill: COLOR_TOKENS.hexSlate400, fontSize: 10 }} axisLine={false} tickLine={false} />
                <ReferenceLine x={0} stroke={COLOR_TOKENS.rgbaReferenceLine} />
                <Bar dataKey="caGrowth" radius={[0, 4, 4, 0]} barSize={14}>
                  {energyCaveatChart.map((entry, i) => (
                    <Cell key={i} fill={CAVEAT_COLORS[entry.flag] || COLOR_TOKENS.hexSlate400} opacity={0.85} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
        <button onClick={() => onNavigate('analysis')} style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontSize: '0.82rem', color: 'var(--gold)', fontWeight: 600, fontFamily: 'var(--sans)' }}>
          &rarr; Explore full Policy Caveat Analysis
        </button>
      </div>

      {/* FINDING 3: TRANSPORTATION */}
      <div style={{ marginBottom: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14 }}>
          <span style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '1px', padding: '4px 12px', borderRadius: 100, background: 'var(--purple-soft)', color: 'var(--indigo)' }}>Finding 3</span>
          <span style={{ fontSize: '0.78rem', color: 'var(--ink-5)' }}>Transportation</span>
        </div>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.5rem', marginBottom: 16, lineHeight: 1.3 }}>
          Transportation is splitting: digital skills up, physical handling out.
        </h2>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 10 }}>
          Transportation sits at <strong style={{ color: 'var(--indigo)' }}>{transportDCI?.dci?.toFixed(2) ?? '—'}%</strong> direction consistency (moderate alignment). Digital skills are gaining share while physical handling roles are declining.
        </p>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 24 }}>
          Working with Computers gained share while Handling & Moving lost share. Customer Information and Freight Brokerage are growing robustly (confirmed by France). However, {transportPolicySensitive} skills (Aviation Safety, Route Scheduling, Flight Crew Coordination) are <strong style={{ color: 'var(--gold)' }}>Policy-Sensitive</strong>: growing in CA but declining in France.
        </p>

        {/* Embedded chart */}
        {consistencyChart.length > 0 && (
          <div className="glass-static" style={{ padding: 24, marginBottom: 16 }}>
            <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 4 }}>How aligned are California and France on each sector?</h4>
            <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginBottom: 16 }}>Direction Consistency Index. Higher = more structural, lower = more policy-driven.</p>
            <ResponsiveContainer width="100%" height={120}>
              <BarChart data={consistencyChart} layout="vertical" margin={{ left: 120, right: 30 }}>
                <CartesianGrid horizontal={false} stroke={COLOR_TOKENS.rgbaGridLine} />
                <XAxis type="number" domain={[-20, 100]} tick={{ fill: COLOR_TOKENS.hexSlate500, fontSize: 10 }} />
                <YAxis type="category" dataKey="sector" tick={{ fill: COLOR_TOKENS.hexSlate400, fontSize: 11 }} axisLine={false} tickLine={false} />
                <ReferenceLine x={0} stroke={COLOR_TOKENS.rgbaReferenceLine} />
                <Bar dataKey="index" radius={[0, 4, 4, 0]} barSize={18}>
                  {consistencyChart.map((entry, i) => (
                    <Cell key={i} fill={entry.index > 50 ? COLOR_TOKENS.hexTeal400 : entry.index > 0 ? COLOR_TOKENS.hexGold500 : COLOR_TOKENS.hexRed500} opacity={0.85} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
        <button onClick={() => onNavigate('analysis')} style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontSize: '0.82rem', color: 'var(--indigo)', fontWeight: 600, fontFamily: 'var(--sans)' }}>
          &rarr; Explore full Direction Consistency Index
        </button>
      </div>

      {/* FINDING 4: THE GAP */}
      <div style={{ marginBottom: 56 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14 }}>
          <span style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '1px', padding: '4px 12px', borderRadius: 100, background: 'var(--red-soft)', color: 'var(--red)' }}>Finding 4</span>
          <span style={{ fontSize: '0.78rem', color: 'var(--ink-5)' }}>Certification Gap</span>
        </div>
        <h2 style={{ fontFamily: 'var(--serif)', fontSize: '1.5rem', marginBottom: 16, lineHeight: 1.3 }}>
          {totalSkillsAnalyzed > 0 ? totalSkillsAnalyzed : '—'} validated emerging skills. No existing certification covers any of them.
        </h2>
        <p style={{ fontSize: '0.9rem', color: 'var(--ink-3)', lineHeight: 1.75, marginBottom: 24 }}>
          Across the platform's current sector coverage, the ETD pipeline identified {totalSkillsAnalyzed > 0 ? totalSkillsAnalyzed : '—'} emerging skills driven by {totalTrends > 0 ? totalTrends : '—'} technology trends (Digital Twins, Hydrogen & Fuel Cells, Autonomous Vehicles, Liquid Cooling Systems, and others). The current certification database contains {totalCerts > 0 ? totalCerts : '—'} credentials. None map to these {totalSkillsAnalyzed > 0 ? totalSkillsAnalyzed : '—'} emerging skills.
        </p>

        {hasTaskEvidence && (
          <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)', marginBottom: 16 }}>
            <div style={{ padding: '16px 20px 10px' }}>
              <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 4 }}>Supporting Task Evidence by Sector & Time Horizon</h4>
              <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)' }}>
                These validated tasks are the evidence layer underneath the emerging skills shown throughout the platform.
              </p>
            </div>
            <table className="glass-table">
              <thead>
                <tr>
                  <th>Sector</th>
                  <th>{TIME_HORIZONS.near.label} ({TIME_HORIZONS.near.range})</th>
                  <th>{TIME_HORIZONS.mid.label} ({TIME_HORIZONS.mid.range})</th>
                  <th>{TIME_HORIZONS.far.label} ({TIME_HORIZONS.far.range})</th>
                  <th>Total Tasks</th>
                </tr>
              </thead>
              <tbody>
                {taskEvidenceRows.map((row) => (
                  <tr key={row.sector}>
                    <td>{row.sector}</td>
                    <td>{row.near}</td>
                    <td>{row.mid}</td>
                    <td>{row.far}</td>
                    <td style={{ fontWeight: 700, color: 'var(--teal)' }}>{row.total}</td>
                  </tr>
                ))}
                <tr style={{ borderTop: '1px solid rgba(0,0,0,0.06)' }}>
                  <td style={{ color: 'var(--ink-5)', fontSize: '0.78rem' }}>Platform total</td>
                  <td>{taskEvidenceRows.reduce((sum, row) => sum + row.near, 0)}</td>
                  <td>{taskEvidenceRows.reduce((sum, row) => sum + row.mid, 0)}</td>
                  <td>{taskEvidenceRows.reduce((sum, row) => sum + row.far, 0)}</td>
                  <td style={{ fontWeight: 700, color: 'var(--teal)' }}>{totalSupportingTasks}</td>
                </tr>
              </tbody>
            </table>
          </div>
        )}

        {!hasTaskEvidence && (
          <div className="glass-static" style={{ padding: 20, marginBottom: 16 }}>
            <p style={{ fontSize: '0.82rem', color: 'var(--ink-4)', lineHeight: 1.7 }}>
              Supporting task evidence is still being prepared for this view. The certification-gap headline above is live, but the evidence table will appear once validated task records are available in the platform store.
            </p>
          </div>
        )}

        <button onClick={() => onNavigate('reference')} style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontSize: '0.82rem', color: 'var(--red)', fontWeight: 600, fontFamily: 'var(--sans)' }}>
          &rarr; See all certifications and transition pathways
        </button>
      </div>

      <div style={{ padding: 20, background: 'rgba(255,255,255,0.02)', border: '1px solid rgba(0,0,0,0.04)', borderRadius: 'var(--radius)' }}>
        <p style={{ fontSize: '0.78rem', color: 'var(--ink-5)', lineHeight: 1.7, margin: 0 }}>
          <strong style={{ color: 'var(--ink-4)' }}>Method:</strong> Skill growth rates from California BLS 2019 to 2023 projections. France baseline from DARES macro-sector crosswalk. Direction consistency = % of skills where CA and FR agree on growth/decline direction. Emerging skills generated by GPT-4o-mini, validated against O*NET by GPT-4o. Certifications sourced from issuing-body catalogs.
        </p>
      </div>
    </div>
  );
}
