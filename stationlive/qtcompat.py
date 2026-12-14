"""Version Windows 7 / 8 : Qt 6 (PySide6) demande Windows 10. Sous Windows 7, LiveCam utilise Qt 5.15
(PySide2) : ce module le fait passer pour PySide6 et ajoute les quelques noms qui different.
A appeler avant le premier import de PySide6."""
import sys


def install():
    try:
        import PySide6  # noqa: F401
        return "PySide6"
    except ImportError:
        pass
    import PySide2
    from PySide2 import QtCore, QtGui, QtWidgets
    sys.modules["PySide6"] = PySide2
    for name in ("QtCore", "QtGui", "QtWidgets"):
        sys.modules["PySide6." + name] = getattr(PySide2, name)
    # Qt 6 : exec() ; Qt 5 : exec_()
    for cls in (QtCore.QCoreApplication, QtCore.QEventLoop, QtWidgets.QDialog, QtWidgets.QMenu,
                QtWidgets.QMessageBox, QtWidgets.QInputDialog, QtWidgets.QProgressDialog,
                QtWidgets.QFileDialog, QtWidgets.QColorDialog):
        if not hasattr(cls, "exec"):
            cls.exec = cls.exec_
    # Qt 6 : event.position() (QPointF) ; Qt 5 : event.localPos()
    for cls in (QtGui.QMouseEvent,):
        if not hasattr(cls, "position"):
            cls.position = cls.localPos
    for name in ("QAction", "QShortcut", "QActionGroup"):     # passes de QtWidgets a QtGui dans Qt 6
        if not hasattr(QtGui, name):
            setattr(QtGui, name, getattr(QtWidgets, name))
    # ecrans haute resolution : automatique dans Qt 6, a demander dans Qt 5
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)
    return "PySide2"
