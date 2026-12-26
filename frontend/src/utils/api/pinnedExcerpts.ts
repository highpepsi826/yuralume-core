import axios from 'axios'

const BASE = '/api/v1'

export interface PinnedExcerptItem {
  id: string
  content: string
  source_message_id: string | null
  content_mode: 'normal' | 'nsfw' | string
  created_at: string
}

export interface PinnedExcerptsListResponse {
  character_id: string
  max_items: number
  max_chars: number
  items: PinnedExcerptItem[]
}

export interface CreatePinnedExcerptPayload {
  content: string
  source_message_id?: string | null
}

function baseUrl(characterId: string): string {
  return `${BASE}/characters/${encodeURIComponent(characterId)}/pinned-excerpts`
}

export async function listPinnedExcerpts(
  characterId: string,
): Promise<PinnedExcerptsListResponse> {
  const { data } = await axios.get<PinnedExcerptsListResponse>(baseUrl(characterId))
  return data
}

export async function createPinnedExcerpt(
  characterId: string,
  payload: CreatePinnedExcerptPayload,
): Promise<PinnedExcerptsListResponse> {
  const { data } = await axios.post<PinnedExcerptsListResponse>(baseUrl(characterId), payload)
  return data
}

export async function deletePinnedExcerpt(
  characterId: string,
  excerptId: string,
): Promise<PinnedExcerptsListResponse> {
  const { data } = await axios.delete<PinnedExcerptsListResponse>(
    `${baseUrl(characterId)}/${encodeURIComponent(excerptId)}`,
  )
  return data
}
