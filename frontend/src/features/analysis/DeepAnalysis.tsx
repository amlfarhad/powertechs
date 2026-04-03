/**
 * Deep Analysis - Dynamic version
 * 
 * Sub-views for Policy Caveat, Macro Decomposition, DCI, and Emerging Skills.
 * Fetches all data from API.
 */
import { useState } from 'react';
import { Shield, BarChart3, ChevronRight, Zap, Loader2, AlertTriangle } from 'lucide-react';
import {
  usePolicyCaveat,
  useMacroDecomp,
  useDCI,
  useTaskBridge,
} from '../../api/hooks';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine, Cell } from 'recharts';
import { COLOR_TOKENS, CAVEAT_COLORS } from '../../config';

type SubView = 'caveat' | 'decomp' | 'consistency' | 'emerging';
type Sector = 'Construction' | 'Energy' | 'Transportation';

const SUB_VIEWS: { id: SubView; label: string; icon: React.ReactNode }[] = [
  { id: 'caveat', label: 'Policy Caveat', icon: <Shield size={14} /> },
  { id: 'decomp', label: 'Macro Decomposition', icon: <BarChart3 size={14} /> },
  { id: 'consistency', label: 'Direction Index', icon: <ChevronRight size={14} /> },
  { id: 'emerging', label: 'Emerging Skills', icon: <Zap size={14} /> },
];

interface DeepAnalysisProps {
  initialView?: SubView;
}

export default function DeepAnalysis({ initialView = 'caveat' }: DeepAnalysisProps) {
  const [view, setView] = useState<SubView>(initialView);
  const [sector, setSector] = useState<Sector>('Construction');

  return (
    <div className="fade-in">
      {/* Sub-navigation pills */}
      <div style={{ marginBottom: 28, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {SUB_VIEWS.map((sv) => (
          <button
            key={sv.id}
            onClick={() => setView(sv.id)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 7,
              padding: '9px 18px',
              borderRadius: 100,
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              border: view === sv.id
                ? '1px solid rgba(26,107,90,0.25)'
                : '1px solid var(--glass-border)',
              background: view === sv.id ? 'var(--teal-soft)' : 'transparent',
              color: view === sv.id ? 'var(--teal)' : 'var(--ink-4)',
              fontFamily: 'var(--sans)',
              transition: 'all 0.2s',
            }}
          >
            {sv.icon}
            {sv.label}
          </button>
        ))}
      </div>

      {/* Sector selector for decomp and emerging */}
      {(view === 'decomp' || view === 'emerging') && (
        <div className="sector-pills" style={{ marginBottom: 24 }}>
          {(['Construction', 'Energy', 'Transportation'] as Sector[]).map((s) => (
            <button
              key={s}
              className={`sector-pill ${sector === s ? 'active' : ''}`}
              onClick={() => setSector(s)}
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Render active sub-view */}
      {view === 'caveat' && <PolicyCaveatDashboard />}
      {view === 'decomp' && <MacroDecompositionChart sector={sector} />}
      {view === 'consistency' && <DirectionConsistencyIndex />}
      {view === 'emerging' && <EmergingTaskBridge sector={sector} />}
    </div>
  );
}

// ─── POLICY CAVEAT DASHBOARD ───
function PolicyCaveatDashboard() {
  const [sector, setSector] = useState<Sector>('Construction');
  const { data: caveatData, isLoading, error } = usePolicyCaveat(sector);

  const skills = caveatData?.skills ?? [];
  const summary = caveatData?.summary ?? {};

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 60 }}>
        <Loader2 size={24} style={{ animation: 'spin 1s linear infinite', color: 'var(--teal)' }} />
        <span style={{ marginLeft: 12, color: 'var(--ink-4)' }}>Loading policy caveat data...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="glass-static" style={{ padding: 24, textAlign: 'center' }}>
        <AlertTriangle size={24} style={{ color: 'var(--red)', marginBottom: 12 }} />
        <p style={{ color: 'var(--ink-3)' }}>Failed to load policy caveat data</p>
      </div>
    );
  }

  // Chart data: top 8 skills by absolute CA growth
  const chartData = [...skills]
    .sort((a, b) => Math.abs(b.ca_growth_pct) - Math.abs(a.ca_growth_pct))
    .slice(0, 8)
    .map(s => ({
      name: s.skill_name.length > 25 ? s.skill_name.substring(0, 25) + '...' : s.skill_name,
      caGrowth: s.ca_growth_pct,
      flag: s.caveat_flag,
    }));

  return (
    <div>
      <div className="page-header">
        <div className="page-eyebrow">Policy Caveat Analysis</div>
        <h1 className="page-title">California vs France Policy Overlay</h1>
        <p className="page-desc">
          Skills are flagged based on whether California growth is confirmed by France's structural baseline. 
          Policy-Sensitive Growth indicates CA-specific factors (subsidies, regulations) driving demand.
        </p>
      </div>

      {/* Stale banner */}
      {caveatData?.is_stale && (
        <div className="stale-banner">
          <AlertTriangle size={16} className="stale-banner-icon" />
          <span className="stale-banner-text">Data is being recomputed. Showing cached results.</span>
        </div>
      )}

      {/* Sector selector */}
      <div className="sector-pills">
        {(['Construction', 'Energy', 'Transportation'] as Sector[]).map((s) => (
          <button
            key={s}
            className={`sector-pill ${sector === s ? 'active' : ''}`}
            onClick={() => setSector(s)}
          >
            {s}
          </button>
        ))}
      </div>

      {/* Summary badges */}
      <div className="bento bento-4" style={{ marginBottom: 24 }}>
        {Object.entries(summary).map(([flag, count]) => (
          <div key={flag} className="glass-static" style={{ padding: 16, textAlign: 'center' }}>
            <div style={{ fontFamily: 'var(--serif)', fontSize: '1.8rem', color: CAVEAT_COLORS[flag] || 'var(--ink-2)' }}>
              {count as number}
            </div>
            <div style={{ fontSize: '0.65rem', color: 'var(--ink-5)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginTop: 4 }}>
              {flag}
            </div>
          </div>
        ))}
      </div>

      {/* Chart */}
      {chartData.length > 0 && (
        <div className="glass-static" style={{ padding: 24, marginBottom: 24 }}>
          <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 4 }}>Top Skills by CA Growth Rate</h4>
          <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginBottom: 16 }}>Bar color indicates caveat flag classification</p>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
              <CartesianGrid horizontal={false} stroke={COLOR_TOKENS.rgbaGridLine} />
              <XAxis type="number" tick={{ fill: COLOR_TOKENS.hexSlate500, fontSize: 10 }} axisLine={{ stroke: COLOR_TOKENS.rgbaAxisLine }} />
              <YAxis type="category" dataKey="name" width={180} tick={{ fill: COLOR_TOKENS.hexSlate400, fontSize: 10 }} axisLine={false} tickLine={false} />
              <ReferenceLine x={0} stroke={COLOR_TOKENS.rgbaReferenceLine} />
              <Tooltip 
                contentStyle={{ 
                  background: COLOR_TOKENS.rgbaTooltipBg, 
                  border: `1px solid ${COLOR_TOKENS.rgbaTooltipBorder}`,
                  borderRadius: 10 
                }}
              />
              <Bar dataKey="caGrowth" radius={[0, 4, 4, 0]} barSize={14}>
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={CAVEAT_COLORS[entry.flag] || COLOR_TOKENS.hexSlate400} opacity={0.85} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)' }}>
        <table className="glass-table">
          <thead>
            <tr>
              <th>Skill</th>
              <th>CA Growth</th>
              <th>FR Contribution</th>
              <th>Caveat Flag</th>
            </tr>
          </thead>
          <tbody>
            {skills.slice(0, 10).map((s, i) => (
              <tr key={i}>
                <td style={{ fontWeight: 500 }}>{s.skill_name}</td>
                <td style={{ color: s.ca_growth_pct >= 0 ? 'var(--teal)' : 'var(--red)', fontWeight: 600 }}>
                  {s.ca_growth_pct >= 0 ? '+' : ''}{s.ca_growth_pct.toFixed(1)}%
                </td>
                <td style={{ color: (s.fr_contribution_pct ?? 0) >= 0 ? 'var(--teal)' : 'var(--red)' }}>
                  {(s.fr_contribution_pct ?? 0) >= 0 ? '+' : ''}{(s.fr_contribution_pct ?? 0).toFixed(1)}%
                </td>
                <td>
                  <span 
                    className="badge" 
                    style={{ 
                      background: `${CAVEAT_COLORS[s.caveat_flag]}15`, 
                      color: CAVEAT_COLORS[s.caveat_flag] 
                    }}
                  >
                    {s.caveat_flag}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── MACRO DECOMPOSITION CHART ───
function MacroDecompositionChart({ sector }: { sector: Sector }) {
  const { data: decompData, isLoading, error } = useMacroDecomp(sector);

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 60 }}>
        <Loader2 size={24} style={{ animation: 'spin 1s linear infinite', color: 'var(--teal)' }} />
        <span style={{ marginLeft: 12, color: 'var(--ink-4)' }}>Loading macro decomposition...</span>
      </div>
    );
  }

  if (error || !decompData) {
    return (
      <div className="glass-static" style={{ padding: 24, textAlign: 'center' }}>
        <AlertTriangle size={24} style={{ color: 'var(--red)', marginBottom: 12 }} />
        <p style={{ color: 'var(--ink-3)' }}>No macro decomposition data available for {sector}</p>
      </div>
    );
  }

  const rows = decompData.rows ?? [];
  
  // Chart data: top 5 by total change
  const chartData = [...rows]
    .sort((a, b) => Math.abs(b.total_change) - Math.abs(a.total_change))
    .slice(0, 5)
    .map(r => ({
      name: r.subsector.length > 20 ? r.subsector.substring(0, 20) + '...' : r.subsector,
      scaleEffect: r.scale_effect,
      mixEffect: r.mix_effect,
    }));

  return (
    <div>
      <div className="page-header">
        <div className="page-eyebrow">Macro Decomposition</div>
        <h1 className="page-title">{sector}: Scale vs Mix Effects</h1>
        <p className="page-desc">
          Decomposing skill changes into Scale Effect (sector-wide growth) and Mix Effect (compositional shifts within the sector).
        </p>
      </div>

      {decompData.is_stale && (
        <div className="stale-banner">
          <AlertTriangle size={16} className="stale-banner-icon" />
          <span className="stale-banner-text">Data is being recomputed. Showing cached results.</span>
        </div>
      )}

      {/* Chart */}
      {chartData.length > 0 && (
        <div className="glass-static" style={{ padding: 24, marginBottom: 24 }}>
          <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 4 }}>Top 5 Skills by Total Change</h4>
          <p style={{ fontSize: '0.75rem', color: 'var(--ink-5)', marginBottom: 16 }}>
            Scale Effect (sector growth) vs Mix Effect (compositional shift)
          </p>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={chartData} margin={{ left: 10, right: 20 }}>
              <CartesianGrid vertical={false} stroke={COLOR_TOKENS.rgbaGridLine} />
              <XAxis dataKey="name" tick={{ fill: COLOR_TOKENS.hexSlate400, fontSize: 10 }} axisLine={{ stroke: COLOR_TOKENS.rgbaAxisLine }} />
              <YAxis tick={{ fill: COLOR_TOKENS.hexSlate500, fontSize: 10 }} axisLine={false} tickFormatter={(v) => `${(v / 1_000_000).toFixed(1)}M`} />
              <Tooltip />
              <Bar dataKey="scaleEffect" name="Scale" fill={COLOR_TOKENS.hexIndigo500} radius={[3, 3, 0, 0]} opacity={0.8} />
              <Bar dataKey="mixEffect" name="Mix" fill={COLOR_TOKENS.hexGold500} radius={[3, 3, 0, 0]} opacity={0.8} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)' }}>
        <table className="glass-table">
          <thead>
            <tr>
              <th>Macro Skill</th>
              <th>Scale Effect</th>
              <th>Mix Effect</th>
              <th>Total Change</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td style={{ fontWeight: 500 }}>{r.subsector}</td>
                <td style={{ color: r.scale_effect >= 0 ? 'var(--teal)' : 'var(--red)' }}>
                  {r.scale_effect.toLocaleString()}
                </td>
                <td style={{ color: r.mix_effect >= 0 ? 'var(--gold)' : 'var(--orange)' }}>
                  {r.mix_effect.toLocaleString()}
                </td>
                <td style={{ fontWeight: 600, color: r.total_change >= 0 ? 'var(--teal)' : 'var(--red)' }}>
                  {r.total_change.toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── DIRECTION CONSISTENCY INDEX ───
function DirectionConsistencyIndex() {
  const { data: dciData, isLoading, error } = useDCI();

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 60 }}>
        <Loader2 size={24} style={{ animation: 'spin 1s linear infinite', color: 'var(--teal)' }} />
        <span style={{ marginLeft: 12, color: 'var(--ink-4)' }}>Loading direction consistency...</span>
      </div>
    );
  }

  if (error || !dciData) {
    return (
      <div className="glass-static" style={{ padding: 24, textAlign: 'center' }}>
        <AlertTriangle size={24} style={{ color: 'var(--red)', marginBottom: 12 }} />
        <p style={{ color: 'var(--ink-3)' }}>Failed to load DCI data</p>
      </div>
    );
  }

  const sectors = dciData.sectors ?? [];

  // Chart data
  const chartData = sectors.map(r => ({
    sector: r.sector,
    index: r.dci,
  }));

  return (
    <div>
      <div className="page-header">
        <div className="page-eyebrow">Direction Consistency Index</div>
        <h1 className="page-title">How Aligned Are California and France?</h1>
        <p className="page-desc">
          The DCI measures agreement between California and France on skill growth/decline direction. 
          Higher values indicate structural demand; lower values indicate policy-driven growth.
        </p>
      </div>

      {dciData.is_stale && (
        <div className="stale-banner">
          <AlertTriangle size={16} className="stale-banner-icon" />
          <span className="stale-banner-text">Data is being recomputed. Showing cached results.</span>
        </div>
      )}

      {/* KPI cards */}
      <div className="bento bento-3" style={{ marginBottom: 24 }}>
        {sectors.map((s) => (
          <div key={s.sector} className="glass-static" style={{ padding: 24, textAlign: 'center' }}>
            <div style={{ 
              fontFamily: 'var(--serif)', 
              fontSize: '2.5rem', 
              color: s.dci > 70 ? 'var(--teal)' : s.dci > 30 ? 'var(--gold)' : 'var(--red)'
            }}>
              {s.dci.toFixed(1)}%
            </div>
            <div style={{ fontSize: '1rem', fontWeight: 600, marginTop: 8 }}>{s.sector}</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--ink-4)', marginTop: 4 }}>{s.interpretation}</div>
          </div>
        ))}
      </div>

      {/* Chart */}
      <div className="glass-static" style={{ padding: 24 }}>
        <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem', marginBottom: 16 }}>
          Direction Consistency by Sector
        </h4>
        <ResponsiveContainer width="100%" height={150}>
          <BarChart data={chartData} layout="vertical" margin={{ left: 120, right: 30 }}>
            <CartesianGrid horizontal={false} stroke={COLOR_TOKENS.rgbaGridLine} />
            <XAxis type="number" domain={[-20, 100]} tick={{ fill: COLOR_TOKENS.hexSlate500, fontSize: 10 }} />
            <YAxis type="category" dataKey="sector" tick={{ fill: COLOR_TOKENS.hexSlate400, fontSize: 11 }} axisLine={false} tickLine={false} />
            <ReferenceLine x={0} stroke={COLOR_TOKENS.rgbaReferenceLine} />
            <Bar dataKey="index" radius={[0, 4, 4, 0]} barSize={22}>
              {chartData.map((entry, i) => (
                <Cell 
                  key={i} 
                  fill={entry.index > 70 ? COLOR_TOKENS.hexTeal400 : entry.index > 30 ? COLOR_TOKENS.hexGold500 : COLOR_TOKENS.hexRed500} 
                  opacity={0.85} 
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// ─── EMERGING SKILL BRIDGE ───
function EmergingTaskBridge({ sector }: { sector: Sector }) {
  const { data: bridgeData, isLoading, error } = useTaskBridge(sector);

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 60 }}>
        <Loader2 size={24} style={{ animation: 'spin 1s linear infinite', color: 'var(--teal)' }} />
        <span style={{ marginLeft: 12, color: 'var(--ink-4)' }}>Loading skill bridge data...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="glass-static" style={{ padding: 24, textAlign: 'center' }}>
        <AlertTriangle size={24} style={{ color: 'var(--red)', marginBottom: 12 }} />
        <p style={{ color: 'var(--ink-3)' }}>Failed to load skill bridge data</p>
      </div>
    );
  }

  const bridges = bridgeData?.bridges ?? [];
  const clusters = bridgeData?.cluster_summary ?? [];
  const renderSkillTag = (label: string | null) =>
    label ? (
      <span className="badge badge-muted" style={{ marginLeft: 8 }}>
        {label}
      </span>
    ) : null;

  return (
    <div>
      <div className="page-header">
        <div className="page-eyebrow">Emerging Skill Bridge</div>
        <h1 className="page-title">{sector}: Emerging Skills from Task Condensation</h1>
        <p className="page-desc">
          Verbose emerging skill statements are condensed into skill clusters designed to be interpretable
          for workforce planning, HR screening, and training pathway design.
        </p>
      </div>

      {bridgeData?.is_stale && (
        <div className="stale-banner">
          <AlertTriangle size={16} className="stale-banner-icon" />
          <span className="stale-banner-text">Data is being recomputed. Showing cached results.</span>
        </div>
      )}

      {/* Cluster summary */}
      {clusters.length > 0 && (
        <div className="bento bento-3" style={{ marginBottom: 24 }}>
          {clusters.slice(0, 6).map((c) => (
            <div key={c.cluster_id} className="glass-static" style={{ padding: 16 }}>
              <div style={{ fontFamily: 'var(--serif)', fontSize: '1.2rem', color: 'var(--teal)', marginBottom: 4 }}>
                {c.task_count} tasks
              </div>
              <div style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: 8, display: 'flex', alignItems: 'center', flexWrap: 'wrap' }}>
                <span>{c.skill_name}</span>
                {renderSkillTag(c.source_label)}
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                {c.top_keywords?.slice(0, 3).map((kw, i) => (
                  <span key={i} className="badge badge-muted">{kw}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Skills table */}
      <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)' }}>
        <div style={{ padding: '16px 20px', borderBottom: '1px solid rgba(0,0,0,0.04)' }}>
          <h4 style={{ fontFamily: 'var(--serif)', fontSize: '0.95rem' }}>
            {clusters.length} Emerging Skills in {sector} (from {bridges.length} tasks)
          </h4>
        </div>
        <table className="glass-table">
          <thead>
            <tr>
              <th>Emerging Skill</th>
              <th>Supporting Tasks</th>
              <th>Top Keywords</th>
            </tr>
          </thead>
          <tbody>
            {clusters.slice(0, 12).map((c) => (
              <tr key={c.cluster_id}>
                <td style={{ maxWidth: 380 }}>
                  <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap' }}>
                    <span>{c.skill_name}</span>
                    {renderSkillTag(c.source_label)}
                  </div>
                </td>
                <td style={{ color: 'var(--ink-3)' }}>{c.task_count}</td>
                <td style={{ color: 'var(--ink-4)' }}>{(c.top_keywords || []).slice(0, 4).join(', ') || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
