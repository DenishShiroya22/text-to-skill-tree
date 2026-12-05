import type { QuizResponse, QuizSetResponse } from '../types/quiz'
import type { LessonResponse } from '../types/lesson'

export const lesson: LessonResponse = {
  lesson_id: '266d6a0b-9e03-4be6-85b1-1d6e311e5421', persona: 'gen_z_tutor',
  title: 'Gradient descent, one step at a time',
  explanation: 'Gradient descent reduces a loss function by moving against its gradient. Think of each update as a careful step downhill, bringing the model toward a lower loss.',
  key_points: ['Loss measures error.', 'The gradient points uphill.', 'Descent follows the negative gradient.'],
  example: 'Like walking downhill, take a step toward a lower value of the loss function.',
}

export const source = 'Gradient descent minimizes a loss function by following the negative gradient.'
export const quiz: QuizResponse = {
  quiz_id: '59d71d27-b4d9-4bde-a383-cb1f9374512b',
  question: 'What does gradient descent minimize?',
  options: [
    { id: '9f09fd56-8bc8-4940-a907-e43999f6cc81', text: 'A sorting key' },
    { id: '34c45e51-cb56-4166-8825-8d0758fd83a8', text: 'A loss function' },
    { id: 'bec72a15-0eb7-49b6-94f4-d8c9dfe10314', text: 'A network address' },
    { id: 'a1765487-d28d-4ef6-9c25-e2c62b471c65', text: 'A file size' },
  ],
}
export const quizSet = (count = 5): QuizSetResponse => ({
  questions: Array.from({ length: count }, (_, index) => index === 0 ? quiz : ({
    ...quiz,
    quiz_id: `59d71d27-b4d9-4bde-a383-${String(index).padStart(12, '0')}`,
    question: `Practice question ${index + 1}`,
    options: quiz.options.map((option, optionIndex) => ({ ...option,
      id: `9f09fd56-8bc8-4940-a907-${String(index * 4 + optionIndex).padStart(12, '0')}`,
    })),
  })),
})
export const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
})
