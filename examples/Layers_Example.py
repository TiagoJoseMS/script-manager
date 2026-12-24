# -*- coding: utf-8 -*-
"""
Layers Example
Description: Lists the layers of the current project, showing print() output in the Script Manager console
"""

from qgis.PyQt.QtWidgets import QMessageBox
from qgis.core import QgsProject, QgsVectorLayer


def main():
    print("Starting example script...")

    project = QgsProject.instance()
    layers = project.mapLayers()
    print(f"Project: {project.baseName() or '(unsaved)'}")
    print(f"Layers found: {len(layers)}")

    if not layers:
        message = "No layers loaded in the project."
        print(message)
    else:
        names = []
        for i, layer in enumerate(layers.values(), 1):
            kind = "Vector" if isinstance(layer, QgsVectorLayer) else "Raster/Other"
            line = f"{i}. {layer.name()} ({kind})"
            print(f"  {line}")
            names.append(line)
        message = f"Layers in project ({len(layers)}):\n" + "\n".join(names)

    QMessageBox.information(None, "Layer Information", message)
    print("Done.")


if __name__ == "__main__":
    main()
