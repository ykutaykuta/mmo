from cx_Freeze import setup

build_exe_options = {
    "include_files": [],
    "no_compress": True,
}

build_msi_options = {
    "initial_target_dir": "[ProgramFilesFolder]\\ykuta\\Srt2Audio",
    "upgrade_code": "{F93B6C81-CBFB-4F6F-9319-DEA055BE9C41}",
}

setup(
    name="tool_srt2audio",
    version="0.1.0",
    description="Convert SRT file to audio file",
    options={
        "build_exe": build_exe_options,
        "bdist_msi": build_msi_options,
    },
    executables=[{"script": "main_srt2audio.py", "base": "gui"}],
)

# python setup_srt2audio.py build_exe
# python setup_srt2audio.py bdist_msi
