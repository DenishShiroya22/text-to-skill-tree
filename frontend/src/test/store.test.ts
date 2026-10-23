import { beforeEach, expect, it } from 'vitest'
import { initialState, useQuizStore, validateText } from '../store/quizStore'

beforeEach(() => useQuizStore.setState(initialState))

it('rejects oversized and whitespace-only input', async () => {
  expect(validateText('x'.repeat(12001))).toBe('Keep your content to 12,000 characters or fewer.')
  expect(validateText('x'.repeat(12000))).toBeNull()
  useQuizStore.getState().setText('   ')
  await useQuizStore.getState().generateQuiz()
  expect(useQuizStore.getState().status).toBe('error')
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
