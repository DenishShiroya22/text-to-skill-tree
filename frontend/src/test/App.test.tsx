import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { initialState, useQuizStore } from '../store/quizStore'
import { lesson, quiz, quizSet, response, source } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => {
  useQuizStore.setState(initialState)
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => { vi.unstubAllGlobals() })

async function generate() {
  const user = userEvent.setup()
  render(<App />)
  await user.type(screen.getByRole('textbox'), source)
  await user.click(screen.getByRole('button', { name: 'Start Learning' }))
  await screen.findByRole('heading', { name: lesson.title })
  await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
  await screen.findByRole('heading', { name: quiz.question })
  return user
}

const answerOptions = () => within(screen.getByRole('group', { name: 'Answer options' })).getAllByRole('radio')

describe('learning workspace', () => {
  it('validates content, counts characters, and prevents empty generation', async () => {
    const user = userEvent.setup()
    render(<App />)
    const button = screen.getByRole('button', { name: 'Start Learning' })
    expect(button).toBeDisabled()
    await user.type(screen.getByRole('textbox'), 'Too short')
    await user.tab()
    expect(screen.getByText('Add at least 20 characters of educational content.')).toBeVisible()
    expect(screen.getByText('9 / 12,000')).toBeVisible()
    expect(button).toBeDisabled()
    await user.clear(screen.getByRole('textbox'))
    await user.type(screen.getByRole('textbox'), '   ')
    expect(button).toBeDisabled()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('offers a source example without fabricating a quiz', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: /Try an example/ }))
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toContain('Photosynthesis')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows quiz loading and blocks duplicate requests', async () => {
    let resolve!: (value: Response) => void
    fetchMock.mockResolvedValueOnce(response(lesson))
      .mockReturnValueOnce(new Promise((done) => { resolve = done }))
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByRole('textbox'), source)
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    await screen.findByRole('heading', { name: lesson.title })
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    expect(screen.getByRole('heading', { name: 'Preparing quiz…' })).toBeVisible()
    expect(screen.getByRole('textbox')).toBeDisabled()
    await act(async () => { await useQuizStore.getState().generateLessonQuiz() })
    expect(fetchMock).toHaveBeenCalledTimes(2)
    await act(async () => { resolve(response(quizSet())) })
    expect(answerOptions()).toHaveLength(4)
    expect(screen.getByRole('heading', { name: quiz.question })).toHaveFocus()
  })

  it('preserves option order and IDs, selects only one answer, and shows correct feedback', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quizSet())).mockResolvedValueOnce(response({
      is_correct: true, correct_option_id: quiz.options[1].id, message: 'Excellent! Your answer is correct.',
    })).mockResolvedValueOnce(response(quizSet()))
    const user = await generate()
    const radios = answerOptions()
    expect(radios.map((radio) => (radio as HTMLInputElement).value)).toEqual(quiz.options.map((o) => o.id))
    expect(screen.getByRole('button', { name: 'Submit Answer' })).toBeDisabled()
    await user.click(radios[0])
    await user.click(radios[1])
    expect(radios[0]).not.toBeChecked()
    expect(radios[1]).toBeChecked()
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    expect(await screen.findByText('Correct.')).toBeVisible()
    expect(screen.getByText('Correct answer')).toBeVisible()
    expect(radios[1]).toBeDisabled()
    expect(JSON.parse(fetchMock.mock.calls[2][1]!.body as string)).toEqual({
      quiz_id: quiz.quiz_id, selected_option_id: quiz.options[1].id,
    })
    await user.click(screen.getByRole('button', { name: 'Next Question' }))
    expect(screen.getByText('QUESTION 2 OF 5')).toBeVisible()
    expect(answerOptions()[1]).not.toBeChecked()
    await user.click(screen.getByRole('button', { name: 'Previous Question' }))
    expect(answerOptions()[1]).toBeChecked()
    expect(screen.getByRole('textbox')).toHaveValue(source)
  })

  it('shows helpful incorrect feedback and highlights the correct answer', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quizSet())).mockResolvedValueOnce(response({
      is_correct: false, correct_option_id: quiz.options[1].id,
      message: 'Not quite. Review the highlighted answer and try another question.',
    }))
    const user = await generate()
    await user.click(answerOptions()[0])
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    expect(await screen.findByText('Not quite.')).toBeVisible()
    expect(screen.getByText('A loss function').closest('label')).toHaveClass('right')
    expect(screen.getByText('A sorting key').closest('label')).toHaveClass('wrong')
    expect(screen.getByText('Your answer')).toBeVisible()
  })

  it('shows grading loading and prevents duplicate grading', async () => {
    let resolve!: (response: Response) => void
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quizSet())).mockImplementationOnce(() => new Promise((done) => { resolve = done }))
    const user = await generate()
    await user.click(answerOptions()[1])
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    expect(screen.getByRole('button', { name: /Checking your answer/ })).toBeDisabled()
    expect(answerOptions()[0]).toBeDisabled()
    await act(async () => { await useQuizStore.getState().submitAnswer() })
    expect(fetchMock).toHaveBeenCalledTimes(3)
    await act(async () => resolve(response({ is_correct: true, correct_option_id: quiz.options[1].id, message: 'Correct.' })))
  })

  it('shows API errors and allows retry without losing the source', async () => {
    fetchMock.mockResolvedValueOnce(response({ error: { code: 'provider_rate_limit', message: 'Please try again later.' } }, 429))
      .mockResolvedValueOnce(response(lesson))
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByRole('textbox'), source)
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Please try again later.')
    expect(screen.getByRole('textbox')).toHaveValue(source)
    await user.click(screen.getByRole('button', { name: 'Dismiss error' }))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    expect(await screen.findByRole('heading', { name: lesson.title })).toBeVisible()
  })

  it('retains the chosen answer after a grading network error and permits retry', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quizSet())).mockRejectedValueOnce(new TypeError('network'))
      .mockResolvedValueOnce(response({ is_correct: true, correct_option_id: quiz.options[1].id, message: 'Correct.' }))
    const user = await generate()
    await user.click(answerOptions()[1])
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server')
    expect(answerOptions()[1]).toBeChecked()
    await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
    expect(await screen.findByText('Correct.')).toBeVisible()
  })

  it('resets the quiz and keeps the original educational text editable', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quizSet()))
    const user = await generate()
    await user.click(screen.getByRole('button', { name: /Edit source/ }))
    expect(screen.queryByRole('group', { name: 'Answer options' })).not.toBeInTheDocument()
    expect(screen.getByRole('textbox')).toHaveValue(source)
    expect(screen.getByRole('textbox')).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Start Learning' })).toBeEnabled()
  })

  it('offers every question count from 5 through 20 in the lesson and submits it', async () => {
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(quizSet(20)))
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByRole('textbox'), source)
    await user.click(screen.getByRole('button', { name: 'Start Learning' }))
    await screen.findByRole('heading', { name: lesson.title })
    const selector = screen.getByRole('combobox', { name: 'Number of questions' })
    expect(selector).toHaveValue('5')
    expect(within(selector).getAllByRole('option').map((option) => (option as HTMLOptionElement).value))
      .toEqual(Array.from({ length: 16 }, (_, index) => String(index + 5)))
    await user.selectOptions(selector, '20')
    await user.click(screen.getByRole('button', { name: 'Take Quiz' }))
    expect(await screen.findByText('QUESTION 1 OF 20')).toBeVisible()
    expect(JSON.parse(fetchMock.mock.calls[1][1]!.body as string)).toEqual({ question_count: 20 })
    expect(fetchMock.mock.calls[1][0]).toContain(`/lessons/${lesson.lesson_id}/quiz`)
    await user.click(screen.getByRole('button', { name: 'Return to Lesson' }))
    expect(screen.getByRole('combobox', { name: 'Number of questions' })).toHaveValue('20')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Number of questions' }), '6')
    expect(useQuizStore.getState().quiz).toBeNull()
    expect(useQuizStore.getState().currentLesson).toEqual(lesson)
  })

  it('grades all questions, shows a final score, and retains the source and count for another quiz', async () => {
    const set = quizSet()
    fetchMock.mockResolvedValueOnce(response(lesson)).mockResolvedValueOnce(response(set))
    set.questions.forEach((question, index) => fetchMock.mockResolvedValueOnce(response({
      is_correct: index !== 0, correct_option_id: question.options[1].id,
      message: index === 0 ? 'Review the correct answer.' : 'Excellent! Your answer is correct.',
    })))
    fetchMock.mockResolvedValueOnce(response(set))
    const user = await generate()
    for (let index = 0; index < 5; index++) {
      expect(screen.getByText(`QUESTION ${index + 1} OF 5`)).toBeVisible()
      await user.click(answerOptions()[index === 0 ? 0 : 1])
      await user.click(screen.getByRole('button', { name: 'Submit Answer' }))
      await screen.findByText(index === 0 ? 'Not quite.' : 'Correct.')
      if (index < 4) await user.click(screen.getByRole('button', { name: 'Next Question' }))
    }
    expect(screen.getByText('Quiz complete')).toBeVisible()
    expect(screen.getByText('4 of 5')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Generate Another Quiz' }))
    await waitFor(() => expect(screen.getByText('QUESTION 1 OF 5')).toBeVisible())
    expect(answerOptions()[0]).not.toBeChecked()
    expect(screen.getByRole('textbox')).toHaveValue(source)
    expect(JSON.parse(fetchMock.mock.calls[7][1]!.body as string)).toEqual({ question_count: 5 })
  })
})
