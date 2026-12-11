export type ViolationType = 'phone_usage' | 'drowsiness' | 'distraction' | 'smoking' | 'seatbelt' | 'overspeed';

export interface Violation {
  id: number;
  driver_id: number;
  vehicle_id: number;
  journey_id: number | null;
  violation_type: ViolationType;
  severity: 'minor' | 'major' | 'critical';
  confidence: number;
  verification_status: 'pending' | 'verified' | 'rejected' | 'uncertain';
  source: 'camera' | 'gps' | 'sensor' | 'manual' | 'system';
  description: string;
  occurred_at: string;
  created_at: string;
}
