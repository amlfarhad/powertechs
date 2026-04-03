/**
 * Dashboard view showing key metrics and computation status
 */
import { 
  Activity, 
  TrendingUp, 
  TrendingDown, 
  AlertTriangle,
  CheckCircle,
  Clock,
  Database
} from 'lucide-react';
import {
  useComputationStatus,
  useSkillGrowth,
  useDCI,
  useEmergingSkillSummary,
} from '@/api/hooks';
import { RecomputingBanner, LoadingSpinner } from '@/components';

export function Dashboard() {
  const { data: status, isLoading: statusLoading } = useComputationStatus();
  const { data: skillGrowth } = useSkillGrowth();
  const { data: emergingSkills } = useEmergingSkillSummary();
  const { data: dci } = useDCI();
  if (statusLoading) {
    return <LoadingSpinner text="Loading dashboard..." />;
  }
  
  const getStatusIcon = () => {
    switch (status?.status) {
      case 'completed':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case 'running':
        return <Clock className="w-5 h-5 text-amber-500 animate-pulse" />;
      case 'failed':
        return <AlertTriangle className="w-5 h-5 text-red-500" />;
      default:
        return <Database className="w-5 h-5 text-text-secondary" />;
    }
  };
  
  const topGrowthSkills = skillGrowth?.skills
    .filter(s => s.direction === 'growth')
    .slice(0, 5) || [];
  
  const topDeclineSkills = skillGrowth?.skills
    .filter(s => s.direction === 'decline')
    .slice(0, 5) || [];
  
  return (
    <div className="space-y-6">
      <RecomputingBanner />
      
      {/* Status Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {/* Computation Status */}
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <div className="flex items-center gap-3 mb-2">
            {getStatusIcon()}
            <span className="text-text-secondary text-sm">Pipeline Status</span>
          </div>
          <p className="text-xl font-semibold capitalize">{status?.status || 'Unknown'}</p>
          {status?.last_computed && (
            <p className="text-xs text-text-secondary mt-1">
              Last run: {new Date(status.last_computed).toLocaleString()}
            </p>
          )}
        </div>
        
        {/* Skill Count */}
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <div className="flex items-center gap-3 mb-2">
            <Database className="w-5 h-5 text-accent-blue" />
            <span className="text-text-secondary text-sm">Platform Skills</span>
          </div>
          <p className="text-xl font-semibold">{emergingSkills?.total_skills || 0}</p>
          <p className="text-xs text-text-secondary mt-1">
            Current + accepted ETD skills
          </p>
        </div>
        
        {/* Growth Skills */}
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <div className="flex items-center gap-3 mb-2">
            <TrendingUp className="w-5 h-5 text-accent-green" />
            <span className="text-text-secondary text-sm">Growth Skills</span>
          </div>
          <p className="text-xl font-semibold">
            {skillGrowth?.skills.filter(s => s.direction === 'growth').length || 0}
          </p>
          <p className="text-xs text-text-secondary mt-1">
            Skills with positive outlook
          </p>
        </div>
        
        {/* DCI Summary */}
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <div className="flex items-center gap-3 mb-2">
            <Activity className="w-5 h-5 text-accent-amber" />
            <span className="text-text-secondary text-sm">Avg. DCI</span>
          </div>
          <p className="text-xl font-semibold">
            {dci?.sectors.length 
              ? (dci.sectors.reduce((a, s) => a + s.dci, 0) / dci.sectors.length).toFixed(1)
              : 'N/A'
            }
          </p>
          <p className="text-xs text-text-secondary mt-1">
            Direction Consistency Index
          </p>
        </div>
      </div>
      
      {/* Top Skills */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Top Growth */}
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <h3 className="flex items-center gap-2 text-lg font-semibold mb-4">
            <TrendingUp className="w-5 h-5 text-accent-green" />
            Top Growth Skills
          </h3>
          {topGrowthSkills.length > 0 ? (
            <div className="space-y-3">
              {topGrowthSkills.map((skill, i) => (
                <div key={i} className="flex items-center justify-between">
                  <span className="text-text-primary truncate mr-4">{skill.skill_name}</span>
                  <span className="text-accent-green font-mono">
                    +{skill.ca_scaled_growth_pct.toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-text-secondary">No growth data available</p>
          )}
        </div>
        
        {/* Top Decline */}
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <h3 className="flex items-center gap-2 text-lg font-semibold mb-4">
            <TrendingDown className="w-5 h-5 text-accent-red" />
            Top Decline Skills
          </h3>
          {topDeclineSkills.length > 0 ? (
            <div className="space-y-3">
              {topDeclineSkills.map((skill, i) => (
                <div key={i} className="flex items-center justify-between">
                  <span className="text-text-primary truncate mr-4">{skill.skill_name}</span>
                  <span className="text-accent-red font-mono">
                    {skill.ca_scaled_growth_pct.toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-text-secondary">No decline data available</p>
          )}
        </div>
      </div>
      
      {/* DCI by Sector */}
      {dci?.sectors && dci.sectors.length > 0 && (
        <div className="bg-bg-secondary rounded-lg p-4 border border-border">
          <h3 className="text-lg font-semibold mb-4">Direction Consistency by Sector</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {dci.sectors.map((sector) => (
              <div 
                key={sector.sector}
                className="bg-bg-tertiary rounded-lg p-4"
              >
                <h4 className="text-text-secondary text-sm capitalize mb-2">
                  {sector.sector}
                </h4>
                <div className="flex items-baseline gap-2">
                  <span 
                    className={`text-2xl font-bold ${
                      sector.dci > 0 ? 'text-accent-green' : 
                      sector.dci < 0 ? 'text-accent-red' : 'text-text-primary'
                    }`}
                  >
                    {sector.dci > 0 ? '+' : ''}{sector.dci.toFixed(1)}
                  </span>
                  <span className="text-text-secondary text-sm">
                    {sector.interpretation}
                  </span>
                </div>
                <div className="mt-2 h-2 bg-bg-primary rounded-full overflow-hidden flex">
                  <div 
                    className="bg-accent-green"
                    style={{ width: `${sector.positive_signal_mass}%` }}
                  />
                  <div 
                    className="bg-accent-red"
                    style={{ width: `${sector.negative_signal_mass}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
