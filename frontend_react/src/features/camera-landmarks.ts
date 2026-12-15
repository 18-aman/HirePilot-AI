import { FaceLandmarker } from '@mediapipe/tasks-vision'
import wasmLoaderPath from '../../node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_internal.js?url'
import wasmBinaryPath from '../../node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_internal.wasm?url'

export function createCameraLandmarker() {
  return FaceLandmarker.createFromOptions({ wasmLoaderPath, wasmBinaryPath }, {
    baseOptions: { modelAssetPath: `${import.meta.env.BASE_URL}models/face_landmarker.task`, delegate: 'CPU' },
    runningMode: 'VIDEO',
    numFaces: 2,
    minFaceDetectionConfidence: .65,
    minFacePresenceConfidence: .65,
    outputFacialTransformationMatrixes: true,
  })
}

export function headPose(matrix: number[] | undefined): 'forward' | 'off-center' | 'turned' {
  if (!matrix || matrix.length !== 16 || !matrix.every(Number.isFinite)) return 'forward'
  const degrees = 180 / Math.PI
  const yaw = Math.abs(Math.atan2(matrix[2], matrix[10]) * degrees)
  const pitch = Math.abs(Math.atan2(matrix[6], Math.hypot(matrix[2], matrix[10])) * degrees)
  if (yaw >= 25 || pitch >= 22) return 'turned'
  return yaw >= 12 || pitch >= 12 ? 'off-center' : 'forward'
}

export class CameraObservations {
  private multipleSince: number | undefined
  private offCenterSince: number | undefined
  private turnedSince: number | undefined
  private lastSample: number | undefined
  private warningUntil = 0

  sample(faceCount: number, pose: ReturnType<typeof headPose>, now: number) {
    if (this.lastSample === undefined || now - this.lastSample > 1800) {
      this.multipleSince = undefined
      this.offCenterSince = undefined
      this.turnedSince = undefined
      this.warningUntil = 0
    }
    this.lastSample = now
    this.multipleSince = faceCount > 1 ? this.multipleSince ?? now : undefined
    this.offCenterSince = faceCount === 0 || pose !== 'forward' ? this.offCenterSince ?? now : undefined
    this.turnedSince = faceCount === 1 && pose === 'turned' ? this.turnedSince ?? now : undefined
    const turnedFor = this.turnedSince === undefined ? 0 : now - this.turnedSince
    if (this.offCenterSince !== undefined && now - this.offCenterSince >= 700) {
      this.warningUntil = now + 1800
    }
    return {
      multipleFaces: this.multipleSince !== undefined && now - this.multipleSince >= 4000,
      lookForward: now < this.warningUntil,
      returnToScreen: turnedFor >= 3000,
      sustainedHeadTurn: turnedFor >= 8000,
    }
  }
}
