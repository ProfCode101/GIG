import type { NormalizedLandmark } from '@mediapipe/tasks-vision'
import type { FaceBounds, FacePose } from './types'

export function getFaceBounds(landmarks: NormalizedLandmark[], frameWidth: number, frameHeight: number): FaceBounds {
  let left = 1
  let right = 0
  let top = 1
  let bottom = 0

  for (const landmark of landmarks) {
    left = Math.min(left, landmark.x)
    right = Math.max(right, landmark.x)
    top = Math.min(top, landmark.y)
    bottom = Math.max(bottom, landmark.y)
  }

  const paddingX = (right - left) * 0.08
  const paddingY = (bottom - top) * 0.08
  const x = Math.max(0, left - paddingX)
  const y = Math.max(0, top - paddingY)

  return {
    frameWidth,
    frameHeight,
    x: x * frameWidth,
    y: y * frameHeight,
    width: (Math.min(1, right + paddingX) - x) * frameWidth,
    height: (Math.min(1, bottom + paddingY) - y) * frameHeight,
  }
}

export function getFacePose(matrix: number[]): FacePose {
  const degrees = 180 / Math.PI

  return {
    yaw: Math.atan2(matrix[8], matrix[10]) * degrees,
    pitch: Math.atan2(matrix[9], Math.hypot(matrix[8], matrix[10])) * degrees,
  }
}

export function isLookingStraight(pose: FacePose) {
  return Math.abs(pose.yaw) <= 12 && Math.abs(pose.pitch) <= 15
}

export function hasMovedHead(pose: FacePose, baseline: FacePose) {
  return Math.abs(pose.yaw - baseline.yaw) >= 18 || Math.abs(pose.pitch - baseline.pitch) >= 18
}

export function captureStraightFace(video: HTMLVideoElement): Promise<Blob | null> {
  const canvas = document.createElement('canvas')
  const scale = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight))
  canvas.width = Math.round(video.videoWidth * scale)
  canvas.height = Math.round(video.videoHeight * scale)
  const context = canvas.getContext('2d')
  if (!context) return Promise.resolve(null)

  context.drawImage(video, 0, 0, canvas.width, canvas.height)
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
}
