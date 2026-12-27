import axios from 'axios'

const BASE = '/api/v1'

export interface CommunityNoteSettings {
  enabled: boolean
}

export interface NoteCommentResponseItem {
  id: string
  author: string
  text: string
  likes: number
}

export interface NoteCommentItem {
  id: string
  author: string
  text: string
  likes: number
  responses: NoteCommentResponseItem[]
}

export interface NoteThreadReplyItem {
  id: string
  floor_id: string
  author: string
  to: string
  text: string
  is_player: boolean
  created_at: string
}

export interface CommunityNoteDetail {
  id: string
  author: string
  title: string
  cover: string
  body: string
  location: string
  tags: string[]
  shares: number
  world_mode: 'modern' | 'world' | string
  content_mode: string
  created_at: string
  comments: NoteCommentItem[]
  player_replies: NoteThreadReplyItem[]
}

export async function getCommunityNoteSettings(characterId: string): Promise<CommunityNoteSettings> {
  const { data } = await axios.get<CommunityNoteSettings>(
    `${BASE}/characters/${encodeURIComponent(characterId)}/community-notes/settings`,
  )
  return data
}

export async function updateCommunityNoteSettings(
  characterId: string,
  payload: CommunityNoteSettings,
): Promise<CommunityNoteSettings> {
  const { data } = await axios.put<CommunityNoteSettings>(
    `${BASE}/characters/${encodeURIComponent(characterId)}/community-notes/settings`,
    payload,
  )
  return data
}

export async function getCommunityNote(
  characterId: string,
  noteId: string,
): Promise<CommunityNoteDetail> {
  const { data } = await axios.get<CommunityNoteDetail>(
    `${BASE}/characters/${encodeURIComponent(characterId)}/community-notes/${encodeURIComponent(noteId)}`,
  )
  return data
}

export async function replyToCommunityNote(
  characterId: string,
  noteId: string,
  payload: { floor_id: string; target_author: string; text: string },
): Promise<CommunityNoteDetail> {
  const { data } = await axios.post<CommunityNoteDetail>(
    `${BASE}/characters/${encodeURIComponent(characterId)}/community-notes/${encodeURIComponent(noteId)}/replies`,
    payload,
  )
  return data
}
