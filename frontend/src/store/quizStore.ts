import { create } from 'zustand'
import * as api from '../services/api'
import type { QuizResponse, Status, SubmitAnswerResponse } from '../types/quiz'
import { PERSONAS } from '../types/lesson'
import type { LearningMode, LessonResponse, LessonStatus, PersonaId } from '../types/lesson'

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
  learningMode: LearningMode
  selectedPersona: PersonaId
  currentLesson: LessonResponse | null
  lessonStatus: LessonStatus
  lessonError: string | null
  lessonView: 'lesson' | 'quiz'
  requestEpoch: number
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
  setLearningMode: (mode: LearningMode) => void
  setSelectedPersona: (persona: PersonaId) => void
  generateLesson: () => Promise<void>
  generateLessonQuiz: (force?: boolean) => Promise<void>
  returnToLesson: () => void
  returnToInput: () => void
  clearLessonError: () => void
}

const emptyQuizState = {
  quiz: null, selectedOptionId: null, result: null, status: 'idle' as Status, error: null,
  questions: [] as QuizResponse[], currentQuestionIndex: 0,
  results: {} as Record<string, SubmitAnswerResponse>, selections: {} as Record<string, string>,
}
const emptyLessonState = {
  currentLesson: null, lessonStatus: 'idle' as LessonStatus, lessonError: null,
  lessonView: 'lesson' as 'lesson' | 'quiz',
}
export const initialState = {
  ...emptyQuizState, ...emptyLessonState, text: '', questionCount: 5,
  learningMode: 'quiz' as LearningMode, selectedPersona: 'gen_z_tutor' as PersonaId, requestEpoch: 0,
}

export const useQuizStore = create<QuizState>((set, get) => ({
  ...initialState,
  setText: (text) => {
    if (get().learningMode === 'lesson') {
      if (text !== get().text) set({ ...emptyQuizState, ...emptyLessonState, text,
        requestEpoch: get().requestEpoch + 1 })
      return
    }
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
    if (get().learningMode === 'lesson') { await get().generateLessonQuiz(true); return }
    const { text, questionCount, status } = get()
    if (busy(status)) return
    const error = validateText(text)
    if (error) { set({ error, status: 'error' }); return }
    const epoch = get().requestEpoch + 1
    set({ ...emptyQuizState, status: 'generating', requestEpoch: epoch })
    try {
      const { questions } = await api.generateQuiz({ text: text.trim(), question_count: questionCount })
      if (get().requestEpoch !== epoch) return
      set({ questions, quiz: questions[0], status: 'ready' })
    } catch (error) { if (get().requestEpoch === epoch) set({ status: 'error', error: message(error) }) }
  },
  selectOption: (id) => {
    if (!busy(get().status) && !get().result && get().quiz?.options.some((o) => o.id === id)) {
      set({ selectedOptionId: id, selections: { ...get().selections, [get().quiz!.quiz_id]: id }, error: null, status: 'ready' })
    }
  },
  submitAnswer: async () => {
    const { quiz, selectedOptionId, status, result } = get()
    if (!quiz || !selectedOptionId || busy(status) || result) return
    const epoch = get().requestEpoch
    set({ status: 'submitting', error: null })
    try {
      const result = await api.submitAnswer({ quiz_id: quiz.quiz_id, selected_option_id: selectedOptionId })
      if (get().requestEpoch !== epoch) return
      set({ result, results: { ...get().results, [quiz.quiz_id]: result },
        selections: { ...get().selections, [quiz.quiz_id]: selectedOptionId },
        status: result.is_correct ? 'correct' : 'incorrect' })
    } catch (error) { if (get().requestEpoch === epoch) set({ status: 'error', error: message(error) }) }
  },
  resetQuiz: () => {
    if (!busy(get().status)) get().returnToInput()
  },
  clearError: () => set({ error: null, status: get().quiz ? 'ready' : 'idle' }),
  setLearningMode: (learningMode) => {
    if (learningMode !== get().learningMode) set({ ...emptyQuizState, ...emptyLessonState,
      learningMode, requestEpoch: get().requestEpoch + 1 })
  },
  setSelectedPersona: (selectedPersona) => {
    if (selectedPersona !== get().selectedPersona && PERSONAS.some((item) => item.id === selectedPersona)) {
      set({ ...emptyQuizState, ...emptyLessonState, selectedPersona, requestEpoch: get().requestEpoch + 1 })
    }
  },
  generateLesson: async () => {
    const { text, selectedPersona, learningMode, lessonStatus } = get()
    if (learningMode !== 'lesson' || lessonStatus === 'generating') return
    const error = validateText(text)
    if (error) { set({ lessonStatus: 'error', lessonError: error }); return }
    const epoch = get().requestEpoch + 1
    set({ ...emptyQuizState, ...emptyLessonState, lessonStatus: 'generating', requestEpoch: epoch })
    try {
      const currentLesson = await api.generateLesson({ text: text.trim(), persona: selectedPersona })
      if (get().requestEpoch !== epoch) return
      set({ currentLesson, lessonStatus: 'ready' })
    } catch (error) {
      if (get().requestEpoch === epoch) set({ lessonStatus: 'error', lessonError: message(error) })
    }
  },
  generateLessonQuiz: async (force = false) => {
    const { currentLesson, learningMode, status, quiz } = get()
    if (!currentLesson || learningMode !== 'lesson' || busy(status)) return
    if (quiz && !force) { set({ lessonView: 'quiz' }); return }
    const epoch = get().requestEpoch + 1
    set({ ...emptyQuizState, lessonView: 'quiz', status: 'generating', requestEpoch: epoch })
    try {
      const quiz = await api.generateLessonQuiz(currentLesson.lesson_id)
      if (get().requestEpoch !== epoch) return
      set({ quiz, questions: [quiz], status: 'ready' })
    } catch (error) {
      if (get().requestEpoch === epoch) set({ status: 'error', error: message(error) })
    }
  },
  returnToLesson: () => { if (get().currentLesson) set({ lessonView: 'lesson' }) },
  returnToInput: () => set({ ...emptyQuizState, ...emptyLessonState, requestEpoch: get().requestEpoch + 1 }),
  clearLessonError: () => set({ lessonError: null, lessonStatus: get().currentLesson ? 'ready' : 'idle' }),
}))
