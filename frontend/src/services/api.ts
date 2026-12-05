import { DIFFICULTIES } from '../types/quiz'
import type { ApiError, AssessmentSummary, Difficulty, GenerateQuizRequest, PerformanceGroup, QuizResponse, QuizSetResponse, SubmitAnswerRequest, SubmitAnswerResponse } from '../types/quiz'
import type { GenerateLessonRequest, LessonResponse } from '../types/lesson'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001').replace(/\/$/, '')

export class ApiRequestError extends Error {
  constructor(message: string, public code: string, public status: number) {
    super(message)
    this.name = 'ApiRequestError'
  }
}

async function request(path: string, body: unknown, timeoutMs = 60000, method = 'POST'): Promise<unknown> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    })
    const data: unknown = await response.json().catch(() => null)
    if (!response.ok) {
      const code = isApiError(data) ? data.error.code : 'request_failed'
      // Only display messages from the application's known structured error contract.
      const message = isApiError(data) ? data.error.message : 'The request failed. Please try again.'
      throw new ApiRequestError(message, code, response.status)
    }
    return data
  } catch (error) {
    if (error instanceof ApiRequestError) throw error
    if (controller.signal.aborted) {
      throw new ApiRequestError('The request took too long. Please try again.', 'timeout', 0)
    }
    throw new ApiRequestError('Cannot reach the server. Check your connection and try again.', 'network', 0)
  } finally {
    clearTimeout(timer)
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isApiError(value: unknown): value is ApiError {
  return isRecord(value) && isRecord(value.error)
    && typeof value.error.code === 'string' && typeof value.error.message === 'string'
}

function isQuestion(data: unknown): data is QuizResponse {
  if (!isRecord(data) || typeof data.quiz_id !== 'string' || typeof data.question !== 'string'
    || (data.difficulty !== undefined && !DIFFICULTIES.some((item) => item === data.difficulty))
    || (data.assessment_id !== undefined && typeof data.assessment_id !== 'string')
    || !Array.isArray(data.options) || data.options.length !== 4
    || !data.options.every((option: unknown) => isRecord(option)
      && typeof option.id === 'string' && typeof option.text === 'string')
    || new Set(data.options.map((option: { id: string }) => option.id)).size !== 4) {
    return false
  }
  return true
}

export async function generateQuiz(body: GenerateQuizRequest): Promise<QuizSetResponse> {
  const data = await request('/api/quiz/generate', body, 125000)
  if (!isRecord(data) || !Array.isArray(data.questions)
    || data.questions.length !== body.question_count || !data.questions.every(isQuestion)
    || new Set(data.questions.map((question) => question.quiz_id)).size !== body.question_count) {
    throw new ApiRequestError('The server returned an invalid quiz. Please try again.', 'invalid_response', 502)
  }
  return data as unknown as QuizSetResponse
}

export async function submitAnswer(body: SubmitAnswerRequest): Promise<SubmitAnswerResponse> {
  const data = await request('/api/quiz/submit', body)
  if (!isRecord(data) || typeof data.is_correct !== 'boolean'
    || typeof data.correct_option_id !== 'string' || typeof data.message !== 'string'
    || [data.explanation, data.selected_option_rationale, data.takeaway, data.concept,
      data.cognitive_level, data.category, data.misconception, data.selected_answer, data.correct_answer]
      .some((value) => value !== undefined && typeof value !== 'string')) {
    throw new ApiRequestError('The server returned an invalid result. Please try again.', 'invalid_response', 502)
  }
  return data as unknown as SubmitAnswerResponse
}

export async function generateLesson(body: GenerateLessonRequest): Promise<LessonResponse> {
  const data = await request('/api/lessons/generate', body)
  if (!isRecord(data) || typeof data.lesson_id !== 'string' || data.persona !== body.persona
    || typeof data.title !== 'string' || !data.title.trim()
    || typeof data.explanation !== 'string' || data.explanation.trim().length < 80
    || !Array.isArray(data.key_points) || data.key_points.length < 3 || data.key_points.length > 5
    || !data.key_points.every((point: unknown) => typeof point === 'string' && !!point.trim())
    || typeof data.example !== 'string' || data.example.trim().length < 20) {
    throw new ApiRequestError('The server returned an invalid lesson. Please try again.', 'invalid_response', 502)
  }
  return data as unknown as LessonResponse
}

export async function generateLessonQuiz(lessonId: string, questionCount: number, difficulty: Difficulty = 'medium'): Promise<QuizSetResponse> {
  const body = { question_count: questionCount, ...(difficulty !== 'medium' && { difficulty }) }
  const data = await request(`/api/lessons/${encodeURIComponent(lessonId)}/quiz`, body, 125000)
  if (!isRecord(data) || !Array.isArray(data.questions)
    || data.questions.length !== questionCount || !data.questions.every(isQuestion)
    || new Set(data.questions.map((question) => question.quiz_id)).size !== questionCount) {
    throw new ApiRequestError('The server returned an invalid quiz. Please try again.', 'invalid_response', 502)
  }
  return data as unknown as QuizSetResponse
}

function validGroup(value: unknown): value is PerformanceGroup {
  return isRecord(value) && typeof value.name === 'string'
    && ['total', 'answered', 'correct', 'incorrect', 'percentage'].every((key) => typeof value[key] === 'number' && Number.isFinite(value[key]) && value[key] >= 0)
    && ['Demonstrated understanding', 'Needs additional practice', 'Insufficient assessment evidence'].includes(value.evidence as string)
}

export async function getAssessmentSummary(assessmentId: string): Promise<AssessmentSummary> {
  const data = await request(`/api/quiz/assessments/${encodeURIComponent(assessmentId)}`, undefined, 60000, 'GET')
  if (!isRecord(data) || data.assessment_id !== assessmentId || typeof data.complete !== 'boolean'
    || !['total', 'answered', 'correct', 'incorrect', 'percentage'].every((key) => typeof data[key] === 'number' && Number.isFinite(data[key]) && data[key] >= 0)
    || !['by_concept', 'by_cognitive_level', 'by_category'].every((key) => Array.isArray(data[key]) && data[key].every(validGroup))
    || !['misconceptions', 'suggested_topics'].every((key) => Array.isArray(data[key]) && data[key].every((item: unknown) => typeof item === 'string'))) {
    throw new ApiRequestError('The server returned an invalid assessment summary.', 'invalid_response', 502)
  }
  if (data.review_notes !== undefined && (!Array.isArray(data.review_notes) || !data.review_notes.every((item: unknown) => typeof item === 'string'))) {
    throw new ApiRequestError('The server returned invalid review notes.', 'invalid_response', 502)
  }
  return data as unknown as AssessmentSummary
}

export async function practiceWeakConcepts(assessmentId: string, count: number, difficulty: Difficulty): Promise<QuizSetResponse> {
  const data = await request(`/api/quiz/assessments/${encodeURIComponent(assessmentId)}/practice`, { question_count: count, difficulty }, 125000)
  if (!isRecord(data) || typeof data.assessment_id !== 'string' || !Array.isArray(data.questions)
    || data.questions.length !== count || !data.questions.every(isQuestion)
    || new Set(data.questions.map((item) => item.quiz_id)).size !== count) {
    throw new ApiRequestError('The server returned an invalid practice quiz.', 'invalid_response', 502)
  }
  return data as unknown as QuizSetResponse
}
