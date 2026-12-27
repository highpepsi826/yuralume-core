import axios from 'axios'

const BASE = '/api/v1'

export interface FailoverTargetSpec {
  provider_id: string
  model_id?: string | null
  enabled: boolean
}

export interface LlmFailoverPolicy {
  enabled: boolean
  first_token_timeout_seconds: number
  local_first_token_timeout_seconds: number
  breaker_failure_threshold: number
  breaker_cooldown_seconds: number
  max_fallbacks: number
  global_chain: FailoverTargetSpec[]
  feature_chains: Record<string, FailoverTargetSpec[]>
  nsfw_chain: FailoverTargetSpec[]
}

export interface ImageFailoverPolicy {
  enabled: boolean
  retry_same_once: boolean
  timeout_seconds: number
  global_chain: string[]
  feature_chains: Record<string, string[]>
}

export interface FailoverBreakerSnapshot {
  key: string
  status: 'open' | 'half_open' | 'closed' | string
  consecutive_failures: number
  cooldown_remaining_seconds: number
  last_reason: string
  total_trips: number
}

export interface FailoverPolicyResponse {
  llm: LlmFailoverPolicy
  image: ImageFailoverPolicy
  available_providers: string[]
  available_image_profiles: string[]
  breakers: FailoverBreakerSnapshot[]
}

export interface UpdateFailoverPolicyRequest {
  llm: LlmFailoverPolicy
  image: ImageFailoverPolicy
}

export async function getFailoverPolicy(): Promise<FailoverPolicyResponse> {
  const { data } = await axios.get<FailoverPolicyResponse>(`${BASE}/system/failover-policy`)
  return data
}

export async function updateFailoverPolicy(
  payload: UpdateFailoverPolicyRequest,
): Promise<FailoverPolicyResponse> {
  const { data } = await axios.put<FailoverPolicyResponse>(`${BASE}/system/failover-policy`, payload)
  return data
}
