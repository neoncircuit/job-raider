"""Tests for the configuration files that the health check requires."""

from pathlib import Path

from src.health.health_check import ConfigurationCheck, HealthStatus

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def test_required_config_files_exist_and_are_valid() -> None:
    """The health check passes with the config folder of the repository."""
    result = ConfigurationCheck(config_dir=str(CONFIG_DIR)).check()

    assert result.status == HealthStatus.HEALTHY, result.message


def test_scoring_config_is_not_required() -> None:
    """No code reads a scoring config file, so its absence is not a fault."""
    assert "scoring_config.yaml" not in ConfigurationCheck().required_configs
