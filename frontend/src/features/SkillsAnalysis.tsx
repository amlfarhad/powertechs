/**
 * Skills Analysis view - skill growth projections with policy caveat overlay
 */
import { useState } from 'react';
import { TrendingUp, TrendingDown, AlertTriangle, Shield, HelpCircle } from 'lucide-react';
import { useSkillGrowth, usePolicyCaveat } from '@/api/hooks';
import { RecomputingBanner, LoadingSpinner, SectorTabs, StaleIndicator } from '@/components';

const CAVEAT_COLORS: Record<string, { bg: string; text: string; icon: typeof Shield }> = {
  'Robust Growth': { bg: 'bg-green-500/20', text: 'text-green-400', icon: Shield },
  'Robust Decline': { bg: 'bg-red-500/20', text: 'text-red-400', icon: Shield },
  'Policy-Sensitive Growth': { bg: 'bg-amber-500/20', text: 'text-amber-400', icon: AlertTriangle },
  'Policy-Sensitive Decline': { bg: 'bg-orange-500/20', text: 'text-orange-400', icon: AlertTriangle },
  'Mixed/Flat': { bg: 'bg-gray-500/20', text: 'text-gray-400', icon: HelpCircle },
};

export function SkillsAnalysis() {
  const [sector, setSector] = useState<string>('all');
  const [showPolicyCaveat, setShowPolicyCaveat] = useState(true);
  
  const { data: skillGrowth, isLoading: loadingGrowth } = useSkillGrowth(
    sector === 'all' ? undefined : sector
  );
  const { data: policyCaveat, isLoading: loadingPolicy } = usePolicyCaveat(
    sector === 'all' ? undefined : sector
  );
  
  const isLoading = loadingGrowth || loadingPolicy;
  
  if (isLoading) {
    return <LoadingSpinner text="Loading skills analysis..." />;
  }
  
  // Merge skill growth with policy caveat
  const skills = showPolicyCaveat && policyCaveat?.skills
    ? policyCaveat.skills
    : skillGrowth?.skills.map(s => ({
        skill_name: s.skill_name,
        ca_growth_pct: s.ca_scaled_growth_pct,
        ca_direction: s.direction,
        caveat_flag: 'Mixed/Flat',
        sector: s.sector,
        fr_contribution_pct: null,
        fr_direction: null,
        macro_skill: null,
      })) || [];
  
  const isStale = skillGrowth?.is_stale || policyCaveat?.is_stale;
  
  return (
    <div className="space-y-6">
      <RecomputingBanner />
      
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <h2 className="text-2xl font-bold">Skills Analysis</h2>
          {isStale && <StaleIndicator isStale={true} computedAt={skillGrowth?.computed_at} />}
        </div>
        <SectorTabs selected={sector} onChange={setSector} includeAll />
      </div>
      
      {/* Controls */}
      <div className="flex items-center gap-4">
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={showPolicyCaveat}
            onChange={(e) => setShowPolicyCaveat(e.target.checked)}
            className="w-4 h-4 rounded border-border bg-bg-tertiary"
          />
          <span className="text-text-secondary text-sm">Show Policy Caveat Overlay</span>
        </label>
        
        <span className="text-text-secondary text-sm">
          {skills.length} skills • {skillGrowth?.task_count || 0} tasks
        </span>
      </div>
      
      {/* Policy Caveat Legend */}
      {showPolicyCaveat && policyCaveat?.summary && (
        <div className="flex flex-wrap gap-3">
          {Object.entries(policyCaveat.summary).map(([flag, count]) => {
            const style = CAVEAT_COLORS[flag] || CAVEAT_COLORS['Mixed/Flat'];
            const Icon = style.icon;
            return (
              <div 
                key={flag}
                className={`flex items-center gap-2 px-3 py-1 rounded-full ${style.bg}`}
              >
                <Icon className={`w-4 h-4 ${style.text}`} />
                <span className={`text-sm ${style.text}`}>
                  {flag}: {count}
                </span>
              </div>
            );
          })}
        </div>
      )}
      
      {/* Skills Table */}
      <div className="bg-bg-secondary rounded-lg border border-border overflow-hidden">
        <table className="w-full">
          <thead className="bg-bg-tertiary">
            <tr>
              <th className="text-left px-4 py-3 text-text-secondary font-medium text-sm">
                Skill
              </th>
              <th className="text-left px-4 py-3 text-text-secondary font-medium text-sm">
                Sector
              </th>
              <th className="text-right px-4 py-3 text-text-secondary font-medium text-sm">
                CA Growth
              </th>
              {showPolicyCaveat && (
                <>
                  <th className="text-right px-4 py-3 text-text-secondary font-medium text-sm">
                    FR Signal
                  </th>
                  <th className="text-left px-4 py-3 text-text-secondary font-medium text-sm">
                    Caveat
                  </th>
                </>
              )}
            </tr>
          </thead>
          <tbody>
            {skills.map((skill, i) => {
              const style = CAVEAT_COLORS[skill.caveat_flag] || CAVEAT_COLORS['Mixed/Flat'];
              const Icon = style.icon;
              
              return (
                <tr 
                  key={i}
                  className="border-t border-border hover:bg-bg-tertiary/50 transition-colors"
                >
                  <td className="px-4 py-3">
                    <span className="text-text-primary">{skill.skill_name}</span>
                  </td>
                  <td className="px-4 py-3">
                    <span className="text-text-secondary capitalize">{skill.sector}</span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <span className={`font-mono flex items-center justify-end gap-1 ${
                      skill.ca_direction === 'growth' ? 'text-accent-green' :
                      skill.ca_direction === 'decline' ? 'text-accent-red' : 'text-text-secondary'
                    }`}>
                      {skill.ca_direction === 'growth' ? (
                        <TrendingUp className="w-4 h-4" />
                      ) : skill.ca_direction === 'decline' ? (
                        <TrendingDown className="w-4 h-4" />
                      ) : null}
                      {skill.ca_growth_pct > 0 ? '+' : ''}{skill.ca_growth_pct.toFixed(1)}%
                    </span>
                  </td>
                  {showPolicyCaveat && (
                    <>
                      <td className="px-4 py-3 text-right">
                        <span className={`font-mono ${
                          skill.fr_direction === 'growth' ? 'text-accent-green' :
                          skill.fr_direction === 'decline' ? 'text-accent-red' : 'text-text-secondary'
                        }`}>
                          {skill.fr_contribution_pct !== null 
                            ? `${skill.fr_contribution_pct > 0 ? '+' : ''}${skill.fr_contribution_pct.toFixed(1)}%`
                            : '—'
                          }
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-sm ${style.bg} ${style.text}`}>
                          <Icon className="w-3 h-3" />
                          {skill.caveat_flag}
                        </span>
                      </td>
                    </>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
