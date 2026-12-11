type Entry = Record<string, unknown>
export const record = (value: unknown): Entry => value && typeof value === 'object' && !Array.isArray(value) ? value as Entry : {}
export const text = (value: unknown) => typeof value === 'string' && value.trim() ? value : undefined
export const records = (value: unknown) => Array.isArray(value) ? value.map(record) : []
export const list = (value: unknown) => Array.isArray(value) ? value.flatMap((item) => text(item) ?? []) : []
export const rating = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? value : undefined

export function normalizeTurn(turn: Entry) {
  const evaluation = record(turn.evaluation)
  const method = text(turn.scoring_method) ?? text(evaluation.evaluation_method)
  const version = text(turn.scoring_version) ?? text(evaluation.evaluator_version) ?? text(turn.interview_evaluator_version)
  const mode = text(turn.interview_evaluator_mode)
  return {
    id: text(turn.turn_id),
    question: text(turn.question),
    answer: text(turn.answer),
    competency: text(turn.competency),
    rating: rating(evaluation.technical_correctness_rating),
    feedback: text(evaluation.feedback),
    outcome: text(evaluation.answer_outcome),
    method,
    version,
    mode,
    status: text(turn.status) ?? text(evaluation.status),
    rubricStatus: text(turn.rubric_status),
    followUp: Boolean(turn.parent_turn_id),
    criteria: records(evaluation.criterion_assessments),
    grounding: record(turn.grounding),
  }
}

export function scoringLabel(method?: string) {
  if (method === 'original') return 'Original scorer'
  if (method === 'rubric' || /^rubric-v\d+$/.test(method ?? '')) return 'Rubric scorer (experimental)'
  if (method === 'original_pending_rubric_review') return 'Original scorer (rubric review pending)'
  if (method?.includes('fallback')) return 'Fallback scorer: ' + method.replaceAll('_', ' ')
  return method?.replaceAll('_', ' ')
}

export function safeSourceUrl(value: unknown) {
  if (typeof value !== 'string') return undefined
  try {
    const link = new URL(value)
    if (link.protocol === 'https:' && !link.username && !link.password) return link.href
  } catch { /* Only a verified URL should become a link. */ }
  return undefined
}
