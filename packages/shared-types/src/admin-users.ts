// Mirrors app/admin_users/schemas.py exactly.

export interface InviteAdminRequest {
  email: string;
  full_name: string;
}

export interface AdminUserListItem {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
}

export interface AdminInviteResponse {
  admin: AdminUserListItem;
  invite_link: string;
}

export interface AdminResetPasswordResponse {
  reset_link: string;
}

export interface AdminUserUpdate {
  is_active: boolean;
}
