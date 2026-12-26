import hashlib
from types import SimpleNamespace

import chess
import pytest

from ml.endgames import download, syzygy


def test_ineligible_positions():
    assert syzygy.probe(chess.Board())["status"] == "ineligible"
    board = chess.Board("4k3/8/8/8/8/8/8/4K2R w K - 0 1")
    assert syzygy.probe(board)["status"] == "ineligible"


def test_uninstalled_tables_do_not_enable_engine(tmp_path, monkeypatch):
    monkeypatch.setenv("SYZYGY_PATH", str(tmp_path))
    assert syzygy.installed_path() is None
    engine = SimpleNamespace(options={"SyzygyPath": object()})
    assert syzygy.engine_options(engine, {"Threads": 1}) == {"Threads": 1}
    (tmp_path / ".verified-345").write_text(download.MANIFEST_HASH)
    assert syzygy.engine_options(engine, {"Threads": 1})["SyzygyPath"] == str(tmp_path)


def test_checksum_install_is_atomic(tmp_path, monkeypatch):
    import io
    data = b"test table data"
    monkeypatch.setattr(download, "urlopen", lambda *a, **k: io.BytesIO(data))
    expected = hashlib.sha256(data).hexdigest()
    assert download.install_file(tmp_path, "KQvK.rtbw", expected) == "KQvK.rtbw"
    assert (tmp_path / "KQvK.rtbw").read_bytes() == data
    monkeypatch.setattr(download.time, "sleep", lambda _: None)
    with pytest.raises(ValueError):
        download.install_file(tmp_path, "KRvK.rtbw", "0" * 64)
    assert not (tmp_path / "KRvK.rtbw").exists()
    assert not (tmp_path / "KRvK.rtbw.part").exists()


def test_real_tablebase_when_installed():
    if not syzygy.installed_path():
        pytest.skip("Syzygy tables are optional")
    board = chess.Board("8/8/8/4k3/8/4K3/6Q1/8 w - - 0 1")
    result = syzygy.probe(board)
    assert result["status"] == "ready"
    assert result["wdl"] == 2
    assert result["moves"] and all(m["wdl"] == 2 for m in result["moves"])
    draw = syzygy.probe(chess.Board("8/8/8/4k3/8/4K3/6B1/8 w - - 0 1"))
    assert draw["status"] == "ready" and draw["wdl"] == 0
