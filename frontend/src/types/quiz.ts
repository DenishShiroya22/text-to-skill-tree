export const DIFFICULTIES = ['easy', 'medium', 'hard'] as const
export type Difficulty = typeof DIFFICULTIES[number]
export interface GenerateQuizRequest { text: string; question_count: number; difficulty?: Difficulty }
export interface QuizOption { id: string; text: string }
export interface QuizResponse { quiz_id: string; question: string; options: QuizOption[]; difficulty?: Difficulty }
export interface QuizSetResponse { questions: QuizResponse[] }
export interface SubmitAnswerRequest { quiz_id: string; selected_option_id: string }
export interface SubmitAnswerResponse {
  is_correct: boolean
  correct_option_id: string
  message: string
  explanation?: string
  selected_option_rationale?: string
  takeaway?: string
}
export interface ApiError { error: { code: string; message: string } }
export type Status = 'idle' | 'generating' | 'ready' | 'submitting' | 'correct' | 'incorrect' | 'error'
