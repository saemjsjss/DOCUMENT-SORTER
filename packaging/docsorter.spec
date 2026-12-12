# PyInstaller spec: one folder holding two exes that share the same libraries.
#   DocumentSorter.exe      the window (no console)
#   docsorter-cli.exe       sort / bench from a terminal
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = SPECPATH + "\\.."
datas = collect_data_files("rapidocr_onnxruntime") + [(ROOT + "\\src\\docsorter\\ui", "docsorter\\ui")]
binaries = collect_dynamic_libs("pypdfium2") + collect_dynamic_libs("pypdfium2_raw") + collect_dynamic_libs("zxingcpp") + collect_dynamic_libs("onnxruntime")
hidden = collect_submodules("webview") + ["zxingcpp", "pypdfium2_raw"]


def analysis(script):
    return Analysis([script], pathex=[ROOT + "\\src"], binaries=binaries, datas=datas, hiddenimports=hidden,
                    excludes=["tkinter", "matplotlib", "IPython", "pytest"], noarchive=False)


gui = analysis(ROOT + "\\packaging\\entry_gui.py")
cli = analysis(ROOT + "\\packaging\\entry_cli.py")
gui_exe = EXE(PYZ(gui.pure), gui.scripts, [], exclude_binaries=True, name="DocumentSorter", console=False)
cli_exe = EXE(PYZ(cli.pure), cli.scripts, [], exclude_binaries=True, name="docsorter-cli", console=True)
COLLECT(gui_exe, gui.binaries, gui.datas, cli_exe, cli.binaries, cli.datas, name="DocumentSorter")
