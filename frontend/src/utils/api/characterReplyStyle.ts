import axios from 'axios'

const BASE = '/api/v1'

export interface ReplyPreferenceCatalogItem {
  id: string
  label_key: string
  stage_only: boolean
}

export interface CharacterReplyStyleResponse {
  character_id: string
  author_note: string
  preferences: string[]
  applies_to_nsfw: boolean
  catalog: ReplyPreferenceCatalogItem[]
}

export interface CharacterReplyStylePayload {
  author_note: string
  preferences: string[]
  applies_to_nsfw: boolean
}

function urlFor(characterId: string): string {
  return `${BASE}/characters/${encodeURIComponent(characterId)}/reply-style`
}

export async function getCharacterReplyStyle(
  characterId: string,
): Promise<CharacterReplyStyleResponse> {
  const { data } = await axios.get<CharacterReplyStyleResponse>(urlFor(characterId))
  return data
}

export async function updateCharacterReplyStyle(
  characterId: string,
  payload: CharacterReplyStylePayload,
): Promise<CharacterReplyStyleResponse> {
  const { data } = await axios.put<CharacterReplyStyleResponse>(urlFor(characterId), payload)
  return data
}
