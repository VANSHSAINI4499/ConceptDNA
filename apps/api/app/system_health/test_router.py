from unittest.mock import MagicMock, patch

from app.system_health.router import get_system_health
from app.system_health.schemas import HealthCheckItem


def test_get_system_health_returns_every_real_check():
    db = MagicMock()
    admin = MagicMock()
    fake_checks = [
        HealthCheckItem(name="Database", status="operational", detail="ok"),
        HealthCheckItem(name="Migrations", status="operational", detail="ok"),
    ]
    with patch("app.system_health.router.run_all_checks", return_value=fake_checks):
        response = get_system_health(admin=admin, db=db)

    assert len(response.checks) == 2
    assert response.checks[0].name == "Database"
