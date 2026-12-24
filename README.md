# Script Manager for QGIS

QGIS plugin to organize, check and run PyQGIS scripts from a menu or a visual browser. Works with QGIS 3 (Qt5) and QGIS 4 (Qt6), in English and Brazilian Portuguese.

> **Updating from 1.1 or older? Back up your scripts first** (*Script Manager → Open Scripts Folder*). Those versions kept the scripts inside the plugin folder, which QGIS deletes on every update. After updating, copy them to the new folder. From 1.2.0 on, updates no longer affect your scripts.

## Features

- **Script Browser**: script list with descriptions and a console that shows `print()` output and errors while the script runs
- **Quick Access**: run scripts straight from the menu
- **Categories**: subfolders of the scripts folder become categories
- **Automatic monitoring**: new, changed and removed scripts are detected automatically
- **Risk check**: before running a script that changes files, starts external programs or executes dynamic code, the plugin lists those operations with their line numbers and asks for confirmation
- **Error handling**: errors are caught and shown with the script's traceback; scripts with syntax errors are listed with the error
- **Configurable folder**: by default in your QGIS profile, so your scripts are kept when the plugin is updated

Scripts run with the same permissions as QGIS. The risk check is a warning, not a sandbox: only run scripts you trust.

## Installation

In QGIS, open **Plugins → Manage and Install Plugins**, search for "Script Manager" and click **Install Plugin**.

Plugin page: https://plugins.qgis.org/plugins/script_manager/

## Usage

1. Open **Script Manager → Open Scripts Folder** and copy your `.py` files there. Create subfolders if you want categories.
2. Open **Script Manager → Script Browser**, select a script and click **Execute Script**, or run it from **Quick Access**.
3. To use another folder, open **Script Manager → Scripts Folder...**

The output of scripts run from Quick Access goes to the *Script Manager* tab of the QGIS log (**View → Panels → Log Messages**).

### Script format

The description shown by the plugin comes from a `Description:` line (or `Descrição:`) in the docstring:

```python
# -*- coding: utf-8 -*-
"""
Layer count
Description: Shows how many layers the project has
"""

from qgis.core import QgsProject


def main():
    layers = QgsProject.instance().mapLayers()
    print(f"Project has {len(layers)} layers")


if __name__ == "__main__":
    main()
```

For scripts that work in QGIS 3 and QGIS 4, import Qt from `qgis.PyQt` (never from `PyQt5` or `PyQt6`) and use full enum names, such as `QMessageBox.StandardButton.Yes`.

## Requirements

QGIS 3.16 or later, on Windows, macOS or Linux. No additional Python packages.

## Changelog

### 1.2.0
- New: scripts are stored in the QGIS profile, and the folder can be changed (suggested by [@IAmMalteC](https://github.com/IAmMalteC) in #3)
- New: subfolders become categories in the browser and in Quick Access
- New: output is shown while the script runs
- New: the risk check analyses the code, ignoring comments and text, and shows the line numbers
- New: scripts with syntax errors are listed with the error instead of disappearing
- Changed: the menu is now placed before the Help menu
- Changed: output of scripts run from Quick Access goes to the QGIS log
- Changed: minimum version is now QGIS 3.16
- Fixed: the browser ran risky scripts before showing the warning
- Fixed: output printed before an error was lost and appeared in the next run
- Fixed: file monitoring continued after disabling the plugin
- Fixed: the status bar style of QGIS was overwritten
- Fixed: calls that failed with Qt6 (QGIS 4)
- Fixed: texts hard to read in dark themes

### 1.1.0
- Fixed: Refresh List closed the Script Browser (reported by [@klaudiamiekina](https://github.com/klaudiamiekina) in #2)

### 1.0
- Initial release

## Contributing

Bug reports and suggestions: https://github.com/TiagoJoseMS/script-manager/issues

## License

GNU General Public License v2.0. See [LICENSE](LICENSE).

## Author

Tiago José M Silva · [@TiagoJoseMS](https://github.com/TiagoJoseMS)
