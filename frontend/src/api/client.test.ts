// request() turns every way the backend can be missing into one readable message (SERVER_DOWN),
// and leaves the backend's own JSON errors alone. fetch is replaced, so no server is needed.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, SERVER_DOWN, api } from './client'

const reply = (status: number, body: string, type: string) =>
  vi.fn().mockResolvedValue(new Response(body, { status, headers: { 'Content-Type': type } }))

afterEach(() => vi.unstubAllGlobals())

describe('request() when the backend is not there', () => {
  it('the dev server itself is down (fetch rejects: "Failed to fetch")', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(api.meta()).rejects.toMatchObject({ status: 0, message: SERVER_DOWN })
  })
  it('the Vite proxy answers 502 Bad Gateway in plain text (backend stopped)', async () => {
    vi.stubGlobal('fetch', reply(502, '', 'text/plain'))
    await expect(api.meta()).rejects.toMatchObject({ status: 502, message: SERVER_DOWN })
  })
  it("the backend's own 503 (no AI key) keeps its message and code", async () => {
    const body = JSON.stringify({ detail: { message: 'No Gemini API key. Set GEMINI_API_KEY in .env.', code: 'llm' } })
    vi.stubGlobal('fetch', reply(503, body, 'application/json'))
    const err = await api.meta().catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 503, code: 'llm', message: 'No Gemini API key. Set GEMINI_API_KEY in .env.' })
  })
})
