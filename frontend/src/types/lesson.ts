export const PERSONAS = [
  { id: 'gen_z_tutor', name: 'The Gen Z Tutor',
    description: 'Casual explanations and everyday examples.' },
  { id: 'socratic_professor', name: 'The Socratic Professor',
    description: 'Guided questions and step-by-step reasoning.' },
] as const

export type PersonaId = typeof PERSONAS[number]['id']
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
