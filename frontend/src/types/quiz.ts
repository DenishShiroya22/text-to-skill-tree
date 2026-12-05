export const DIFFICULTIES = ['easy', 'medium', 'hard'] as const
export type Difficulty = typeof DIFFICULTIES[number]
export interface GenerateQuizRequest { text: string; question_count: number; difficulty?: Difficulty }
export interface QuizOption { id: string; text: string }
export interface QuizResponse { quiz_id: string; question: string; options: QuizOption[]; difficulty?: Difficulty; assessment_id?: string }
export interface QuizSetResponse { questions: QuizResponse[]; assessment_id?: string }
export interface SubmitAnswerRequest { quiz_id: string; selected_option_id: string }
export interface SubmitAnswerResponse {
  is_correct: boolean
  correct_option_id: string
  message: string
  explanation?: string
  selected_option_rationale?: string
  takeaway?: string
  concept?: string
  cognitive_level?: string
  category?: string
  misconception?: string
  selected_answer?: string
  correct_answer?: string
}
export interface PerformanceGroup {
  name: string; total: number; answered: number; correct: number; incorrect: number; percentage: number
  evidence: 'Demonstrated understanding' | 'Needs additional practice' | 'Insufficient assessment evidence'
}
export interface AssessmentSummary {
  assessment_id: string; total: number; answered: number; correct: number; incorrect: number
  percentage: number; complete: boolean; by_concept: PerformanceGroup[]
  by_cognitive_level: PerformanceGroup[]; by_category: PerformanceGroup[]
  misconceptions: string[]; suggested_topics: string[]
  review_notes?: string[]
}
export interface ApiError { error: { code: string; message: string } }
export type Status = 'idle' | 'generating' | 'ready' | 'submitting' | 'correct' | 'incorrect' | 'error'
