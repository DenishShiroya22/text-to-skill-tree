import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import App from '../App'
import { getAssessmentSummary } from '../services/api'
import { initialState, useQuizStore } from '../store/quizStore'
import type { AssessmentSummary, QuizSetResponse } from '../types/quiz'
import { lesson, quizSet, response, source } from './fixtures'

const assessmentId = '20af252c-5f84-4bb0-b1c5-4bf954529477'
const batch: QuizSetResponse = { ...quizSet(), assessment_id: assessmentId }
const summary: AssessmentSummary = {
  assessment_id: assessmentId, total: 5, answered: 5, correct: 4, incorrect: 1, percentage: 80,
  complete: true, by_concept: [
    { name: 'Update direction', total: 3, answered: 3, correct: 2, incorrect: 1, percentage: 66.7, evidence: 'Needs additional practice' },
    { name: 'Step size', total: 2, answered: 2, correct: 2, incorrect: 0, percentage: 100, evidence: 'Demonstrated understanding' },
  ],
  by_cognitive_level: [{ name: 'apply', total: 5, answered: 5, correct: 4, incorrect: 1, percentage: 80, evidence: 'Needs additional practice' }],
  by_category: [{ name: 'application', total: 5, answered: 5, correct: 4, incorrect: 1, percentage: 80, evidence: 'Needs additional practice' }],
  misconceptions: ['Confusing ascent with descent.'], suggested_topics: ['Update direction'],
  review_notes: ['Update direction: follow the negative gradient.'],
}
const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => { useQuizStore.setState(initialState); fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock) })
afterEach(() => vi.unstubAllGlobals())

async function completeQuiz(summaryResponse = response(summary)) {
  fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(batch))
  batch.questions.forEach((question, i) => fetchMock.mockResolvedValueOnce(response({
    is_correct: i !== 0, correct_option_id: question.options[1].id, message: 'Graded.',
    concept: i < 3 ? 'Update direction' : 'Step size',
    explanation: 'The update uses the negative gradient.',
    ...(i === 0 && { selected_answer: question.options[0].text,
      correct_answer: question.options[1].text,
      selected_option_rationale: 'This option does not describe the training objective.' }),
  })))
  fetchMock.mockResolvedValueOnce(summaryResponse)
  const user = userEvent.setup()
  render(<App />)
  await user.type(screen.getByRole('textbox'), source)
  await user.click(screen.getByRole('button', { name: 'Start Learning' }))
  await screen.findByRole('heading', { name: lesson.title })
  await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
  await screen.findByRole('heading', { name: batch.questions[0].question })
  for (let i = 0; i < 5; i++) {
    await user.click(within(screen.getByRole('group', { name: 'Answer options' })).getAllByRole('radio')[i === 0 ? 0 : 1])
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    await screen.findByText(i === 0 ? 'Not quite.' : 'Correct.')
    if (i < 4) await user.click(screen.getByRole('button', { name: 'Next Question' }))
  }
  return user
}

it('loads a server-calculated review and displays cautious concept evidence', async () => {
  const user = await completeQuiz()
  expect(await screen.findByRole('heading', { name: 'Your review' })).toBeVisible()
  expect(screen.getByText('4 correct · 1 incorrect · 80%')).toBeVisible()
  expect(screen.getByText('Needs additional practice')).toBeVisible()
  expect(screen.getByText('Demonstrated understanding')).toBeVisible()
  expect(screen.getByText(/not proof of mastery/)).toBeVisible()
  expect(screen.getByText('Confusing ascent with descent.')).toBeVisible()
  expect(screen.getByText('Update direction: follow the negative gradient.')).toBeVisible()
  expect(fetchMock.mock.calls[7][1]?.method).toBe('GET')
  await user.click(screen.getByRole('button', { name: 'Previous Question' }))
  expect(fetchMock).toHaveBeenCalledTimes(8)
  expect(screen.queryByRole('button', { name: 'Submit Answer' })).not.toBeInTheDocument()
})

it('starts fresh targeted practice while retaining the source and tutor', async () => {
  const user = await completeQuiz()
  await screen.findByRole('heading', { name: 'Your review' })
  let resolve!: (value: Response) => void
  fetchMock.mockReturnValueOnce(new Promise((done) => { resolve = done }))
  await user.click(screen.getByRole('button', { name: 'Practice weak concepts' }))
  expect(screen.getByRole('heading', { name: 'Preparing quiz…' })).toBeVisible()
  expect(screen.getByText(/Planning questions and checking/)).toBeVisible()
  await act(async () => useQuizStore.getState().practiceWeakConcepts())
  expect(fetchMock).toHaveBeenCalledTimes(9)
  expect(fetchMock.mock.calls[8][0]).toContain(`/assessments/${assessmentId}/practice`)
  expect(JSON.parse(fetchMock.mock.calls[8][1]!.body as string)).toEqual({ question_count: 5, difficulty: 'medium' })
  const fresh = { ...quizSet(), assessment_id: 'bf12f09d-cf17-4082-b86b-aa3da3c78664' }
  fresh.questions[0] = { ...fresh.questions[0], question: 'A fresh transfer question' }
  await act(async () => resolve(response(fresh)))
  expect(await screen.findByRole('heading', { name: 'A fresh transfer question' })).toBeVisible()
  expect(useQuizStore.getState().results).toEqual({})
  expect(useQuizStore.getState().selectedPersona).toBe('gen_z_tutor')
  expect(screen.getByRole('textbox')).toHaveValue(source)
})

it('keeps the completed review available after a failed practice request', async () => {
  const user = await completeQuiz()
  await screen.findByRole('heading', { name: 'Your review' })
  fetchMock.mockResolvedValueOnce(response({ error: { code: 'insufficient_coverage', message: 'Add more material for fresh questions.' } }, 422))
  await user.click(screen.getByRole('button', { name: 'Practice weak concepts' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Add more material')
  expect(screen.getByRole('heading', { name: 'Your review' })).toBeVisible()
  expect(useQuizStore.getState().summary).toEqual(summary)
  expect(useQuizStore.getState().assessmentId).toBe(assessmentId)
})

it('can retry summary loading without resubmitting answers', async () => {
  const user = await completeQuiz(response({ error: { code: 'request_failed', message: 'Review unavailable.' } }, 503))
  await screen.findByText('Review unavailable.')
  fetchMock.mockResolvedValueOnce(response(summary))
  await user.click(screen.getByRole('button', { name: 'Retry review' }))
  expect(await screen.findByRole('heading', { name: 'Your review' })).toBeVisible()
  expect(fetchMock.mock.calls.filter((call) => String(call[0]).endsWith('/submit'))).toHaveLength(5)
})

it('ignores a stale review after the user changes persona', async () => {
  let resolve!: (value: Response) => void
  useQuizStore.setState({ assessmentId, currentLesson: lesson, text: source })
  fetchMock.mockReturnValueOnce(new Promise((done) => { resolve = done }))
  const pending = useQuizStore.getState().loadSummary()
  useQuizStore.getState().setSelectedPersona('socratic_professor')
  resolve(response(summary))
  await pending
  expect(useQuizStore.getState().summary).toBeNull()
  expect(useQuizStore.getState().assessmentId).toBeNull()
})

it('rejects malformed server summaries', async () => {
  fetchMock.mockResolvedValueOnce(response({ ...summary, by_concept: [{ name: 'Missing counts' }] }))
  await expect(getAssessmentSummary(assessmentId)).rejects.toMatchObject({ code: 'invalid_response' })
})
