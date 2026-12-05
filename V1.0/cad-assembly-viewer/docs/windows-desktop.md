# Windows Desktop Build

## Runtime requirements

- Windows 10 or later, 64-bit
- Python 3.10 or later, with `py` launcher or `python` on `PATH`
- FreeCAD 1.0 or later installed in a standard location, or configure `FREECAD_CMD`
- A local GGUF model placed in `%APPDATA%\GenCAD\runtime\models`
- A compatible inference runtime: `llama-server` on `PATH` or `llama-cpp-python` installed in the selected Python environment

The installer does not include Python, FreeCAD, inference runtimes, or model weights. The two models currently in the repository are about 3.8 GB combined. The installer includes the GenCAD desktop shell, standalone web app, local API source, and CAD conversion service.

## Prepare a development machine

From the `Chat Model` directory, install the local API dependencies:

```powershell
py -3 -m pip install -r requirements-desktop.txt
```

Copy a `.gguf` file into `%APPDATA%\GenCAD\runtime\models`. The model files in `Chat Model\models` can be copied there without being duplicated into the installer.

## Build the Windows installer

From `V1.0\cad-assembly-viewer`:

```powershell
pnpm install
pnpm desktop:dist
```

The NSIS installer is written to `release`. To run the desktop shell directly during development:

```powershell
pnpm desktop:dev
```

## Configuration

- Set `GENCAD_PYTHON` to a Python executable path when the default `py -3` / `python` discovery is unsuitable.
- Set `GENCAD_MODEL_DIR` or `GENCAD_OUTPUT_DIR` before launching the app to override the default user-data paths.
- Set `FREECAD_CMD` to the full `FreeCADCmd.exe` path if FreeCAD is not in a standard install location.
- Google OAuth credentials are not embedded in the installer. Local password sign-in remains available; Google sign-in requires OAuth environment variables to be supplied by the launching environment.

## Packaging limitations

The installer currently targets Windows x64 only. Unsigned validation artifacts may show a Windows SmartScreen publisher warning. Users need network access for Google sign-in and for any optional model downloads; local CAD generation remains on-device.

## Tagged release signing

The GitHub release workflow runs dependency, unit, browser, type-check, and
production-build gates before packaging. Publishing a tag additionally requires
the repository secrets `WINDOWS_CSC_LINK` and `WINDOWS_CSC_KEY_PASSWORD`, which
the workflow passes to electron-builder for Windows code signing. A tagged
release fails closed when either secret is missing. A manual workflow run can
still produce an unsigned validation artifact; do not publish it as a
production installer.