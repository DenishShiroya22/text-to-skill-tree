import { create } from 'zustand'
import * as api from '../services/api'
import type { QuizResponse, Status, SubmitAnswerResponse } from '../types/quiz'

export const MIN_TEXT_LENGTH = 20
export const MAX_TEXT_LENGTH = 12000
export const characterCount = (text: string) => Array.from(text).length
export const validateText = (text: string): string | null => {
  const count = characterCount(text.trim())
  if (count < MIN_TEXT_LENGTH) return 'Add at least 20 characters of educational content.'
  if (count > MAX_TEXT_LENGTH) return 'Keep your content to 12,000 characters or fewer.'
  return null
}
const busy = (status: Status) => status === 'generating' || status === 'submitting'
const message = (error: unknown) => error instanceof api.ApiRequestError
  ? error.message : 'Something went wrong. Please try again.'

interface QuizState {
  text: string
  quiz: QuizResponse | null
  selectedOptionId: string | null
  result: SubmitAnswerResponse | null
  status: Status
  error: string | null
  setText: (text: string) => void
  generateQuiz: () => Promise<void>
  selectOption: (id: string) => void
  submitAnswer: () => Promise<void>
  resetQuiz: () => void
  clearError: () => void
}

export const initialState = {
  text: '', quiz: null, selectedOptionId: null, result: null, status: 'idle' as Status, error: null,
}

export const useQuizStore = create<QuizState>((set, get) => ({
  ...initialState,
  setText: (text) => {
    if (!busy(get().status) && !get().quiz) set({ text, error: null, status: 'idle' })
  },
  generateQuiz: async () => {
    const { text, status } = get()
    if (busy(status)) return
    const error = validateText(text)
    if (error) { set({ error, status: 'error' }); return }
    set({ status: 'generating', error: null, quiz: null, selectedOptionId: null, result: null })
    try {
      const quiz = await api.generateQuiz({ text: text.trim() })
      set({ quiz, status: 'ready' })
    } catch (error) { set({ status: 'error', error: message(error) }) }
  },
  selectOption: (id) => {
    if (!busy(get().status) && !get().result && get().quiz?.options.some((o) => o.id === id)) {
      set({ selectedOptionId: id, error: null, status: 'ready' })
    }
  },
  submitAnswer: async () => {
    const { quiz, selectedOptionId, status, result } = get()
    if (!quiz || !selectedOptionId || busy(status) || result) return
    set({ status: 'submitting', error: null })
    try {
      const result = await api.submitAnswer({ quiz_id: quiz.quiz_id, selected_option_id: selectedOptionId })
      set({ result, status: result.is_correct ? 'correct' : 'incorrect' })
    } catch (error) { set({ status: 'error', error: message(error) }) }
  },
  resetQuiz: () => {
    if (!busy(get().status)) set({ ...initialState, text: get().text })
  },
  clearError: () => set({ error: null, status: get().quiz ? 'ready' : 'idle' }),
}))
