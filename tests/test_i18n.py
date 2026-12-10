from kiro_usage import cli
from kiro_usage.i18n import L, lang


def test_lang_detection(monkeypatch):
    for v in ("KIRO_USAGE_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(v, raising=False)
    assert lang() == "en"
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    assert lang() == "pt" and L("a", "b") == "b"
    monkeypatch.setenv("KIRO_USAGE_LANG", "en")  # override explícito vence o locale
    assert lang() == "en"


def test_english_output(monkeypatch, capsys):
    monkeypatch.setenv("KIRO_USAGE_LANG", "en")
    cli.main(["--demo", "--plan"])
    cli.main(["--demo"])
    out = capsys.readouterr().out
    assert "credits" in out and "left" in out and "Sessions:" in out and "créditos" not in out
    cli.DEMO = False
