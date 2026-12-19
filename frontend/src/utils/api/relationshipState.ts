import axios from 'axios'

const BASE = '/api/v1'

export interface RelationshipStateResponse {
  character_id: string
  operator_id: string
  has_state: boolean
  current_relationship_label: string
  current_tone_distance: string
  current_familiarity_boundary: string
  current_living_arrangement: string
  evolution_summary: string
  evidence_note: string
  source: 'auto_dream' | 'user_manual' | string
  manual_lock: boolean
  version: number
  last_evaluated_at: string | null
  last_updated_at: string | null
}

export interface RelationshipStatePatch {
  current_relationship_label?: string
  current_tone_distance?: string
  current_familiarity_boundary?: string
  current_living_arrangement?: string
  evolution_summary?: string
  manual_lock?: boolean
  reset_to_origin?: boolean
}

export interface RelationshipStateEvaluateResponse {
  updated: boolean
  reason: string
  state: RelationshipStateResponse
}

function stateUrl(characterId: string): string {
  return `${BASE}/characters/${encodeURIComponent(characterId)}/relationship-state`
}

export async function getRelationshipState(
  characterId: string,
): Promise<RelationshipStateResponse> {
  const { data } = await axios.get<RelationshipStateResponse>(stateUrl(characterId))
  return data
}

export async function updateRelationshipState(
  characterId: string,
  payload: RelationshipStatePatch,
): Promise<RelationshipStateResponse> {
  const { data } = await axios.patch<RelationshipStateResponse>(
    stateUrl(characterId),
    payload,
  )
  return data
}

export async function evaluateRelationshipState(
  characterId: string,
): Promise<RelationshipStateEvaluateResponse> {
  const { data } = await axios.post<RelationshipStateEvaluateResponse>(
    `${stateUrl(characterId)}/evaluate`,
  )
  return data
}
