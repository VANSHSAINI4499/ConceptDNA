// Mirrors app/roles_permissions/schemas.py exactly.

export interface RoleResponse {
  id: string;
  name: string;
  description: string | null;
}

export interface PermissionResponse {
  id: string;
  key: string;
  label: string;
}

export interface PermissionMatrixResponse {
  roles: RoleResponse[];
  permissions: PermissionResponse[];
  grants: Record<string, string[]>;
}

export interface SetGrantRequest {
  role_id: string;
  permission_id: string;
  granted: boolean;
}

export interface MyPermissionsResponse {
  role: string;
  permission_keys: string[];
}
