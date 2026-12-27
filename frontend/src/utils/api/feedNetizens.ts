import axios from 'axios'

const BASE = '/api/v1'

export interface FeedNetizenSettings {
  enabled: boolean
}

export interface NetizenReplyItem {
  id: string
  author: string
  is_player: boolean
  to: string
  text: string
  created_at: string
}

export interface NetizenCommentItem {
  id: string
  author: string
  handle_hint: string
  text: string
  likes: number
  character_reply: string
  replies: NetizenReplyItem[]
}

export interface PostNetizenThreadResponse {
  post_id: string
  generated_at: string
  world_mode: 'modern' | 'world' | string
  enabled: boolean
  comments: NetizenCommentItem[]
}

export async function getFeedNetizenSettings(characterId: string): Promise<FeedNetizenSettings> {
  const { data } = await axios.get<FeedNetizenSettings>(
    `${BASE}/characters/${encodeURIComponent(characterId)}/feed/netizen-settings`,
  )
  return data
}

export async function updateFeedNetizenSettings(
  characterId: string,
  payload: FeedNetizenSettings,
): Promise<FeedNetizenSettings> {
  const { data } = await axios.put<FeedNetizenSettings>(
    `${BASE}/characters/${encodeURIComponent(characterId)}/feed/netizen-settings`,
    payload,
  )
  return data
}

export async function getPostNetizenComments(postId: string): Promise<PostNetizenThreadResponse> {
  const { data } = await axios.get<PostNetizenThreadResponse>(
    `${BASE}/feed/posts/${encodeURIComponent(postId)}/netizen-comments`,
  )
  return data
}

export async function generatePostNetizenComments(
  postId: string,
  force = false,
): Promise<PostNetizenThreadResponse> {
  const { data } = await axios.post<PostNetizenThreadResponse>(
    `${BASE}/feed/posts/${encodeURIComponent(postId)}/netizen-comments/generate`,
    null,
    { params: { force } },
  )
  return data
}

export async function replyToNetizenComment(
  postId: string,
  commentId: string,
  text: string,
): Promise<PostNetizenThreadResponse> {
  const { data } = await axios.post<PostNetizenThreadResponse>(
    `${BASE}/feed/posts/${encodeURIComponent(postId)}/netizen-comments/${encodeURIComponent(commentId)}/replies`,
    { text },
  )
  return data
}
