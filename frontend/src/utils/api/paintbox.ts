import axios from 'axios'

const BASE = '/api/v1'

export type PaintboxScope = 'fusion' | 'drama'
export type PaintboxAspect = 'portrait' | 'landscape' | 'square'

export interface PaintboxVersion {
  id: string
  object_key: string
  prompt: string
  aspect: PaintboxAspect | string
  content_type: string
  profile_id: string | null
  created_at: string
}

export interface PaintboxAnchor {
  excerpt_hash: string
  excerpt_preview: string
  active_version_id: string | null
  versions: PaintboxVersion[]
}

export interface PaintboxTask {
  id: string
  scope: PaintboxScope
  target_id: string
  anchor_key: string
  prompt: string
  aspect: PaintboxAspect | string
  priority: number
  status: 'waiting' | 'running' | 'completed' | 'failed' | 'cancelled'
  version_id: string | null
  error: string | null
  created_at: string
  finished_at: string | null
}

export interface PaintboxState {
  scope: PaintboxScope
  target_id: string
  content_mode: 'normal' | 'nsfw'
  max_versions_per_anchor: number
  max_images_per_work: number
  image_count: number
  anchors: Record<string, PaintboxAnchor>
  tasks: PaintboxTask[]
}

export interface PaintboxExcerptInput {
  anchor_key: string
  excerpt: string
  prev_excerpt?: string
  next_excerpt?: string
}

export interface PaintboxExtractedItem {
  anchor_key: string
  excerpt_hash: string
  prompt: string
}

export function paintboxObjectUrl(
  scope: PaintboxScope,
  targetId: string,
  versionId: string,
): string {
  return `/api/v1/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}/objects/${encodeURIComponent(versionId)}`
}

export async function splitPaintboxParagraphs(text: string): Promise<string[]> {
  return text
    .split(/\r?\n\s*\r?\n+/)
    .map(p => p.trim())
    .filter(Boolean)
}

export function splitParagraphsSync(text: string): string[] {
  return (text || '')
    .split(/\r?\n\s*\r?\n+/)
    .map(p => p.trim())
    .filter(Boolean)
}

export function computeLocalExcerptPreview(text: string): string {
  return (text || '').replace(/\s+/g, ' ').trim().slice(0, 60)
}

export async function computeExcerptHashHex(text: string): Promise<string> {
  const normalized = (text || '').replace(/\s+/g, ' ').trim()
  const encoder = new TextEncoder()
  const data = encoder.encode(normalized)
  const buf = await crypto.subtle.digest('SHA-256', data)
  const bytes = new Uint8Array(buf)
  let hex = ''
  for (let i = 0; i < 6; i += 1) {
    hex += bytes[i].toString(16).padStart(2, '0')
  }
  return hex
}

export async function getPaintboxState(
  scope: PaintboxScope,
  targetId: string,
): Promise<PaintboxState> {
  const { data } = await axios.get<PaintboxState>(
    `${BASE}/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}`,
  )
  return data
}

export async function extractPaintboxPrompts(
  scope: PaintboxScope,
  targetId: string,
  items: PaintboxExcerptInput[],
): Promise<{
  scope: PaintboxScope
  target_id: string
  content_mode: string
  profile_id: string | null
  items: PaintboxExtractedItem[]
}> {
  const { data } = await axios.post(
    `${BASE}/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}/extract-prompt`,
    { items },
  )
  return data
}

export async function enqueuePaintboxTasks(
  scope: PaintboxScope,
  targetId: string,
  items: Array<{
    anchor_key: string
    excerpt: string
    prompt: string
    aspect: PaintboxAspect
    evict_oldest_non_active?: boolean
  }>,
): Promise<{ tasks: PaintboxTask[] }> {
  const { data } = await axios.post<{ tasks: PaintboxTask[] }>(
    `${BASE}/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}/tasks`,
    { items },
  )
  return data
}

export async function cancelWaitingPaintboxTasks(
  scope: PaintboxScope,
  targetId: string,
): Promise<{ cancelled_count: number; cancelled_ids: string[] }> {
  const { data } = await axios.post(
    `${BASE}/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}/tasks/cancel-waiting`,
  )
  return data
}

export async function switchPaintboxActiveVersion(
  scope: PaintboxScope,
  targetId: string,
  anchorKey: string,
  activeVersionId: string,
): Promise<{ anchor_key: string; anchor: PaintboxAnchor }> {
  const { data } = await axios.patch(
    `${BASE}/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}/anchors/${encodeURIComponent(anchorKey)}`,
    { active_version_id: activeVersionId },
  )
  return data
}

export async function deletePaintboxVersion(
  scope: PaintboxScope,
  targetId: string,
  anchorKey: string,
  versionId: string,
): Promise<{ deleted: boolean; anchor_key: string; anchor: PaintboxAnchor | null }> {
  const { data } = await axios.delete(
    `${BASE}/studio/paintbox/${encodeURIComponent(scope)}/${encodeURIComponent(targetId)}/anchors/${encodeURIComponent(anchorKey)}/versions/${encodeURIComponent(versionId)}`,
  )
  return data
}
