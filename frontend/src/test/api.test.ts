import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { generateQuiz, submitAnswer } from '../services/api'
import { quiz, response, source } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => { fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock) })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

describe('API contracts', () => {
  it('sends only the educational text to the backend', async () => {
    fetchMock.mockResolvedValueOnce(response(quiz))
    await expect(generateQuiz({ text: source })).resolves.toEqual(quiz)
    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8000/api/quiz/generate')
    expect(JSON.parse(fetchMock.mock.calls[0][1]!.body as string)).toEqual({ text: source })
  })

  it.each([{}, { ...quiz, options: [] }, { ...quiz, options: Array(4).fill(quiz.options[0]) }])('rejects a malformed quiz', async (body) => {
    fetchMock.mockResolvedValueOnce(response(body))
    await expect(generateQuiz({ text: source })).rejects.toMatchObject({ code: 'invalid_response' })
  })

  it('rejects a malformed grading result', async () => {
    fetchMock.mockResolvedValueOnce(response({ is_correct: 'yes' }))
    await expect(submitAnswer({ quiz_id: quiz.quiz_id, selected_option_id: quiz.options[0].id }))
      .rejects.toMatchObject({ code: 'invalid_response' })
  })

  it('does not expose raw server error details', async () => {
    fetchMock.mockResolvedValueOnce(new Response('secret traceback', { status: 500 }))
    await expect(generateQuiz({ text: source })).rejects.toMatchObject({ message: 'The request failed. Please try again.' })
  })

  it('handles connection errors', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('failed to fetch'))
    await expect(generateQuiz({ text: source })).rejects.toMatchObject({ code: 'network' })
  })

  it('aborts requests after the timeout', async () => {
    vi.useFakeTimers()
    fetchMock.mockImplementationOnce((_url, init) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))
    }))
    const pending = expect(generateQuiz({ text: source })).rejects.toMatchObject({ code: 'timeout' })
    await vi.advanceTimersByTimeAsync(60000)
    await pending
  })
})
