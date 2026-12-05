import { beforeEach, expect, it } from 'vitest'
import { initialState, useQuizStore, validateText } from '../store/quizStore'

beforeEach(() => useQuizStore.setState(initialState))

it('rejects oversized and whitespace-only input', async () => {
  expect(validateText('x'.repeat(12001))).toBe('Keep your content to 12,000 characters or fewer.')
  expect(validateText('x'.repeat(12000))).toBeNull()
  useQuizStore.getState().setText('   ')
  await useQuizStore.getState().generateLesson()
  expect(useQuizStore.getState().lessonStatus).toBe('error')
  expect(useQuizStore.getState().quiz).toBeNull()
})

it('counts Unicode code points consistently with backend length validation', () => {
  expect(validateText('🌱'.repeat(19))).not.toBeNull()
  expect(validateText('🌱'.repeat(20))).toBeNull()
})

it('cannot grade without a quiz or selection', async () => {
  await useQuizStore.getState().submitAnswer()
  useQuizStore.getState().selectOption('unknown')
  expect(useQuizStore.getState().selectedOptionId).toBeNull()
  expect(useQuizStore.getState().status).toBe('idle')
})

it('rejects question counts outside the whole-number 5–20 range', () => {
  for (const count of [1, 4, 21, 5.5, Number.NaN]) {
    useQuizStore.getState().setQuestionCount(count)
    expect(useQuizStore.getState().questionCount).toBe(5)
  }
  useQuizStore.getState().setQuestionCount(20)
  expect(useQuizStore.getState().questionCount).toBe(20)
  useQuizStore.getState().returnToInput()
  expect(useQuizStore.getState().questionCount).toBe(20)
})
