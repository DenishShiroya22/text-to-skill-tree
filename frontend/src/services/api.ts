import type { ApiError, GenerateQuizRequest, QuizResponse, QuizSetResponse, SubmitAnswerRequest, SubmitAnswerResponse } from '../types/quiz'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001').replace(/\/$/, '')

export class ApiRequestError extends Error {
  constructor(message: string, public code: string, public status: number) {
    super(message)
    this.name = 'ApiRequestError'
  }
}

async function request(path: string, body: unknown): Promise<unknown> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 60000)
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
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
    || !Array.isArray(data.options) || data.options.length !== 4
    || !data.options.every((option: unknown) => isRecord(option)
      && typeof option.id === 'string' && typeof option.text === 'string')
    || new Set(data.options.map((option: { id: string }) => option.id)).size !== 4) {
    return false
  }
  return true
}

export async function generateQuiz(body: GenerateQuizRequest): Promise<QuizSetResponse> {
  const data = await request('/api/quiz/generate', body)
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
    || typeof data.correct_option_id !== 'string' || typeof data.message !== 'string') {
    throw new ApiRequestError('The server returned an invalid result. Please try again.', 'invalid_response', 502)
  }
  return data as unknown as SubmitAnswerResponse
}
