export interface SensorEvent {
  id: number;
  device_id: string;
  sensor_type: 'mq3' | 'gps' | 'camera' | 'buzzer';
  event_type: 'connected' | 'disconnected' | 'warmup' | 'failure' | 'calibration';
  is_simulation: boolean;
  detail: string;
  created_at: string;
}
