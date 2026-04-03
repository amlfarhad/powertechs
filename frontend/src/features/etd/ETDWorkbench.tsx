/**
 * ETD Workbench - Dynamic PowerTechsOS
 *
 * Generate emerging skills using an industry-first ETD pipeline.
 * GPT-4o-mini generates task evidence, GPT-4o validates it against
 * industry-relevant O*NET task families, and the platform groups the
 * validated evidence into notebook-style analyzed skills.
 */
import { useState, useRef, useCallback } from 'react';
import { AlertTriangle, Check, Loader2, Zap, ShieldAlert, ShieldCheck } from 'lucide-react';
import {
  useTechTrends,
  useIndustries,
  useGenerateTasks,
  useValidateTasks,
  useAcceptETDSkills,
} from '../../api/hooks';
import type { ETDGeneratedSkill, ETDTaskCandidate } from '../../types/api';

const BLOCKLIST_PATTERNS: RegExp[] = [
  /ignore\s+(all\s+)?previous/i,
  /you\s+are\s+(now|a)\s/i,
  /system\s*prompt/i,
  /\bact\s+as\b/i,
  /\bpretend\s/i,
  /<script/i,
  /javascript:/i,
  /eval\s*\(/i,
  /;\s*DROP\s/i,
  /UNION\s+SELECT/i,
  /\b(fuck|shit|damn|bitch)\b/i,
  /sk-[a-zA-Z0-9]{20,}/,
  /(.)\1{5,}/,
];

const MAX_INPUT_LENGTH = 80;
const MIN_INPUT_LENGTH = 3;
const ALLOWED_CHARS = /^[a-zA-Z0-9\s&\-—/,.()'+]+$/;
const RATE_LIMIT_WINDOW_MS = 60_000;
const MAX_REQUESTS_PER_WINDOW = 5;

interface ValidationResult {
  valid: boolean;
  reason: string;
}

interface IndustryOption {
  code: string;
  name: string;
  label: string;
}

interface TaskRow {
  id: string;
  task: ETDTaskCandidate;
  taskFingerprint: string | null;
  selected: boolean;
  validated: boolean;
  scores: Record<string, number>;
  overall_score: number;
  feedback: string | null;
}

function sanitize(value: string): string {
  return value
    .replace(/[^\x20-\x7E]/g, '')
    .replace(/\s{2,}/g, ' ')
    .trim()
    .slice(0, MAX_INPUT_LENGTH);
}

function validateInput(value: string, fieldName: string): ValidationResult {
  const trimmed = value.trim();
  if (trimmed.length < MIN_INPUT_LENGTH) {
    return { valid: false, reason: `${fieldName} must be at least ${MIN_INPUT_LENGTH} characters.` };
  }
  if (trimmed.length > MAX_INPUT_LENGTH) {
    return { valid: false, reason: `${fieldName} cannot exceed ${MAX_INPUT_LENGTH} characters.` };
  }
  if (!ALLOWED_CHARS.test(trimmed)) {
    return { valid: false, reason: `${fieldName} contains unsupported characters.` };
  }
  for (const pattern of BLOCKLIST_PATTERNS) {
    if (pattern.test(trimmed)) {
      return { valid: false, reason: `${fieldName} contains disallowed content.` };
    }
  }
  return { valid: true, reason: '' };
}

function findMatchingIndustry(value: string, industries: IndustryOption[]): IndustryOption | null {
  const normalized = value.trim().toLowerCase();
  if (!normalized) return null;
  return (
    industries.find((industry) =>
      industry.code.toLowerCase() === normalized ||
      industry.name.toLowerCase() === normalized ||
      industry.label.toLowerCase() === normalized
    ) ?? null
  );
}

function validateKnownIndustry(value: string, industries: IndustryOption[]): ValidationResult {
  const base = validateInput(value, 'Industry');
  if (!base.valid) return base;
  if (!findMatchingIndustry(value, industries)) {
    return { valid: false, reason: 'Select a known industry from the dropdown.' };
  }
  return { valid: true, reason: '' };
}

function validateKnownTrend(value: string, trends: string[]): ValidationResult {
  const base = validateInput(value, 'Technology Trend');
  if (!base.valid) return base;
  const normalized = value.trim().toLowerCase();
  if (!trends.some((trend) => trend.toLowerCase() === normalized)) {
    return { valid: false, reason: 'Select a known technology trend from the dropdown.' };
  }
  return { valid: true, reason: '' };
}

export default function ETDWorkbench() {
  const { data: techTrends } = useTechTrends();
  const { data: industries } = useIndustries();

  const generateMutation = useGenerateTasks();
  const validateMutation = useValidateTasks();
  const acceptMutation = useAcceptETDSkills();

  const [industryInput, setIndustryInput] = useState('');
  const [selectedIndustryCode, setSelectedIndustryCode] = useState<string | null>(null);
  const [trendInput, setTrendInput] = useState('');
  const [selectedTrendName, setSelectedTrendName] = useState<string | null>(null);
  const [taskCount, setTaskCount] = useState<number>(8);

  const [trendDropdownOpen, setTrendDropdownOpen] = useState(false);
  const [industryDropdownOpen, setIndustryDropdownOpen] = useState(false);
  const [countDropdownOpen, setCountDropdownOpen] = useState(false);

  const [industryValidation, setIndustryValidation] = useState<ValidationResult>({ valid: true, reason: '' });
  const [trendValidation, setTrendValidation] = useState<ValidationResult>({ valid: true, reason: '' });

  const [rateLimited, setRateLimited] = useState(false);
  const requestTimestamps = useRef<number[]>([]);

  const [tasks, setTasks] = useState<TaskRow[]>([]);
  const [generatedSkills, setGeneratedSkills] = useState<ETDGeneratedSkill[]>([]);
  const [selectedSkillIds, setSelectedSkillIds] = useState<number[]>([]);
  const [expandedSkillIds, setExpandedSkillIds] = useState<number[]>([]);
  const [pushed, setPushed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const knownTrends = techTrends?.map((trend) => trend.name) ?? [];
  const knownIndustries: IndustryOption[] = industries?.map((industry) => ({
    code: industry.naics_code,
    name: industry.name,
    label: `${industry.naics_code} - ${industry.name}`,
  })) ?? [];
  const countOptions = [4, 6, 8, 10, 12];

  const filteredIndustries = knownIndustries.filter((industry) =>
    industry.name.toLowerCase().includes(industryInput.toLowerCase()) ||
    industry.code.includes(industryInput) ||
    industry.label.toLowerCase().includes(industryInput.toLowerCase())
  ).slice(0, 10);

  const filteredTrends = knownTrends.filter((trend) =>
    trend.toLowerCase().includes(trendInput.toLowerCase())
  ).slice(0, 10);

  const isKnownIndustry = Boolean(selectedIndustryCode);
  const isKnownTrend = Boolean(selectedTrendName);

  const selectedSkills = generatedSkills.filter((skill) => selectedSkillIds.includes(skill.cluster_id));
  const selectedCount = selectedSkills.length;
  const showTrendDropdown = trendDropdownOpen && filteredTrends.length > 0;
  const showIndustryDropdown = industryDropdownOpen && filteredIndustries.length > 0;
  const showCountDropdown = countDropdownOpen;

  const canGenerate =
    Boolean(selectedIndustryCode) &&
    Boolean(selectedTrendName) &&
    industryValidation.valid &&
    trendValidation.valid &&
    !rateLimited;

  const checkRateLimit = useCallback((): boolean => {
    const now = Date.now();
    requestTimestamps.current = requestTimestamps.current.filter((timestamp) => now - timestamp < RATE_LIMIT_WINDOW_MS);
    if (requestTimestamps.current.length >= MAX_REQUESTS_PER_WINDOW) {
      setRateLimited(true);
      setTimeout(() => setRateLimited(false), RATE_LIMIT_WINDOW_MS);
      return false;
    }
    requestTimestamps.current.push(now);
    return true;
  }, []);

  const handleIndustryChange = (value: string) => {
    const sanitized = sanitize(value);
    setIndustryInput(sanitized);
    setIndustryDropdownOpen(sanitized.length > 0);

    const match = findMatchingIndustry(sanitized, knownIndustries);
    setSelectedIndustryCode(match?.code ?? null);

    if (sanitized.length >= MIN_INPUT_LENGTH) {
      setIndustryValidation(validateKnownIndustry(sanitized, knownIndustries));
    } else {
      setIndustryValidation({ valid: true, reason: '' });
    }
  };

  const handleTrendChange = (value: string) => {
    const sanitized = sanitize(value);
    setTrendInput(sanitized);
    setTrendDropdownOpen(sanitized.length > 0);

    const normalized = sanitized.trim().toLowerCase();
    const exactTrend = knownTrends.find((trend) => trend.toLowerCase() === normalized) ?? null;
    setSelectedTrendName(exactTrend);

    if (sanitized.length >= MIN_INPUT_LENGTH) {
      setTrendValidation(validateKnownTrend(sanitized, knownTrends));
    } else {
      setTrendValidation({ valid: true, reason: '' });
    }
  };

  const selectIndustry = (industry: IndustryOption) => {
    setIndustryInput(industry.label);
    setSelectedIndustryCode(industry.code);
    setIndustryDropdownOpen(false);
    setIndustryValidation({ valid: true, reason: '' });
  };

  const selectTrend = (trend: string) => {
    setTrendInput(trend);
    setSelectedTrendName(trend);
    setTrendDropdownOpen(false);
    setTrendValidation({ valid: true, reason: '' });
  };

  const selectCount = (count: number) => {
    setTaskCount(count);
    setCountDropdownOpen(false);
  };

  const handleGenerate = async () => {
    if (!canGenerate || !selectedIndustryCode || !selectedTrendName) return;
    if (!checkRateLimit()) return;

    setError(null);
    setTasks([]);
    setGeneratedSkills([]);
    setSelectedSkillIds([]);
    setExpandedSkillIds([]);
    setPushed(false);

    try {
      const result = await generateMutation.mutateAsync({
        industry_naics: selectedIndustryCode,
        trend_name: selectedTrendName,
        count: taskCount,
      });

      const taskRows: TaskRow[] = result.tasks.map((task, index) => ({
        id: `task-${index}-${Date.now()}`,
        task,
        taskFingerprint: null,
        selected: true,
        validated: false,
        scores: {},
        overall_score: 0,
        feedback: null,
      }));

      setTasks(taskRows);

      const validationResult = await validateMutation.mutateAsync(result.tasks);
      setGeneratedSkills(validationResult.skills);
      setSelectedSkillIds(validationResult.skills.map((skill) => skill.cluster_id));
      setExpandedSkillIds(validationResult.skills.slice(0, 2).map((skill) => skill.cluster_id));

      setTasks((previous) => previous.map((row, index) => {
        const validation = validationResult.results[index];
        if (!validation) return row;
        return {
          ...row,
          taskFingerprint: validation.task_fingerprint,
          validated: true,
          selected: validation.passed,
          scores: validation.scores,
          overall_score: validation.overall_score,
          feedback: validation.feedback,
        };
      }));
    } catch (err: any) {
      setError(err.message || 'Failed to generate skills');
    }
  };

  const toggleSkill = (clusterId: number) => {
    setSelectedSkillIds((previous) =>
      previous.includes(clusterId) ? previous.filter((id) => id !== clusterId) : [...previous, clusterId]
    );
  };

  const toggleAll = () => {
    const allSelected = generatedSkills.length > 0 && selectedSkillIds.length === generatedSkills.length;
    setSelectedSkillIds(allSelected ? [] : generatedSkills.map((skill) => skill.cluster_id));
  };

  const toggleEvidence = (clusterId: number) => {
    setExpandedSkillIds((previous) =>
      previous.includes(clusterId) ? previous.filter((id) => id !== clusterId) : [...previous, clusterId]
    );
  };

  const handlePush = async () => {
    const selectedFingerprints = new Set(
      selectedSkills.flatMap((skill) => skill.evidence.map((item) => item.task_fingerprint))
    );
    const selectedTasks = tasks.filter(
      (row) => row.taskFingerprint && selectedFingerprints.has(row.taskFingerprint)
    );
    if (selectedTasks.length === 0) return;

    try {
      await acceptMutation.mutateAsync({
        tasks: selectedTasks.map((row) => ({
          task_fingerprint: row.taskFingerprint!,
          task: { ...row.task, validated: true },
          scores: row.scores,
          overall_score: row.overall_score,
          feedback: row.feedback,
        })),
        skills: selectedSkills.map((skill) => ({
          cluster_id: skill.cluster_id,
          skill_name: skill.skill_name,
          raw_skill_name: skill.raw_skill_name ?? skill.skill_name,
          top_keywords: skill.top_keywords,
          average_score: skill.average_score,
          evidence_fingerprints: skill.evidence.map((item) => item.task_fingerprint),
        })),
      });
      setPushed(true);
    } catch (err: any) {
      setError(err.message || 'Failed to push skills');
    }
  };

  const isGenerating = generateMutation.isPending;
  const isValidating = validateMutation.isPending;
  const isPushing = acceptMutation.isPending;

  return (
    <div className="fade-in" style={{ paddingBottom: 40 }}>
      <div className="page-header" style={{ marginBottom: 32 }}>
        <div style={{ fontSize: '0.72rem', color: 'var(--teal)', textTransform: 'uppercase', letterSpacing: '1.5px', fontWeight: 600, marginBottom: 12 }}>Live Intelligence</div>
        <h1 style={{ fontFamily: 'var(--serif)', fontSize: 'clamp(1.8rem, 3vw, 2.4rem)', fontWeight: 400, marginBottom: 12 }}>Generate Emerging Skills</h1>
        <p style={{ fontSize: '0.92rem', color: 'var(--ink-3)', lineHeight: 1.7, maxWidth: 760 }}>
          Select an industry and a technology trend to generate emerging skills. GPT-4o-mini generates supporting task evidence across representative role families, GPT-4o validates that evidence against industry-relevant O*NET task families, and the platform groups the validated evidence into notebook-style analyzed skills.
        </p>
      </div>

      <div className="glass-static etd-form-panel" style={{ padding: 28, marginBottom: 24 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 20, marginBottom: 20 }}>
          <div className={`etd-field${showIndustryDropdown ? ' etd-field-open' : ''}`}>
            <label style={{ fontSize: '0.72rem', color: 'var(--ink-4)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
              Industry (NAICS)
              {isKnownIndustry && <ShieldCheck size={12} style={{ color: 'var(--green)' }} />}
            </label>
            <input
              className="etd-input"
              placeholder="e.g., 2211 - Electric Power Generation..."
              value={industryInput}
              onChange={(e) => handleIndustryChange(e.target.value)}
              onFocus={() => { if (filteredIndustries.length > 0) setIndustryDropdownOpen(true); }}
              onBlur={() => setTimeout(() => setIndustryDropdownOpen(false), 200)}
              maxLength={MAX_INPUT_LENGTH}
              style={!industryValidation.valid ? { borderColor: 'var(--red)' } : undefined}
            />
            {!industryValidation.valid && (
              <div style={{ fontSize: '0.75rem', color: 'var(--red)', marginTop: 6, display: 'flex', alignItems: 'center', gap: 4 }}>
                <ShieldAlert size={12} /> {industryValidation.reason}
              </div>
            )}
            {showIndustryDropdown && (
              <div className="etd-dropdown">
                {filteredIndustries.map((industry) => (
                  <div key={industry.code} className="etd-dropdown-item" onClick={() => selectIndustry(industry)}>
                    <span style={{ fontWeight: 600 }}>{industry.code}</span>
                    <span style={{ color: 'var(--ink-4)', marginLeft: 8 }}>{industry.name}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className={`etd-field${showTrendDropdown ? ' etd-field-open' : ''}`}>
            <label style={{ fontSize: '0.72rem', color: 'var(--ink-4)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
              Technology Trend
              {isKnownTrend && <ShieldCheck size={12} style={{ color: 'var(--green)' }} />}
            </label>
            <input
              className="etd-input"
              placeholder="e.g., Digital Twins, Hydrogen..."
              value={trendInput}
              onChange={(e) => handleTrendChange(e.target.value)}
              onFocus={() => { if (filteredTrends.length > 0) setTrendDropdownOpen(true); }}
              onBlur={() => setTimeout(() => setTrendDropdownOpen(false), 200)}
              maxLength={MAX_INPUT_LENGTH}
              style={!trendValidation.valid ? { borderColor: 'var(--red)' } : undefined}
            />
            {!trendValidation.valid && (
              <div style={{ fontSize: '0.75rem', color: 'var(--red)', marginTop: 6, display: 'flex', alignItems: 'center', gap: 4 }}>
                <ShieldAlert size={12} /> {trendValidation.reason}
              </div>
            )}
            {showTrendDropdown && (
              <div className="etd-dropdown">
                {filteredTrends.map((trend) => (
                  <div key={trend} className="etd-dropdown-item" onClick={() => selectTrend(trend)}>
                    {trend}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className={`etd-field${showCountDropdown ? ' etd-field-open' : ''}`}>
            <label style={{ fontSize: '0.72rem', color: 'var(--ink-4)', textTransform: 'uppercase', letterSpacing: '1px', fontWeight: 600, marginBottom: 8, display: 'block' }}>
              Skill Count
            </label>
            <div className="etd-select-shell">
              <button
                type="button"
                className="etd-input etd-select-trigger"
                onClick={() => setCountDropdownOpen((open) => !open)}
                onBlur={() => setTimeout(() => setCountDropdownOpen(false), 200)}
                aria-haspopup="listbox"
                aria-expanded={showCountDropdown}
              >
                {taskCount} skills
              </button>
              {showCountDropdown && (
                <div className="etd-dropdown" role="listbox" aria-label="Skill Count options">
                  {countOptions.map((count) => (
                    <div
                      key={count}
                      className={`etd-dropdown-item${taskCount === count ? ' etd-dropdown-item-active' : ''}`}
                      onMouseDown={(e) => e.preventDefault()}
                      onClick={() => selectCount(count)}
                    >
                      {count} skills
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16, padding: '10px 14px', background: 'rgba(0,0,0,0.02)', borderRadius: 'var(--radius-xs)', fontSize: '0.75rem' }}>
          <span style={{ color: 'var(--ink-5)' }}>Input guardrails:</span>
          <span style={{ color: industryInput.trim().length > 0 && industryValidation.valid ? 'var(--green)' : 'var(--ink-5)' }}>
            {industryInput.trim().length > 0 && industryValidation.valid ? '✓' : '○'} Industry {isKnownIndustry ? '(verified)' : ''}
          </span>
          <span style={{ color: trendInput.trim().length > 0 && trendValidation.valid ? 'var(--green)' : 'var(--ink-5)' }}>
            {trendInput.trim().length > 0 && trendValidation.valid ? '✓' : '○'} Technology {isKnownTrend ? '(verified)' : ''}
          </span>
          <span style={{ color: rateLimited ? 'var(--red)' : 'var(--ink-5)' }}>
            {rateLimited ? '✗ Rate limited' : `${MAX_REQUESTS_PER_WINDOW - requestTimestamps.current.filter((timestamp) => Date.now() - timestamp < RATE_LIMIT_WINDOW_MS).length}/${MAX_REQUESTS_PER_WINDOW} requests`}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <button className="btn-primary" onClick={handleGenerate} disabled={!canGenerate || isGenerating || isValidating}>
            {isGenerating || isValidating ? (
              <><Loader2 size={14} style={{ animation: 'spin 1s linear infinite', marginRight: 6, display: 'inline-block' }} /> {isGenerating ? 'Generating...' : 'Validating...'}</>
            ) : (
              <><Zap size={14} style={{ marginRight: 6, display: 'inline-block' }} /> Generate Emerging Skills</>
            )}
          </button>

          <div style={{ display: 'flex', gap: 12, fontSize: '0.78rem' }}>
            <span style={{ color: isGenerating ? 'var(--gold)' : tasks.length > 0 ? 'var(--green)' : 'var(--ink-5)' }}>
              {isGenerating ? '⟳ GPT-4o-mini generating evidence...' : tasks.length > 0 ? `✓ ${tasks.length} tasks generated` : '○ Generator'}
            </span>
            <span style={{ color: 'var(--ink-5)' }}>→</span>
            <span style={{ color: isValidating ? 'var(--gold)' : generatedSkills.length > 0 ? 'var(--green)' : 'var(--ink-5)' }}>
              {isValidating ? '⟳ GPT-4o validating...' : generatedSkills.length > 0 ? `✓ ${generatedSkills.length} skills grouped` : '○ Skill grouping'}
            </span>
          </div>
        </div>

        {error && (
          <div style={{ marginTop: 16, padding: 14, background: 'var(--red-soft)', borderRadius: 'var(--radius-xs)', display: 'flex', alignItems: 'center', gap: 8 }}>
            <AlertTriangle size={16} style={{ color: 'var(--red)' }} />
            <span style={{ fontSize: '0.82rem', color: 'var(--red)' }}>{error}</span>
          </div>
        )}

        {rateLimited && (
          <div style={{ marginTop: 16, padding: 14, background: 'var(--gold-soft)', borderRadius: 'var(--radius-xs)', display: 'flex', alignItems: 'center', gap: 8 }}>
            <ShieldAlert size={16} style={{ color: 'var(--gold)' }} />
            <span style={{ fontSize: '0.82rem', color: 'var(--gold)' }}>Rate limit reached. Maximum {MAX_REQUESTS_PER_WINDOW} requests per minute.</span>
          </div>
        )}
      </div>

      {generatedSkills.length > 0 && (
        <div className="glass-static" style={{ padding: 0, overflow: 'hidden', borderRadius: 'var(--radius)' }}>
          <div style={{ padding: '20px 24px', borderBottom: '1px solid var(--glass-border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem' }}>Generated Emerging Skills</h3>
              <p style={{ fontSize: '0.78rem', color: 'var(--ink-4)', marginTop: 2 }}>{selectedCount} of {generatedSkills.length} skills selected for push</p>
            </div>
            <div style={{ display: 'flex', gap: 10 }}>
              <button className="btn-ghost" onClick={toggleAll}>Toggle All</button>
              <button className="btn-primary" onClick={handlePush} disabled={selectedCount === 0 || pushed || isPushing}>
                {isPushing ? <><Loader2 size={14} style={{ animation: 'spin 1s linear infinite' }} /> Pushing...</> : pushed ? '✓ Pushed to Platform' : `Push ${selectedCount} Skills`}
              </button>
            </div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            {generatedSkills.map((skill) => {
              const selected = selectedSkillIds.includes(skill.cluster_id);
              const expanded = expandedSkillIds.includes(skill.cluster_id);
              return (
                <div key={skill.cluster_id} style={{ padding: '18px 24px', borderBottom: '1px solid var(--glass-border)', opacity: selected ? 1 : 0.58 }}>
                  <div style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
                    <div
                      onClick={() => toggleSkill(skill.cluster_id)}
                      style={{
                        width: 22, height: 22, borderRadius: 6, cursor: 'pointer',
                        border: selected ? '2px solid var(--teal)' : '2px solid var(--glass-border)',
                        background: selected ? 'var(--teal-soft)' : 'transparent',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        flexShrink: 0, marginTop: 2,
                      }}
                    >
                      {selected && <Check size={14} style={{ color: 'var(--teal)' }} />}
                    </div>
                    <div style={{ flex: 1 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' }}>
                        <div>
                          <h4 style={{ fontFamily: 'var(--serif)', fontSize: '1.05rem', marginBottom: 6 }}>{skill.skill_name}</h4>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                            {skill.top_keywords.map((keyword) => (
                              <span key={keyword} className="badge badge-muted">{keyword}</span>
                            ))}
                            {skill.unmapped && <span className="badge badge-gold">Notebook style generated</span>}
                          </div>
                        </div>
                        <div style={{ textAlign: 'right', minWidth: 140 }}>
                          <div style={{ fontSize: '0.78rem', color: 'var(--ink-4)' }}>{skill.task_count} supporting tasks</div>
                          <div style={{ fontSize: '0.86rem', color: 'var(--teal)', fontWeight: 600, marginTop: 4 }}>{skill.average_score.toFixed(1)} avg score</div>
                        </div>
                      </div>
                      <div style={{ marginTop: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
                        <p style={{ fontSize: '0.78rem', color: 'var(--ink-4)' }}>
                          Emerging skill first; validated task statements remain as supporting evidence for auditability and accuracy.
                        </p>
                        <button className="btn-ghost" onClick={() => toggleEvidence(skill.cluster_id)}>
                          {expanded ? 'Hide Evidence' : 'Show Evidence'}
                        </button>
                      </div>
                      {expanded && (
                        <div style={{ marginTop: 14, display: 'grid', gap: 10 }}>
                          {skill.evidence.map((item, index) => (
                            <div key={`${skill.cluster_id}-${index}`} style={{ padding: '12px 14px', background: 'rgba(0,0,0,0.02)', borderRadius: 'var(--radius-xs)', border: '1px solid rgba(0,0,0,0.04)' }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, marginBottom: 6 }}>
                                <span style={{ fontSize: '0.72rem', color: 'var(--ink-4)', textTransform: 'uppercase', letterSpacing: '0.6px' }}>
                                  {item.domain_source} {item.time_horizon ? `· ${item.time_horizon}` : ''}
                                </span>
                                <span style={{ fontSize: '0.75rem', color: 'var(--teal)', fontWeight: 600 }}>
                                  {item.overall_score.toFixed(1)}
                                </span>
                              </div>
                              <p style={{ fontSize: '0.84rem', lineHeight: 1.55 }}>{item.task_statement}</p>
                              {item.feedback && (
                                <p style={{ fontSize: '0.72rem', color: 'var(--ink-4)', marginTop: 6 }}>Reviewer note: {item.feedback}</p>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {tasks.length > 0 && generatedSkills.length === 0 && !isGenerating && !isValidating && (
        <div className="glass-static" style={{ padding: 32, textAlign: 'center', marginBottom: 24 }}>
          <AlertTriangle size={28} style={{ color: 'var(--gold)', marginBottom: 16 }} />
          <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.15rem', color: 'var(--ink-2)', marginBottom: 8 }}>No Skills Passed Validation</h3>
          <p style={{ fontSize: '0.82rem', color: 'var(--ink-4)', maxWidth: 560, margin: '0 auto', lineHeight: 1.7 }}>
            The generated task evidence for this industry and technology pairing did not clear the validation threshold strongly enough to produce publishable emerging skills. Try a different industry or trend selection.
          </p>
        </div>
      )}

      {tasks.length === 0 && generatedSkills.length === 0 && !isGenerating && !isValidating && (
        <div className="glass-static" style={{ padding: 40, textAlign: 'center' }}>
          <Zap size={32} style={{ color: 'var(--ink-5)', marginBottom: 16 }} />
          <h3 style={{ fontFamily: 'var(--serif)', fontSize: '1.2rem', color: 'var(--ink-3)', marginBottom: 8 }}>Ready to Generate</h3>
          <p style={{ fontSize: '0.85rem', color: 'var(--ink-4)', maxWidth: 560, margin: '0 auto', lineHeight: 1.7 }}>
            Select a canonical industry and technology trend above.<br />
            <strong>1.</strong> GPT-4o-mini generates supporting task evidence across representative role families<br />
            <strong>2.</strong> GPT-4o validates each task against industry-relevant O*NET task families<br />
            <strong>3.</strong> The platform groups validated evidence into emerging skills for you to review and push
          </p>
        </div>
      )}
    </div>
  );
}
