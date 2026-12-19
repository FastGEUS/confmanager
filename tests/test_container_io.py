import sys
from pathlib import Path


def test_dump_stream_and_captured_output(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from containers import run

    target = tmp_path / "test.dump"
    with target.open("wb") as stream:
        run(
            sys.executable,
            "-c",
            "import sys; sys.stdout.buffer.write(bytes(range(256)))",
            stdout=stream,
        )
    assert target.read_bytes() == bytes(range(256))
    assert run(sys.executable, "-c", "print(123)", capture=True) == "123"
