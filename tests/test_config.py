import config


def fake_config(tmp_path, text):
    path = tmp_path / "pyproject.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_env_override_wins(monkeypatch, tmp_path):
    path = fake_config(tmp_path, '[tool.calendarly]\nmodel = "file-model"')
    monkeypatch.setenv("CALENDARLY_MODEL", "some_override")
    result = config.load_model(path)
    assert result == "some_override"


def test_env_override_stripped(monkeypatch, tmp_path):
    path = fake_config(tmp_path, '[tool.calendarly]\nmodel = "file-model"')
    monkeypatch.setenv("CALENDARLY_MODEL", "   some_override ")
    result = config.load_model(path)
    assert result == "some_override"


def test_model_from_file(monkeypatch, tmp_path):
    path = fake_config(tmp_path, '[tool.calendarly]\nmodel = "file-model"')
    monkeypatch.delenv("CALENDARLY_MODEL", raising=False)
    result = config.load_model(path)
    assert result == "file-model"


def test_missing_file(monkeypatch, capsys, tmp_path):
    path = tmp_path / "pyproject.toml"
    monkeypatch.delenv("CALENDARLY_MODEL", raising=False)
    result = config.load_model(path)
    assert result == config.DEFAULT_MODEL
    out = capsys.readouterr().out
    assert "Model name not found." in out


def test_invalid_toml(monkeypatch, capsys, tmp_path):
    path = fake_config(tmp_path, '[tool.calendarly\nmodel = "file-model"')
    monkeypatch.delenv("CALENDARLY_MODEL", raising=False)
    result = config.load_model(path)
    assert result == config.DEFAULT_MODEL
    out = capsys.readouterr().out
    assert "Model name not found." in out


def test_missing_key(monkeypatch, capsys, tmp_path):
    path = fake_config(tmp_path, '[tool.badkey]\nmodel = "file-model"')
    monkeypatch.delenv("CALENDARLY_MODEL", raising=False)
    result = config.load_model(path)
    assert result == config.DEFAULT_MODEL
    out = capsys.readouterr().out
    assert "Model name not found." in out


def test_wrong_type(monkeypatch, capsys, tmp_path):
    path = fake_config(tmp_path, "[tool.calendarly]\nmodel = 100")
    monkeypatch.delenv("CALENDARLY_MODEL", raising=False)
    result = config.load_model(path)
    assert result == config.DEFAULT_MODEL
    out = capsys.readouterr().out
    assert "Model name not found." in out


def test_blank_model(monkeypatch, capsys, tmp_path):
    path = fake_config(tmp_path, '[tool.calendarly]\nmodel = "   "')
    monkeypatch.delenv("CALENDARLY_MODEL", raising=False)
    result = config.load_model(path)
    assert result == config.DEFAULT_MODEL
    out = capsys.readouterr().out
    assert "Model name not found." in out


def test_blank_env_ignored(monkeypatch, tmp_path):
    path = fake_config(tmp_path, '[tool.calendarly]\nmodel = "test-file"')
    monkeypatch.setenv("CALENDARLY_MODEL", "   ")
    result = config.load_model(path)
    assert result == "test-file"
