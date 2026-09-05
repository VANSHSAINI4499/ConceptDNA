"""Phase 13 hardening (ADMIN_PANEL_BUILD.md): indexes on FK/filter columns
that were missing them, found via the end-to-end verification audit. Purely
additive — no column, table, or data changes.

Revision ID: 0045
Revises: 0044
Create Date: 2026-09-05

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0045"
down_revision: Union[str, None] = "0044"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_profiles_role", "profiles", ["role"])
    op.create_index("ix_profiles_is_active", "profiles", ["is_active"])
    op.create_index("ix_profiles_plan_status", "profiles", ["plan_status"])
    op.create_index("ix_profiles_plan_id", "profiles", ["plan_id"])

    op.create_index("ix_tests_student_id", "tests", ["student_id"])
    op.create_index("ix_tests_status", "tests", ["status"])
    op.create_index("ix_attempts_test_id", "attempts", ["test_id"])
    op.create_index("ix_attempts_status", "attempts", ["status"])

    op.create_index("ix_payments_status", "payments", ["status"])
    op.create_index("ix_payments_plan_id", "payments", ["plan_id"])

    op.create_index("ix_batches_is_active", "batches", ["is_active"])

    op.create_index("ix_support_tickets_status", "support_tickets", ["status"])
    op.create_index("ix_support_tickets_assigned_to", "support_tickets", ["assigned_to"])

    op.create_index("ix_test_templates_status", "test_templates", ["status"])
    op.create_index("ix_test_templates_test_type", "test_templates", ["test_type"])
    op.create_index("ix_test_templates_standard", "test_templates", ["standard"])
    op.create_index("ix_test_template_assignments_batch_id", "test_template_assignments", ["batch_id"])
    op.create_index("ix_test_template_assignments_student_id", "test_template_assignments", ["student_id"])

    op.create_index("ix_announcements_status", "announcements", ["status"])
    op.create_index("ix_announcements_target_batch_id", "announcements", ["target_batch_id"])
    op.create_index("ix_announcements_target_plan_id", "announcements", ["target_plan_id"])


def downgrade() -> None:
    op.drop_index("ix_announcements_target_plan_id", "announcements")
    op.drop_index("ix_announcements_target_batch_id", "announcements")
    op.drop_index("ix_announcements_status", "announcements")

    op.drop_index("ix_test_template_assignments_student_id", "test_template_assignments")
    op.drop_index("ix_test_template_assignments_batch_id", "test_template_assignments")
    op.drop_index("ix_test_templates_standard", "test_templates")
    op.drop_index("ix_test_templates_test_type", "test_templates")
    op.drop_index("ix_test_templates_status", "test_templates")

    op.drop_index("ix_support_tickets_assigned_to", "support_tickets")
    op.drop_index("ix_support_tickets_status", "support_tickets")

    op.drop_index("ix_batches_is_active", "batches")

    op.drop_index("ix_payments_plan_id", "payments")
    op.drop_index("ix_payments_status", "payments")

    op.drop_index("ix_attempts_status", "attempts")
    op.drop_index("ix_attempts_test_id", "attempts")
    op.drop_index("ix_tests_status", "tests")
    op.drop_index("ix_tests_student_id", "tests")

    op.drop_index("ix_profiles_plan_id", "profiles")
    op.drop_index("ix_profiles_plan_status", "profiles")
    op.drop_index("ix_profiles_is_active", "profiles")
    op.drop_index("ix_profiles_role", "profiles")
