/**
 * Recomputing banner shown when analysis is being recalculated
 */
import { RefreshCw } from 'lucide-react';
import { useComputationStatus } from '@/api/hooks';

export function RecomputingBanner() {
  const { data: status } = useComputationStatus();
  
  if (!status || status.status !== 'running') {
    return null;
  }
  
  return (
    <div className="bg-amber-500/20 border border-amber-500/50 rounded-lg p-3 mb-4 flex items-center gap-3">
      <RefreshCw className="w-5 h-5 text-amber-500 animate-spin" />
      <div className="flex-1">
        <span className="text-amber-200 font-medium">
          Recomputing analysis
        </span>
        {status.current_step && (
          <span className="text-amber-300/70 ml-2">
            - {status.current_step}
          </span>
        )}
      </div>
      {status.progress !== null && (
        <div className="flex items-center gap-2">
          <div className="w-24 h-2 bg-amber-900/50 rounded-full overflow-hidden">
            <div 
              className="h-full bg-amber-500 transition-all duration-300"
              style={{ width: `${status.progress}%` }}
            />
          </div>
          <span className="text-amber-300 text-sm">{status.progress}%</span>
        </div>
      )}
    </div>
  );
}
