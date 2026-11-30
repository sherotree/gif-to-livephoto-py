"""CLI tests."""

from __future__ import annotations

from gif_to_livephoto.cli import main
from gif_to_livephoto.ffmpeg_utils import check_ffmpeg


def test_cli_check_success(capsys):
    if not check_ffmpeg():
        code = main(["--check"])
        assert code == 1
        err = capsys.readouterr().err
        assert "ffmpeg is not installed" in err
        return

    code = main(["--check"])
    assert code == 0
    out = capsys.readouterr().out
    assert "ffmpeg is installed" in out


def test_cli_convert(sample_gif_path, tmp_path, capsys):
    if not check_ffmpeg():
        return

    output = tmp_path / "cli.livp"
    code = main([str(sample_gif_path), str(output)])
    assert code == 0
    assert output.is_file()
    assert "Created:" in capsys.readouterr().out


def test_cli_missing_input(tmp_path, capsys):
    code = main([str(tmp_path / "missing.gif")])
    assert code == 1
    assert "not found" in capsys.readouterr().err
