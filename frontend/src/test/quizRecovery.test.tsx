import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import App from '../App'
import { generateLessonQuiz } from '../services/api'
import { initialState, useQuizStore } from '../store/quizStore'
import { lesson, quizSet, response, source } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()
const limited = (seconds: string) => new Response(JSON.stringify({ error: {
  code: 'provider_rate_limit', message: 'Service is busy.',
} }), { status: 429, headers: { 'Content-Type': 'application/json', 'Retry-After': seconds } })
beforeEach(() => { fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock); useQuizStore.setState(initialState) })
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

it('automatically waits 27 seconds and resumes the same quiz request', async () => {
  vi.useFakeTimers()
  fetchMock.mockResolvedValueOnce(limited('27')).mockResolvedValueOnce(response(quizSet()))
  const onWait = vi.fn()
  const pending = generateLessonQuiz(lesson.lesson_id, 5, 'medium', { onWait })
  await vi.advanceTimersByTimeAsync(0)
  expect(onWait).toHaveBeenCalledWith(expect.any(Number))
  await vi.advanceTimersByTimeAsync(26000)
  expect(fetchMock).toHaveBeenCalledTimes(1)
  await vi.advanceTimersByTimeAsync(1000)
  expect((await pending).questions).toHaveLength(5)
  expect(fetchMock).toHaveBeenCalledTimes(2)
  expect(fetchMock.mock.calls[0][0]).toBe(fetchMock.mock.calls[1][0])
  expect(fetchMock.mock.calls[0][1]?.body).toBe(fetchMock.mock.calls[1][1]?.body)
  expect(onWait).toHaveBeenLastCalledWith(null)
})

it('does not repeatedly retry a long daily cooldown', async () => {
  vi.useFakeTimers()
  fetchMock.mockResolvedValueOnce(limited('504'))
  await expect(generateLessonQuiz(lesson.lesson_id, 5)).rejects.toMatchObject({ status: 429, retryAfterSeconds: 504 })
  expect(fetchMock).toHaveBeenCalledTimes(1)
})

it('bounds automatic quota retries', async () => {
  vi.useFakeTimers()
  fetchMock.mockImplementation(async () => limited('1'))
  const result = generateLessonQuiz(lesson.lesson_id, 5).catch((error) => error)
  await vi.advanceTimersByTimeAsync(6500)
  expect(await result).toMatchObject({ status: 429 })
  expect(fetchMock).toHaveBeenCalledTimes(7)
})

it('does not send a delayed retry after the source or tutor changes', async () => {
  vi.useFakeTimers()
  let current = true
  fetchMock.mockResolvedValueOnce(limited('27'))
  const result = generateLessonQuiz(lesson.lesson_id, 5, 'medium', { isCurrent: () => current }).catch((error) => error)
  await vi.advanceTimersByTimeAsync(1000)
  current = false
  await vi.advanceTimersByTimeAsync(27000)
  expect(await result).toMatchObject({ code: 'cancelled' })
  expect(fetchMock).toHaveBeenCalledTimes(1)
})

it('shows the real wait countdown while retaining the lesson', async () => {
  vi.useFakeTimers()
  useQuizStore.setState({ currentLesson: lesson, lessonStatus: 'ready', lessonView: 'quiz', status: 'generating', text: source, quizRetryAt: Date.now() + 27000 })
  render(<App />)
  expect(screen.getByRole('heading', { name: 'Waiting to continue…' })).toBeVisible()
  expect(screen.getByText(/automatically in 27 seconds/)).toBeVisible()
  await act(async () => { await vi.advanceTimersByTimeAsync(1000) })
  expect(screen.getByText(/automatically in 26 seconds/)).toBeVisible()
  expect(useQuizStore.getState().currentLesson).toEqual(lesson)
})

it('retries from the quiz screen without generating another lesson', async () => {
  useQuizStore.setState({ currentLesson: lesson, lessonStatus: 'ready', lessonView: 'quiz', status: 'error', text: source, error: 'Service was busy.' })
  fetchMock.mockResolvedValueOnce(response(quizSet()))
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Try quiz again' }))
  expect(await screen.findByRole('heading', { name: quizSet().questions[0].question })).toBeVisible()
  expect(fetchMock).toHaveBeenCalledTimes(1)
  expect(String(fetchMock.mock.calls[0][0])).toContain(`/lessons/${lesson.lesson_id}/quiz`)
  expect(useQuizStore.getState().currentLesson).toEqual(lesson)
})


it('resumes a known temporary provider outage with bounded backoff', async () => {
  vi.useFakeTimers()
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ error: {
    code: 'provider_unavailable', message: 'Service temporarily unreachable.',
  } }), { status: 503 })).mockResolvedValueOnce(response(quizSet()))
  const pending = generateLessonQuiz(lesson.lesson_id, 5)
  await vi.advanceTimersByTimeAsync(2999)
  expect(fetchMock).toHaveBeenCalledTimes(1)
  await vi.advanceTimersByTimeAsync(1)
  expect((await pending).questions).toHaveLength(5)
  expect(fetchMock).toHaveBeenCalledTimes(2)
})

it('does not retry a backend configuration error as a temporary outage', async () => {
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ error: {
    code: 'missing_configuration', message: 'Configure the AI service.',
  } }), { status: 503 }))
  await expect(generateLessonQuiz(lesson.lesson_id, 5)).rejects.toMatchObject({ code: 'missing_configuration' })
  expect(fetchMock).toHaveBeenCalledTimes(1)
})
