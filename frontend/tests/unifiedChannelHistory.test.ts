import { readFileSync } from 'node:fs'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { authedFetch } from '@/utils/authedFetch'
import { getLatestConversation } from '@/utils/api/chat'
import {
  isExternalChannelSource,
  prependOlderMessagesWithSeamDedup,
} from '@/utils/chatHistoryScroll'
import type { ChatMessage } from '@/types/chat'

vi.mock('@/utils/authedFetch', () => ({
  authedFetch: vi.fn(),
}))

const mockedAuthedFetch = vi.mocked(authedFetch)

beforeEach(() => {
  vi.clearAllMocks()
})

function jsonText(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    text: async () => JSON.stringify(body),
  } as Response
}

describe('I-39 unified conversation API requests', () => {
  it('passes unified=true and before_cursor when requested', async () => {
    mockedAuthedFetch.mockResolvedValueOnce(jsonText({
      id: null,
      character_id: 'char-1',
      messages: [{ role: 'user', content: 'hi', source: 'telegram' }],
      has_more: true,
      next_before_cursor: '2026-12-12T10:00:00+00:00|42',
    }))

    const res = await getLatestConversation('char-1', {
      unified: true,
      beforeCursor: '2026-12-12T11:00:00+00:00|99',
      limit: 50,
    })

    const url = new URL(
      mockedAuthedFetch.mock.calls[0][0] as string,
      'https://example.test',
    )
    expect(url.searchParams.get('unified')).toBe('true')
    expect(url.searchParams.get('before_cursor')).toBe('2026-12-12T11:00:00+00:00|99')
    expect(res?.id).toBeNull()
    expect(res?.messages[0].source).toBe('telegram')
    expect(res?.next_before_cursor).toBe('2026-12-12T10:00:00+00:00|42')
  })
})

describe('I-39 channel badge & seam dedup helpers', () => {
  it('distinguishes external sources from web', () => {
    expect(isExternalChannelSource('telegram')).toBe(true)
    expect(isExternalChannelSource('whatsapp')).toBe(true)
    expect(isExternalChannelSource('web')).toBe(false)
    expect(isExternalChannelSource(undefined)).toBe(false)
    expect(isExternalChannelSource(null)).toBe(false)
  })

  it('collapses seam fan-out duplicates preferring web copy within 10 minutes', () => {
    const older: ChatMessage[] = [
      {
        role: 'assistant',
        content: '早安，今天有空嗎？',
        created_at: '2026-12-12T08:00:00+00:00',
        source: 'telegram',
      },
      {
        role: 'user',
        content: '在上班',
        created_at: '2026-12-12T08:05:00+00:00',
        source: 'telegram',
      },
    ]
    const current: ChatMessage[] = [
      {
        role: 'assistant',
        content: '早安，今天有空嗎？',
        created_at: '2026-12-12T08:00:15+00:00',
        source: 'web',
      },
      {
        role: 'assistant',
        content: '早安，今天有空嗎？',
        created_at: '2026-12-12T08:25:00+00:00',
        source: 'telegram',
      },
    ]

    const result = prependOlderMessagesWithSeamDedup(older, current)
    expect(result.messages.map(m => [m.content, m.source])).toEqual([
      ['在上班', 'telegram'],
      ['早安，今天有空嗎？', 'web'],
      ['早安，今天有空嗎？', 'telegram'],
    ])
    expect(result.added).toBe(1)
  })
})

describe('I-39 component wiring', () => {
  it('wires unified loading, visibility refresh, badge, and undo guard', () => {
    const stage = readFileSync(new URL('../src/pages/StagePage.vue', import.meta.url), 'utf8')
    const panel = readFileSync(new URL('../src/components/ChatPanel.vue', import.meta.url), 'utf8')
    const bubble = readFileSync(new URL('../src/components/ChatBubble.vue', import.meta.url), 'utf8')

    expect(stage).toContain('unified: true')
    expect(stage).toContain('visibilitychange')
    expect(panel).toContain('latestMessageIsExternal')
    expect(panel).toContain('prependOlderMessagesWithSeamDedup')
    expect(bubble).toContain('bubble-source-badge')
  })
})
