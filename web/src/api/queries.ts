// Data hooks: one per endpoint the pages read or change.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, asCm, unwrap, type Schemas } from "./client";

export type RecommendationFilters = {
  run?: string;
  action?: "scale_up" | "scale_down" | "hold" | "pause";
  cm?: number;
  attention?: boolean;
};

export function useMe(cmId: number | null) {
  return useQuery({
    queryKey: ["me", cmId],
    queryFn: async () => unwrap(await api.GET("/api/me", { params: asCm(cmId!) })),
    enabled: cmId !== null,
  });
}

export function useRuns(limit = 30) {
  return useQuery({
    queryKey: ["runs", limit],
    queryFn: async () => unwrap(await api.GET("/api/runs", { params: { query: { limit } } })),
    refetchInterval: 15_000, // the scheduler queues a run every tick
  });
}

export function useRecommendations(filters: RecommendationFilters = {}) {
  return useQuery({
    queryKey: ["recommendations", filters],
    queryFn: async () =>
      unwrap(await api.GET("/api/recommendations", { params: { query: { run: "latest", ...filters } } })),
  });
}

export function useCampaign(campaignId: string, days = 90) {
  return useQuery({
    queryKey: ["campaign", campaignId, days],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/campaigns/{campaign_id}", {
          params: { path: { campaign_id: campaignId }, query: { days } },
        }),
      ),
    placeholderData: (previous) => previous, // keep the chart up while another range loads
  });
}

export function useDecision() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (input: { id: number; decision: "accepted" | "rejected" }) =>
      unwrap(
        await api.POST("/api/recommendations/{rec_id}/decision", {
          params: { path: { rec_id: input.id } },
          body: { decision: input.decision },
        }),
      ),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["recommendations"] });
      client.invalidateQueries({ queryKey: ["campaign"] });
    },
  });
}

export function useResume() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (input: { campaignId: string; budget: number }) =>
      unwrap(
        await api.POST("/api/campaigns/{campaign_id}/resume", {
          params: { path: { campaign_id: input.campaignId } },
          body: { budget: input.budget },
        }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: ["campaign"] }),
  });
}

export function usePresets() {
  return useQuery({ queryKey: ["presets"], queryFn: async () => unwrap(await api.GET("/api/presets")), staleTime: Infinity });
}

export function useSaveStrategy(cmId: number | null) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: Schemas["StrategyIn"]) => unwrap(await api.PUT("/api/me/strategy", { params: asCm(cmId!), body })),
    onSuccess: (me) => client.setQueryData(["me", cmId], me),
  });
}

export function useRules(cmId: number | null) {
  return useQuery({
    queryKey: ["rules", cmId],
    queryFn: async () => unwrap(await api.GET("/api/rules", { params: asCm(cmId!) })),
    enabled: cmId !== null,
  });
}

/** Create (no id), update (id + changed fields) or delete (id + remove) one of the CM's rules. */
export function useRuleChange(cmId: number | null) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (change: { id?: number; body?: Schemas["RulePatch"]; remove?: boolean }) => {
      if (change.id === undefined) {
        return unwrap(await api.POST("/api/rules", { params: asCm(cmId!), body: change.body as Schemas["RuleIn"] }));
      }
      const path = { ...asCm(cmId!), path: { rule_id: change.id } };
      if (change.remove) {
        const { response } = await api.DELETE("/api/rules/{rule_id}", { params: path });
        if (!response.ok) throw new Error(`delete failed (${response.status})`); // 204 has no body to unwrap
        return null;
      }
      return unwrap(await api.PATCH("/api/rules/{rule_id}", { params: path, body: change.body ?? {} }));
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["rules", cmId] }),
  });
}

export function useAssessments() {
  return useQuery({ queryKey: ["llm", "assessments"], queryFn: async () => unwrap(await api.GET("/api/llm/assessments")) });
}

export function useLLMStats() {
  return useQuery({ queryKey: ["llm", "stats"], queryFn: async () => unwrap(await api.GET("/api/llm/stats")) });
}

export type Backtest = { seeds: number[]; days: number; results: Record<string, Record<string, number>> };

/** The latest backtest summary, or null if none has been run yet (the API answers 404). */
export function useBacktest() {
  return useQuery({
    queryKey: ["backtest"],
    queryFn: async () => {
      const result = await api.GET("/api/backtests/latest");
      return result.response.status === 404 ? null : (unwrap(result) as Backtest);
    },
  });
}
