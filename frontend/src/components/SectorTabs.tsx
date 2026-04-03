/**
 * Sector selector tabs
 */
interface SectorTabsProps {
  selected: string;
  onChange: (sector: string) => void;
  includeAll?: boolean;
}

const SECTORS = [
  { id: 'transport', label: 'Transportation' },
  { id: 'energy', label: 'Energy' },
  { id: 'construction', label: 'Construction' },
];

export function SectorTabs({ selected, onChange, includeAll = false }: SectorTabsProps) {
  const tabs = includeAll 
    ? [{ id: 'all', label: 'All Sectors' }, ...SECTORS]
    : SECTORS;
  
  return (
    <div className="flex gap-1 bg-bg-secondary rounded-lg p-1">
      {tabs.map((sector) => (
        <button
          key={sector.id}
          onClick={() => onChange(sector.id)}
          className={`
            px-4 py-2 rounded-md text-sm font-medium transition-colors
            ${selected === sector.id
              ? 'bg-accent-blue text-white'
              : 'text-text-secondary hover:text-text-primary hover:bg-bg-tertiary'
            }
          `}
        >
          {sector.label}
        </button>
      ))}
    </div>
  );
}
