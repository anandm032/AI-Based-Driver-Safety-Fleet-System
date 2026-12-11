export type VehicleStatus = 'available' | 'in_use' | 'maintenance';

export interface Vehicle {
  id: number;
  vehicle_code: string;
  registration_number: string;
  make: string;
  model: string;
  model_year: number;
  status: VehicleStatus;
  created_at: string;
  updated_at: string;
}

export interface VehicleCreateInput {
  registration_number: string;
  make: string;
  model: string;
  model_year: number;
}

export interface Assignment {
  id: number;
  driver_id: number;
  vehicle_id: number;
  assigned_from: string;
  assigned_to: string | null;
  notes: string;
  created_at: string;
}

export interface AssignmentHistoryEntry {
  id: number;
  driver_id: number;
  vehicle_id: number;
  driver_code: string | null;
  driver_name: string | null;
  vehicle_code: string | null;
  vehicle_registration: string | null;
  assigned_from: string;
  assigned_to: string | null;
  notes: string;
  created_at: string;
}
