from pathlib import Path

from cx_Freeze import setup

curr_dir = Path(__file__).parent.resolve()
log_dir = curr_dir.joinpath("log")
log_dir.mkdir(exist_ok=True)

build_exe_options = {
    "include_files": ["assets"],
    "no_compress": True
}

setup(
    name="tool_srt2audio",
    version="0.1.0",
    description="Convert SRT file to audio file",
    options={"build_exe": build_exe_options},
    executables=[{"script": "tool_srt2audio.py", "base": "gui"}],
)

# command python setup_srt2audio.py build_exe
