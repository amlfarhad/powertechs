/**
 * Stale data indicator badge
 */
interface StaleIndicatorProps {
  isStale: boolean;
  computedAt?: string;
}

export function StaleIndicator({ isStale, computedAt }: StaleIndicatorProps) {
  if (!isStale) {
    return null;
  }
  
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-amber-500/20 text-amber-300 border border-amber-500/30">
      Stale data
      {computedAt && (
        <span className="ml-1 text-amber-400/60">
          (from {new Date(computedAt).toLocaleDateString()})
        </span>
      )}
    </span>
  );
}
