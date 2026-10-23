export const PERSONAS = [
  { id: 'gen_z_tutor', name: 'The Gen Z Tutor',
    description: 'Learn through relatable explanations and modern examples.', tag: 'RELATABLE & CLEAR' },
  { id: 'socratic_professor', name: 'The Socratic Professor',
    description: 'Build understanding through questions and reasoning.', tag: 'THOUGHTFUL & GUIDED' },
] as const

export type PersonaId = typeof PERSONAS[number]['id']
export type LearningMode = 'quiz' | 'lesson'
export type LessonStatus = 'idle' | 'generating' | 'ready' | 'error'
export interface GenerateLessonRequest { text: string; persona: PersonaId }
export interface LessonResponse {
  lesson_id: string
  persona: PersonaId
  title: string
  explanation: string
  key_points: string[]
  example: string
}
