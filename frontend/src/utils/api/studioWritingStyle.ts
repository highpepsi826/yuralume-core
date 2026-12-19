import { authedFetch } from '@/utils/authedFetch'
import { apiErrorFromResponse } from '@/utils/api/insufficientCredits'

export type StudioWritingStylePreset =
  | 'web_novel'
  | 'balanced'
  | 'plain_literary'
  | 'visual_novel'
  | 'custom'

export interface StudioWritingStyle {
  preset: StudioWritingStylePreset
  custom_instructions: string
  style_sample: string
}

export const DEFAULT_STUDIO_WRITING_STYLE: StudioWritingStyle = {
  preset: 'web_novel',
  custom_instructions: '',
  style_sample: '',
}

export const STUDIO_STYLE_PRESETS: readonly StudioWritingStylePreset[] = [
  'web_novel',
  'balanced',
  'plain_literary',
  'visual_novel',
  'custom',
] as const

export const STUDIO_CUSTOM_STYLE_MAX_CHARS = 500
export const STUDIO_STYLE_SAMPLE_MAX_CHARS = 800

export async function getStudioWritingStyle(): Promise<StudioWritingStyle> {
  const res = await authedFetch('/api/v1/studio/writing-style')
  if (!res.ok) throw await apiErrorFromResponse(res)
  return (await res.json()) as StudioWritingStyle
}

export async function updateStudioWritingStyle(
  payload: StudioWritingStyle,
): Promise<StudioWritingStyle> {
  const res = await authedFetch('/api/v1/studio/writing-style', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw await apiErrorFromResponse(res)
  return (await res.json()) as StudioWritingStyle
}
