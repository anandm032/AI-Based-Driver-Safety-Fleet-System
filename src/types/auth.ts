export interface User {
  id: number;
  username: string;
  email: string;
  role: 'admin' | 'fleet_manager' | 'driver';
  driver_id: number | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}
