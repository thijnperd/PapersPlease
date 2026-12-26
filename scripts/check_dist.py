"""Install each local distribution in its own clean venv and exercise its public interfaces."""

import json
import os
import subprocess
import sys
import tempfile
import venv
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path


def smoke():
    # Executed with the new interpreter under -I, outside the source tree.
    import papersplease

    assert Path(papersplease.__file__).is_relative_to(sys.prefix)
    assert files("papersplease").joinpath("mascot.png").read_bytes().startswith(b"\x89PNG")
    expected = version("papersplease")
    assert expected == papersplease.__version__
    cli = Path(sys.executable).with_name("papersplease.exe" if os.name == "nt" else "papersplease")

    def run(*args, stdin=""):
        return subprocess.check_output(args, input=stdin, encoding="utf-8", timeout=30).strip()

    assert (
        run(cli, "--version")
        == run(sys.executable, "-m", "papersplease", "--version")
        == (f"papersplease {expected}")
    )
    assert "check" in run(cli, "--help")
    assert "Police Little Pierre" in run(cli, "mascot")
    intent = "effect of sleep on depression"
    titles = [
        "Sleep predicts depression",
        "Association between sleep and depression",
        "Depression affects sleep",
    ]
    checked = json.loads(run(cli, "check", intent, "-", "--json", stdin="\n".join(titles)))
    assert checked["counts"] == {"in_scope": 1, "adjacent": 1, "out_of_scope": 1}

    request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
    call = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "screen_papers",
            "arguments": {
                "intent": intent,
                "papers": [{"title": titles[1], "abstract": "Sleep duration predicts depression."}],
            },
        },
    }
    replies = run(cli, "mcp", stdin=json.dumps(request) + "\n" + json.dumps(call) + "\n")
    init, result = [json.loads(line)["result"] for line in replies.splitlines()]
    assert init["serverInfo"]["version"] == expected
    payload = result["structuredContent"]
    assert payload["schema_version"] == 1
    assert payload["results"][0]["scope"]["bucket"] == "in_scope"
    print(f"Verified PapersPlease {expected} at {papersplease.__file__}")


def check_dist():
    script = Path(__file__).resolve()
    for pattern in ("*.whl", "*.tar.gz"):
        [artifact] = Path("dist").resolve().glob(pattern)
        print(f"Testing {artifact.name}", flush=True)
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "env"
            venv.create(root, with_pip=True)
            python = root / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            pip = [python, "-I", "-m", "pip"]
            # The source distribution needs a build backend. The wheel must
            # install with no index and no runtime dependencies.
            options = ["--no-index"] if artifact.suffix == ".whl" else []
            subprocess.run([*pip, "install", "--no-deps", *options, artifact], cwd=work, check=True)
            subprocess.run([*pip, "check"], cwd=work, check=True)
            env = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("PAPERSPLEASE_", "OPENAI_", "PYTHONPATH"))
            }
            env.update(PAPERSPLEASE_NO_CACHE="1", PYTHONUTF8="1")
            subprocess.run([python, "-I", script, "--smoke"], cwd=work, env=env, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke"]:
        smoke()
    else:
        check_dist()
