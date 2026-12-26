import { authedFetch } from '@/utils/authedFetch'
import { apiErrorFromResponse } from '@/utils/api/insufficientCredits'

export type StudioWritingStyleMode = 'sfw' | 'nsfw'

export type StudioSfwWritingStylePreset =
  | 'web_novel'
  | 'balanced'
  | 'plain_literary'
  | 'visual_novel'
  | 'jinjiang_portrait'
  | 'literary_sensual'
  | 'custom'

export type StudioNsfwWritingStylePreset =
  | 'po18_intense'
  | 'po18_sweet'
  | 'po18_dark_tension'
  | 'custom'

export type StudioWritingStylePreset =
  | StudioSfwWritingStylePreset
  | StudioNsfwWritingStylePreset

export interface StudioNsfwStyleOptions {
  explicit_lexicon: boolean
  onomatopoeia: boolean
  dirty_talk_and_inner: boolean
}

export interface StudioWritingStyle {
  preset: StudioWritingStylePreset
  custom_instructions: string
  style_sample: string
  nsfw_options?: StudioNsfwStyleOptions
}

export const DEFAULT_STUDIO_NSFW_STYLE_OPTIONS: StudioNsfwStyleOptions = {
  explicit_lexicon: true,
  onomatopoeia: true,
  dirty_talk_and_inner: false,
}

export const DEFAULT_STUDIO_WRITING_STYLE: StudioWritingStyle = {
  preset: 'web_novel',
  custom_instructions: '',
  style_sample: '',
  nsfw_options: { ...DEFAULT_STUDIO_NSFW_STYLE_OPTIONS },
}

export const DEFAULT_NSFW_STUDIO_WRITING_STYLE: StudioWritingStyle = {
  preset: 'po18_intense',
  custom_instructions: '',
  style_sample: '',
  nsfw_options: { ...DEFAULT_STUDIO_NSFW_STYLE_OPTIONS },
}

export const SFW_STUDIO_STYLE_PRESETS: readonly StudioSfwWritingStylePreset[] = [
  'web_novel',
  'balanced',
  'plain_literary',
  'visual_novel',
  'jinjiang_portrait',
  'literary_sensual',
  'custom',
] as const

export const NSFW_STUDIO_STYLE_PRESETS: readonly StudioNsfwWritingStylePreset[] = [
  'po18_intense',
  'po18_sweet',
  'po18_dark_tension',
  'custom',
] as const

export const STUDIO_STYLE_PRESETS: readonly StudioWritingStylePreset[] = SFW_STUDIO_STYLE_PRESETS

export const STUDIO_CUSTOM_STYLE_MAX_CHARS = 500
export const STUDIO_STYLE_SAMPLE_MAX_CHARS = 800

export async function getStudioWritingStyle(
  mode: StudioWritingStyleMode = 'sfw',
): Promise<StudioWritingStyle> {
  const query = mode === 'nsfw' ? '?mode=nsfw' : ''
  const res = await authedFetch(`/api/v1/studio/writing-style${query}`)
  if (!res.ok) throw await apiErrorFromResponse(res)
  const data = (await res.json()) as StudioWritingStyle
  return {
    ...data,
    nsfw_options: {
      ...DEFAULT_STUDIO_NSFW_STYLE_OPTIONS,
      ...(data.nsfw_options ?? {}),
    },
  }
}

export async function updateStudioWritingStyle(
  payload: StudioWritingStyle,
  mode: StudioWritingStyleMode = 'sfw',
): Promise<StudioWritingStyle> {
  const query = mode === 'nsfw' ? '?mode=nsfw' : ''
  const res = await authedFetch(`/api/v1/studio/writing-style${query}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      ...payload,
      nsfw_options: {
        ...DEFAULT_STUDIO_NSFW_STYLE_OPTIONS,
        ...(payload.nsfw_options ?? {}),
      },
    }),
  })
  if (!res.ok) throw await apiErrorFromResponse(res)
  return (await res.json()) as StudioWritingStyle
}
