import shutil
import subprocess

# Maps the binary we need on PATH to the Homebrew formula that provides it.
EXTERNAL_DEPENDENCIES = {
    "tesseract": "tesseract",
}


def ensure_external_dependencies(which=shutil.which, run=subprocess.run) -> list[str]:
    installed = []
    for binary, formula in EXTERNAL_DEPENDENCIES.items():
        if which(binary) is None:
            run(["brew", "install", formula], check=True)
            installed.append(formula)
    return installed
