export type VoicePhase = 'DEVICE_CHECK' | 'READY' | 'INTERVIEWER_SPEAKING' | 'WAITING_FOR_SPEECH' |
  'RECORDING_ANSWER' | 'SILENCE_DETECTED' | 'SUBMITTING' | 'QUESTION_LOADING' | 'COMPLETED' | 'RECOVERY' | 'ERROR'

export type VoiceEvent = 'devices' | 'speak' | 'spoken' | 'onset' | 'quiet' | 'resumed' | 'finish' | 'sent' |
  'complete' | 'recover' | 'fail'

const transitions: Record<VoicePhase, Partial<Record<VoiceEvent, VoicePhase>>> = {
  DEVICE_CHECK: { devices: 'READY' },
  READY: { speak: 'INTERVIEWER_SPEAKING' },
  INTERVIEWER_SPEAKING: { spoken: 'WAITING_FOR_SPEECH' },
  WAITING_FOR_SPEECH: { onset: 'RECORDING_ANSWER', finish: 'SUBMITTING' },
  RECORDING_ANSWER: { quiet: 'SILENCE_DETECTED', finish: 'SUBMITTING' },
  SILENCE_DETECTED: { resumed: 'RECORDING_ANSWER', finish: 'SUBMITTING' },
  SUBMITTING: { sent: 'QUESTION_LOADING' },
  QUESTION_LOADING: {},
  COMPLETED: {},
  RECOVERY: { devices: 'READY' },
  ERROR: { devices: 'READY' },
}

export function voiceTransition(phase: VoicePhase, event: VoiceEvent): VoicePhase {
  if (phase === 'COMPLETED') return phase
  if (event === 'complete') return 'COMPLETED'
  if (event === 'fail') return 'ERROR'
  if (event === 'recover') return 'RECOVERY'
  return transitions[phase][event] ?? phase
}
