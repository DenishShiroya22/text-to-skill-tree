import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { generateLessonQuiz, generateQuiz, submitAnswer } from '../services/api'
import { lesson, quiz, quizSet, response, source } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => { fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock) })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

describe('API contracts', () => {
  it('sends educational text and the selected question count to the backend', async () => {
    fetchMock.mockResolvedValueOnce(response(quizSet()))
    await expect(generateQuiz({ text: source, question_count: 5 })).resolves.toEqual(quizSet())
    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8001/api/quiz/generate')
    expect(JSON.parse(fetchMock.mock.calls[0][1]!.body as string)).toEqual({ text: source, question_count: 5 })
  })

  it.each([{}, { questions: [] },
    { questions: [quiz, quiz, quiz, quiz, quiz] },
    { questions: [quiz, { ...quiz, options: [] }, ...quizSet().questions.slice(2)] },
    { questions: [{ ...quiz, options: Array(4).fill(quiz.options[0]) }, ...quizSet().questions.slice(1)] },
  ])('rejects a malformed quiz', async (body) => {
    fetchMock.mockResolvedValueOnce(response(body))
    await expect(generateQuiz({ text: source, question_count: 5 })).rejects.toMatchObject({ code: 'invalid_response' })
  })

  it('rejects a malformed grading result', async () => {
    fetchMock.mockResolvedValueOnce(response({ is_correct: 'yes' }))
    await expect(submitAnswer({ quiz_id: quiz.quiz_id, selected_option_id: quiz.options[0].id }))
      .rejects.toMatchObject({ code: 'invalid_response' })
  })

  it.each([quiz, { questions: [] }, quizSet(6), { questions: Array(5).fill(quiz) }])('rejects an invalid lesson quiz batch', async (body) => {
    fetchMock.mockResolvedValueOnce(response(body))
    await expect(generateLessonQuiz(lesson.lesson_id, 5)).rejects.toMatchObject({ code: 'invalid_response' })
  })

  it('does not expose raw server error details', async () => {
    fetchMock.mockResolvedValueOnce(new Response('secret traceback', { status: 500 }))
    await expect(generateQuiz({ text: source, question_count: 5 })).rejects.toMatchObject({ message: 'The request failed. Please try again.' })
  })

  it('handles connection errors', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('failed to fetch'))
    await expect(generateQuiz({ text: source, question_count: 5 })).rejects.toMatchObject({ code: 'network' })
  })

  it('aborts requests after the timeout', async () => {
    vi.useFakeTimers()
    fetchMock.mockImplementationOnce((_url, init) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))
    }))
    const pending = expect(generateQuiz({ text: source, question_count: 5 })).rejects.toMatchObject({ code: 'timeout' })
    await vi.advanceTimersByTimeAsync(125000)
    await pending
  })
})
