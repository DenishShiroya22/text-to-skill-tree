import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { generateLesson } from '../services/api'
import { initialState, useQuizStore } from '../store/quizStore'
import type { LessonResponse } from '../types/lesson'
import { quiz, response, source } from './fixtures'

const lesson: LessonResponse = {
  lesson_id: '266d6a0b-9e03-4be6-85b1-1d6e311e5421', persona: 'gen_z_tutor',
  title: 'Gradient descent, one step at a time',
  explanation: 'Gradient descent reduces a loss function by moving against its gradient. Think of each update as a careful step downhill, bringing the model toward a lower loss.',
  key_points: ['Loss measures error.', 'The gradient points uphill.', 'Descent follows the negative gradient.'],
  example: 'Like walking downhill, take a step toward a lower value of the loss function.',
}
const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => { useQuizStore.setState(initialState); fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock) })
afterEach(() => { vi.unstubAllGlobals() })

async function learningInput() {
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: /Learn with a tutor/ }))
  await user.type(screen.getByRole('textbox'), source)
  return user
}
async function startLesson() {
  const user = await learningInput()
  await user.click(screen.getByRole('button', { name: 'Start Learning' }))
  await screen.findByRole('heading', { name: lesson.title })
  return user
}
const answerOptions = () => within(screen.getByRole('group', { name: 'Answer options' })).getAllByRole('radio')

describe('personalized learning', () => {
  it('renders two teaching styles, defaults to Gen Z, and sends the selected persona', async () => {
    fetchMock.mockResolvedValueOnce(response({ ...lesson, persona: 'socratic_professor' }))
    const user = await learningInput()
    expect(screen.getByRole('radio', { name: /The Gen Z Tutor/ })).toBeChecked()
    expect(screen.queryByRole('combobox', { name: 'Number of questions' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: /The Socratic Professor/ }))
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    expect(await screen.findByRole('heading', { name: lesson.title })).toBeVisible()
    expect(JSON.parse(fetchMock.mock.calls[0][1]!.body as string)).toEqual({ text: source, persona: 'socratic_professor' })
    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8001/api/lessons/generate')
  })

  it('renders explanation, takeaways, practical example, and moves focus to the title', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson))
    await startLesson()
    expect(screen.getByText(lesson.explanation)).toBeVisible()
    expect(screen.getByRole('heading', { name: 'Key takeaways' })).toBeVisible()
    lesson.key_points.forEach((point) => expect(screen.getByText(point)).toBeVisible())
    expect(screen.getByText(lesson.example)).toBeVisible()
    expect(screen.getByRole('heading', { name: lesson.title })).toHaveFocus()
    expect(screen.getByRole('button', { name: 'Take Quiz' })).toBeEnabled()
  })

  it('shows loading and ignores duplicate Start Learning requests', async () => {
    let resolve!: (value: Response) => void
    fetchMock.mockReturnValueOnce(new Promise((done) => { resolve = done }))
    const user = await learningInput()
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    expect(screen.getByRole('button', { name: /Preparing your lesson/ })).toBeDisabled()
    expect(screen.getByText('Your tutor is connecting the ideas.')).toBeVisible()
    await act(async () => { await useQuizStore.getState().generateLesson() })
    expect(fetchMock).toHaveBeenCalledTimes(1)
    await act(async () => { resolve(response(lesson)) })
  })

  it.each([true, false])('generates one lesson-grounded quiz and grades the answer (%s)', async (isCorrect) => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quiz))
      .mockResolvedValueOnce(response({ is_correct: isCorrect, correct_option_id: quiz.options[1].id, message: isCorrect ? 'Correct.' : 'Review the lesson and try another question.' }))
    const user = await startLesson()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    expect(await screen.findByText('QUESTION 1 OF 1')).toBeVisible()
    expect(answerOptions()).toHaveLength(4)
    expect(fetchMock.mock.calls[1][0]).toBe(`http://localhost:8001/api/lessons/${lesson.lesson_id}/quiz`)
    expect(JSON.parse(fetchMock.mock.calls[1][1]!.body as string)).toEqual({})
    await user.click(answerOptions()[isCorrect ? 1 : 0])
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    expect(await screen.findByText(isCorrect ? 'That’s knowledge taking root.' : 'Every attempt is a step forward.')).toBeVisible()
    expect(screen.getByText('Quiz complete')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Return to Lesson' }))
    expect(screen.getByRole('heading', { name: lesson.title })).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    expect(screen.getByText('Quiz complete')).toBeVisible()
    expect(fetchMock).toHaveBeenCalledTimes(3)
  })

  it('switching personas resets the old lesson and quiz while retaining source text', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quiz))
    const user = await startLesson()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    await screen.findByRole('heading', { name: quiz.question })
    await user.click(screen.getByRole('radio', { name: /The Socratic Professor/ }))
    expect(screen.queryByRole('heading', { name: quiz.question })).not.toBeInTheDocument()
    expect(useQuizStore.getState().currentLesson).toBeNull()
    expect(useQuizStore.getState().quiz).toBeNull()
    expect(screen.getByRole('textbox')).toHaveValue(source)
    expect(screen.getByRole('button', { name: 'Start Learning' })).toBeEnabled()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('an older persona response cannot overwrite a newer lesson', async () => {
    let resolveOld!: (value: Response) => void
    fetchMock.mockReturnValueOnce(new Promise((done) => { resolveOld = done }))
      .mockResolvedValueOnce(response({ ...lesson, persona: 'socratic_professor', title: 'Reason through the gradient' }))
    const user = await learningInput()
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    await user.click(screen.getByRole('radio', { name: /The Socratic Professor/ }))
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    await screen.findByRole('heading', { name: 'Reason through the gradient' })
    await act(async () => { resolveOld(response(lesson)) })
    expect(screen.getByRole('heading', { name: 'Reason through the gradient' })).toBeVisible()
    expect(useQuizStore.getState().currentLesson?.persona).toBe('socratic_professor')
  })

  it('ignores an older lesson quiz response after a persona switch', async () => {
    let resolveOld!: (value: Response) => void
    fetchMock.mockResolvedValueOnce(response(lesson)).mockReturnValueOnce(new Promise((done) => { resolveOld = done }))
    const user = await startLesson()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    await user.click(screen.getByRole('radio', { name: /The Socratic Professor/ }))
    await act(async () => { resolveOld(response(quiz)) })
    expect(useQuizStore.getState().quiz).toBeNull()
    expect(screen.queryByRole('heading', { name: quiz.question })).not.toBeInTheDocument()
  })

  it('recovers from a lesson API error without losing text or persona', async () => {
    fetchMock.mockResolvedValueOnce(response({ error: { code: 'provider_timeout', message: 'Generation took too long. Please try again.' } }, 504))
      .mockResolvedValueOnce(response(lesson))
    const user = await learningInput()
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Generation took too long')
    await user.click(screen.getByRole('button', { name: 'Dismiss error' }))
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    expect(await screen.findByRole('heading', { name: lesson.title })).toBeVisible()
    expect(screen.getByRole('textbox')).toHaveValue(source)
  })

  it('keeps the lesson available after a failed quiz request', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson))
      .mockResolvedValueOnce(response({ error: { code: 'provider_unavailable', message: 'Please try again.' } }, 503))
      .mockResolvedValueOnce(response(quiz))
    const user = await startLesson()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Please try again.')
    await user.click(screen.getByRole('button', { name: 'Return to Lesson' }))
    expect(screen.getByRole('heading', { name: lesson.title })).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    expect(await screen.findByRole('heading', { name: quiz.question })).toBeVisible()
  })

  it('regenerating a lesson invalidates the cached quiz', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quiz))
      .mockResolvedValueOnce(response({ ...lesson, title: 'A fresh explanation' }))
    const user = await startLesson()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    await screen.findByRole('heading', { name: quiz.question })
    await user.click(screen.getByRole('button', { name: 'Return to Lesson' }))
    await user.click(screen.getByRole('button', { name: 'Regenerate lesson' }))
    expect(await screen.findByRole('heading', { name: 'A fresh explanation' })).toBeVisible()
    expect(useQuizStore.getState().quiz).toBeNull()
    expect(useQuizStore.getState().results).toEqual({})
  })

  it('returning to input invalidates in-flight work and preserves user choices', async () => {
    let resolveOld!: (value: Response) => void
    fetchMock.mockReturnValueOnce(new Promise((done) => { resolveOld = done }))
    const user = await learningInput()
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    await act(async () => useQuizStore.getState().returnToInput())
    await act(async () => { resolveOld(response(lesson)) })
    expect(useQuizStore.getState().currentLesson).toBeNull()
    expect(screen.getByRole('button', { name: 'Start Learning' })).toBeEnabled()
    expect(screen.getByRole('textbox')).toHaveValue(source)
  })

  it('renders lesson markup as safe text', async () => {
    const markup = '<img src=x onerror="alert(1)">' + lesson.explanation
    fetchMock.mockResolvedValueOnce(response({ ...lesson, explanation: markup }))
    await startLesson()
    expect(screen.getByText(markup)).toBeVisible()
    expect(document.querySelector('.lesson-body img')).toBeNull()
  })

  it('source changes invalidate stored lessons and quizzes', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson))
    await startLesson()
    await act(async () => useQuizStore.getState().setText('A different educational source with new concepts.'))
    expect(useQuizStore.getState().currentLesson).toBeNull()
    expect(useQuizStore.getState().quiz).toBeNull()
  })

  it('ignores a grading response from an older persona', async () => {
    let resolveOld!: (value: Response) => void
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quiz))
      .mockReturnValueOnce(new Promise((done) => { resolveOld = done }))
    const user = await startLesson()
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    await screen.findByRole('heading', { name: quiz.question })
    await user.click(answerOptions()[1])
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    await user.click(screen.getByRole('radio', { name: /The Socratic Professor/ }))
    await act(async () => resolveOld(response({ is_correct: true, correct_option_id: quiz.options[1].id, message: 'Correct.' })))
    expect(useQuizStore.getState().result).toBeNull()
    expect(useQuizStore.getState().results).toEqual({})
  })

  it('switches back to the existing quiz-practice workflow', async () => {
    const user = await learningInput()
    await user.click(screen.getByRole('button', { name: /Quiz practice/ }))
    expect(screen.getByRole('button', { name: 'Generate Quiz' })).toBeVisible()
    expect(screen.getByRole('combobox', { name: 'Number of questions' })).toHaveValue('5')
    expect(screen.getByRole('textbox')).toHaveValue(source)
  })
})

it.each([{}, { ...lesson, persona: 'socratic_professor' }, { ...lesson, key_points: [] }])('rejects an invalid lesson API response', async (body) => {
  fetchMock.mockResolvedValueOnce(response(body))
  await expect(generateLesson({ text: source, persona: 'gen_z_tutor' })).rejects.toMatchObject({ code: 'invalid_response' })
})

it('does not issue another request to return to a cached lesson quiz', async () => {
  useQuizStore.getState().setLearningMode('lesson')
  useQuizStore.setState({ currentLesson: lesson, quiz, questions: [quiz], lessonStatus: 'ready' })
  await useQuizStore.getState().generateLessonQuiz()
  await waitFor(() => expect(useQuizStore.getState().lessonView).toBe('quiz'))
  expect(fetchMock).not.toHaveBeenCalled()
})
