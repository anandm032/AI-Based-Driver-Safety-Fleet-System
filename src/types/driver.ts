export interface Driver {
  id: number;
  driver_code: string;
  full_name: string;
  license_number: string;
  license_expiry: string;
  phone: string;
  status: 'active' | 'inactive' | 'suspended';
  created_at: string;
  updated_at: string;
}

export interface DriverCreateInput {
  full_name: string;
  license_number: string;
  license_expiry: string;
  phone: string;
  status?: string;
}
