export type CameraViolationType = 'phone_usage' | 'drowsiness' | 'distraction' | 'smoking' | 'seatbelt';

export interface DetectionOutcome {
  violation_type: string;
  confidence: number;
  frame_id: string;
  verification_status: 'pending' | 'uncertain';
  violation_id: number | null;
}

export interface CameraRunResult {
  journey_id: number;
  detections_received: number;
  violations_created: number;
  uncertain_count: number;
  threshold_used: number;
  outcomes: DetectionOutcome[];
}

export interface CameraConfigInfo {
  confidence_threshold: number;
  temporal_window: number;
  note: string;
}

export const CAMERA_TYPE_LABEL: Record<string, string> = {
  phone_usage: 'Phone use',
  drowsiness: 'Drowsiness',
  distraction: 'Distraction',
  smoking: 'Smoking',
  seatbelt: 'No seatbelt',
};
