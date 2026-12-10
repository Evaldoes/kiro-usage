import pytest


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    # os testes existentes conferem os textos em português; test_i18n cobre o inglês
    monkeypatch.setenv("KIRO_USAGE_LANG", "pt")
