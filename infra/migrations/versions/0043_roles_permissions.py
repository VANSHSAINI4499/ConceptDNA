"""Roles & Permissions (ADMIN_PANEL_BUILD.md Phase 12): a real roles/
permissions/role_permissions schema, seeded with the two MVP roles
(student, admin) and the 36 admin sidebar modules as permissions, with
every module granted to admin by default (matching today's behavior
exactly) and none granted to student. Sidebar-visibility scope only — the
backend's require_admin dependency is untouched by this table (see the
Phase 12 build log for the scope decision). Purely additive.

Revision ID: 0043
Revises: 0042
Create Date: 2026-09-05

"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0043"
down_revision: Union[str, None] = "0042"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Mirrors app/roles_permissions/models.py's PERMISSION_KEYS exactly.
_PERMISSIONS = [
    ("dashboard", "Dashboard"), ("analytics", "Analytics"),
    ("students", "Students"), ("consent-review", "Consent Review"), ("batches", "Batches"),
    ("enrollments", "Enrollments"),
    ("study-material", "Study Material"), ("subjects", "Subjects"), ("chapters", "Chapters"),
    ("test-library", "Test Library"), ("create-test", "Create Test"), ("live-tests", "Live Tests"),
    ("test-analytics", "Test Analytics"),
    ("question-bank", "Question Bank"), ("question-papers", "Question Paper + Answer Key"),
    ("ai-question-studio", "AI Question Studio"), ("review-queue", "Review Queue"),
    ("question-analytics", "Question Analytics"), ("uploads", "Uploads"),
    ("bulk-approve", "Bulk Approve"), ("integrity-review", "Integrity Review"),
    ("failed-jobs", "Failed Jobs"),
    ("ai-analysis", "AI Analysis"), ("adaptive-engine", "Adaptive Engine"),
    ("recommendations", "Recommendations"),
    ("notifications", "Notifications"), ("announcements", "Announcements"),
    ("support-tickets", "Support Tickets"),
    ("subscriptions", "Subscriptions"), ("payments", "Payments"), ("coupons", "Coupons"),
    ("admin-users", "Admin Users"), ("roles-permissions", "Roles & Permissions"),
    ("audit-logs", "Audit Logs"), ("system-health", "System Health"), ("settings", "Settings"),
]


def upgrade() -> None:
    roles_table = op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=50), nullable=False, unique=True),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    permissions_table = op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.String(length=50), nullable=False, unique=True),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    role_permissions_table = op.create_table(
        "role_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("granted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )

    student_role_id = uuid.uuid4()
    admin_role_id = uuid.uuid4()
    op.bulk_insert(
        roles_table,
        [
            {"id": student_role_id, "name": "student", "description": "A NEET-prep student account."},
            {"id": admin_role_id, "name": "admin", "description": "Full admin panel access."},
        ],
    )

    permission_ids = {key: uuid.uuid4() for key, _label in _PERMISSIONS}
    op.bulk_insert(
        permissions_table,
        [{"id": permission_ids[key], "key": key, "label": label} for key, label in _PERMISSIONS],
    )

    # Every module granted to admin by default — matches today's
    # role == "admin" behavior exactly, so this migration changes nothing
    # observable until an admin actually edits the matrix.
    op.bulk_insert(
        role_permissions_table,
        [{"id": uuid.uuid4(), "role_id": admin_role_id, "permission_id": pid} for pid in permission_ids.values()],
    )


def downgrade() -> None:
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
