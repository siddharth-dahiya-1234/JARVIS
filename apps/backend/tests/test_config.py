import pytest
from pydantic import ValidationError

from jarvis.config import Settings


def test_configuration_defaults_are_safe_and_bounded():
    settings = Settings(_env_file=None)
    assert settings.host == "127.0.0.1"
    assert settings.task_concurrency == 8
    assert settings.provider_concurrency == 4
    assert settings.network_concurrency == 4
    assert settings.cpu_worker_concurrency == 2
    assert settings.max_active_tasks == 100


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.10"])
def test_configuration_rejects_non_loopback_api_hosts(host):
    with pytest.raises(ValidationError, match="loopback"):
        Settings(_env_file=None, host=host)


def test_configuration_rejects_short_local_session_tokens():
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(_env_file=None, local_token="too-short")


def test_configuration_rejects_invalid_resource_budgets():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, provider_concurrency=0)


def test_model_pricing_configuration_requires_valid_nonnegative_rates():
    from pydantic import ValidationError

    from jarvis.config import Settings

    settings = Settings(_env_file=None, model_pricing_json='{"test-model":{"input_per_million_usd":1.5,"output_per_million_usd":3}}')
    assert settings.model_pricing_json.startswith("{")
    with pytest.raises(ValidationError):
        Settings(model_pricing_json='{"test-model":{"input_per_million_usd":-1,"output_per_million_usd":3}}')
    with pytest.raises(ValidationError):
        Settings(_env_file=None, model_pricing_json="not-json")
