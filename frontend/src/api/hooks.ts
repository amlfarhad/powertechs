/**
 * React Query hooks for data fetching
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from './client';
import type {
  TaskListResponse,
  TaskCreate,
  TaskPushResponse,
  Occupation,
  Industry,
  TechnologyTrend,
  Certification,
  WorkforceTransition,
  SkillGrowthResponse,
  PolicyCaveatResponse,
  MacroDecompResponse,
  DCIResponse,
  TaskBridgeResponse,
  EmergingSkillSummaryResponse,
  ComputationStatus,
  ETDGenerateRequest,
  ETDGenerateResponse,
  ETDTaskCandidate,
  ETDValidateResponse,
  ETDAcceptRequest,
  ETDAcceptResponse,
} from '@/types/api';

// =============================================================================
// Tasks
// =============================================================================

export function useTasks(sector?: string, page = 1, perPage = 50) {
  return useQuery({
    queryKey: ['tasks', sector, page, perPage],
    queryFn: () => {
      const params = new URLSearchParams();
      params.set('page', page.toString());
      params.set('per_page', perPage.toString());
      
      const path = sector 
        ? `/tasks/${sector}?${params}` 
        : `/tasks?${params}`;
      return api.get<TaskListResponse>(path);
    },
  });
}

export function usePushTasks() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (tasks: TaskCreate[]) =>
      api.post<TaskPushResponse>('/tasks/batch', { tasks }),
    onSuccess: () => {
      // Invalidate all task and analysis queries
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      queryClient.invalidateQueries({ queryKey: ['analysis'] });
    },
  });
}

export function useDeleteTask() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (taskId: number) =>
      api.delete<{ status: string; task_id: number }>(`/tasks/${taskId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      queryClient.invalidateQueries({ queryKey: ['analysis'] });
    },
  });
}

// =============================================================================
// Reference Data
// =============================================================================

export function useOccupations(sector?: string) {
  return useQuery({
    queryKey: ['occupations', sector],
    queryFn: () => {
      const path = sector ? `/occupations?sector=${sector}` : '/occupations';
      return api.get<Occupation[]>(path);
    },
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useIndustries(sector?: string) {
  return useQuery({
    queryKey: ['industries', sector],
    queryFn: () => {
      const path = sector ? `/industries?sector=${sector}` : '/industries';
      return api.get<Industry[]>(path);
    },
    staleTime: 5 * 60 * 1000,
  });
}

export function useTechTrends() {
  return useQuery({
    queryKey: ['tech-trends'],
    queryFn: () => api.get<TechnologyTrend[]>('/tech-trends'),
    staleTime: 5 * 60 * 1000,
  });
}

export function useCertifications(sector?: string) {
  return useQuery({
    queryKey: ['certifications', sector],
    queryFn: () => {
      const path = sector ? `/certifications?sector=${sector}` : '/certifications';
      return api.get<Certification[]>(path);
    },
    staleTime: 5 * 60 * 1000,
  });
}

export function useTransitions(archetype?: string) {
  return useQuery({
    queryKey: ['transitions', archetype],
    queryFn: () => {
      const path = archetype ? `/transitions?archetype=${archetype}` : '/transitions';
      return api.get<WorkforceTransition[]>(path);
    },
    staleTime: 5 * 60 * 1000,
  });
}

// =============================================================================
// Analysis Results
// =============================================================================

export function useSkillGrowth(sector?: string) {
  return useQuery({
    queryKey: ['analysis', 'skill-growth', sector],
    queryFn: () => {
      const path = sector 
        ? `/analysis/skill-growth?sector=${sector}` 
        : '/analysis/skill-growth';
      return api.get<SkillGrowthResponse>(path);
    },
  });
}

export function usePolicyCaveat(sector?: string) {
  return useQuery({
    queryKey: ['analysis', 'policy-caveat', sector],
    queryFn: () => {
      const path = sector
        ? `/analysis/policy-caveat?sector=${sector}`
        : '/analysis/policy-caveat';
      return api.get<PolicyCaveatResponse>(path);
    },
  });
}

export function useMacroDecomp(sector: string) {
  return useQuery({
    queryKey: ['analysis', 'macro-decomp', sector],
    queryFn: () => api.get<MacroDecompResponse>(`/analysis/macro-decomp/${sector}`),
    enabled: !!sector,
  });
}

export function useDCI() {
  return useQuery({
    queryKey: ['analysis', 'dci'],
    queryFn: () => api.get<DCIResponse>('/analysis/dci'),
  });
}

export function useTaskBridge(sector: string) {
  return useQuery({
    queryKey: ['analysis', 'task-bridge', sector],
    queryFn: () => api.get<TaskBridgeResponse>(`/analysis/task-bridge/${sector}`),
    enabled: !!sector,
  });
}

export function useEmergingSkillSummary(sector?: string) {
  return useQuery({
    queryKey: ['analysis', 'emerging-skills', sector],
    queryFn: () => {
      const path = sector
        ? `/analysis/emerging-skills?sector=${sector}`
        : '/analysis/emerging-skills';
      return api.get<EmergingSkillSummaryResponse>(path);
    },
  });
}

export function useComputationStatus() {
  return useQuery({
    queryKey: ['analysis', 'status'],
    queryFn: () => api.get<ComputationStatus>('/analysis/status'),
    refetchInterval: (query) => {
      const data = query.state.data;
      // Poll every 2 seconds while computing
      return data?.status === 'running' ? 2000 : false;
    },
  });
}

export function useTriggerRecompute() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: () => api.post<ComputationStatus>('/admin/recompute', {}),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['analysis'] });
    },
  });
}

// =============================================================================
// ETD Generation
// =============================================================================

export function useGenerateTasks() {
  return useMutation({
    mutationFn: (request: ETDGenerateRequest) =>
      api.post<ETDGenerateResponse>('/etd/generate', request),
  });
}

export function useValidateTasks() {
  return useMutation({
    mutationFn: (tasks: ETDTaskCandidate[]) =>
      api.post<ETDValidateResponse>('/etd/validate', { tasks }),
  });
}

export function useAcceptETDSkills() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (request: ETDAcceptRequest) =>
      api.post<ETDAcceptResponse>('/etd/accept', request),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      queryClient.invalidateQueries({ queryKey: ['analysis'] });
    },
  });
}
