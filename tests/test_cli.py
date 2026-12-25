import subprocess
import sys


def test_version_flag_prints_the_name_and_version():
    result = subprocess.run(
        [sys.executable, "-m", "smolreader", "--version"], capture_output=True, text=True, check=True
    )
    assert result.stdout == "smolreader 0.0.0\n"
