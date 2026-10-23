import { create } from 'zustand'
import * as api from '../services/api'
import type { QuizResponse, Status, SubmitAnswerResponse } from '../types/quiz'

export const MIN_TEXT_LENGTH = 20
export const MAX_TEXT_LENGTH = 12000
export const MIN_QUESTION_COUNT = 5
export const MAX_QUESTION_COUNT = 20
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
  questionCount: number
  questions: QuizResponse[]
  currentQuestionIndex: number
  results: Record<string, SubmitAnswerResponse>
  selections: Record<string, string>
  quiz: QuizResponse | null
  selectedOptionId: string | null
  result: SubmitAnswerResponse | null
  status: Status
  error: string | null
  setText: (text: string) => void
  setQuestionCount: (count: number) => void
  nextQuestion: () => void
  previousQuestion: () => void
  generateQuiz: () => Promise<void>
  selectOption: (id: string) => void
  submitAnswer: () => Promise<void>
  resetQuiz: () => void
  clearError: () => void
}

export const initialState = {
  text: '', quiz: null, selectedOptionId: null, result: null, status: 'idle' as Status, error: null,
  questionCount: 5, questions: [] as QuizResponse[], currentQuestionIndex: 0,
  results: {} as Record<string, SubmitAnswerResponse>, selections: {} as Record<string, string>,
}

export const useQuizStore = create<QuizState>((set, get) => ({
  ...initialState,
  setText: (text) => {
    if (!busy(get().status) && !get().quiz) set({ text, error: null, status: 'idle' })
  },
  setQuestionCount: (questionCount) => {
    if (!busy(get().status) && !get().quiz && Number.isInteger(questionCount)
      && questionCount >= MIN_QUESTION_COUNT && questionCount <= MAX_QUESTION_COUNT) {
      set({ questionCount })
    }
  },
  nextQuestion: () => {
    const { currentQuestionIndex, questions, result, results, selections, status } = get()
    if (busy(status) || !result || currentQuestionIndex + 1 >= questions.length) return
    const index = currentQuestionIndex + 1
    const quiz = questions[index]
    const nextResult = results[quiz.quiz_id] || null
    set({ currentQuestionIndex: index, quiz, selectedOptionId: selections[quiz.quiz_id] || null,
      result: nextResult, status: nextResult ? (nextResult.is_correct ? 'correct' : 'incorrect') : 'ready', error: null })
  },
  previousQuestion: () => {
    const { currentQuestionIndex, questions, results, selections, status } = get()
    if (busy(status) || currentQuestionIndex === 0) return
    const index = currentQuestionIndex - 1
    const quiz = questions[index]
    const result = results[quiz.quiz_id]
    set({ currentQuestionIndex: index, quiz, selectedOptionId: selections[quiz.quiz_id] || null,
      result, status: result.is_correct ? 'correct' : 'incorrect', error: null })
  },
  generateQuiz: async () => {
    const { text, questionCount, status } = get()
    if (busy(status)) return
    const error = validateText(text)
    if (error) { set({ error, status: 'error' }); return }
    set({ ...initialState, text, questionCount, status: 'generating' })
    try {
      const { questions } = await api.generateQuiz({ text: text.trim(), question_count: questionCount })
      set({ questions, quiz: questions[0], status: 'ready' })
    } catch (error) { set({ status: 'error', error: message(error) }) }
  },
  selectOption: (id) => {
    if (!busy(get().status) && !get().result && get().quiz?.options.some((o) => o.id === id)) {
      set({ selectedOptionId: id, selections: { ...get().selections, [get().quiz!.quiz_id]: id }, error: null, status: 'ready' })
    }
  },
  submitAnswer: async () => {
    const { quiz, selectedOptionId, status, result } = get()
    if (!quiz || !selectedOptionId || busy(status) || result) return
    set({ status: 'submitting', error: null })
    try {
      const result = await api.submitAnswer({ quiz_id: quiz.quiz_id, selected_option_id: selectedOptionId })
      set({ result, results: { ...get().results, [quiz.quiz_id]: result },
        selections: { ...get().selections, [quiz.quiz_id]: selectedOptionId },
        status: result.is_correct ? 'correct' : 'incorrect' })
    } catch (error) { set({ status: 'error', error: message(error) }) }
  },
  resetQuiz: () => {
    if (!busy(get().status)) set({ ...initialState, text: get().text, questionCount: get().questionCount })
  },
  clearError: () => set({ error: null, status: get().quiz ? 'ready' : 'idle' }),
}))
