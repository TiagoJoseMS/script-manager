# -*- coding: utf-8 -*-
"""
Script Manager Plugin for QGIS
Organizes, checks and runs PyQGIS scripts, showing their output in real time.
Compatible with Qt5 (QGIS 3) and Qt6 (QGIS 4).
Author: Tiago José M Silva
"""

import ast
import configparser
import importlib
import io
import os
import shutil
import sys
import time
import traceback

from qgis.PyQt.QtCore import (QT_VERSION_STR, QEventLoop, QFileSystemWatcher, QObject, QTimer, QUrl, Qt,
                              pyqtSignal)
from qgis.PyQt.QtGui import QDesktopServices, QFont, QTextCursor
from qgis.PyQt.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMenu,
                                 QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTabWidget,
                                 QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

try:
    from qgis.PyQt.QtGui import QAction
except ImportError:
    from qgis.PyQt.QtWidgets import QAction

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsSettings
from qgis.utils import iface

QT_VERSION = int(QT_VERSION_STR.split('.')[0])
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_TAG = "Script Manager"
SETTINGS_KEY = "ScriptManager/scripts_dir"
MIGRATED_KEY = "ScriptManager/legacy_migrated"
USER_ROLE = Qt.ItemDataRole.UserRole


def _message_level(name):
    enum = getattr(Qgis, 'MessageLevel', None)
    if enum is not None and hasattr(enum, name):
        return getattr(enum, name)
    return getattr(Qgis, name)


LEVEL_INFO = _message_level('Info')
LEVEL_WARNING = _message_level('Warning')
LEVEL_CRITICAL = _message_level('Critical')
LEVEL_SUCCESS = _message_level('Success')


def log(message, level=LEVEL_INFO):
    QgsMessageLog.logMessage(message, LOG_TAG, level)


def bold_font(widget, size=None):
    font = QFont(widget.font())
    font.setBold(True)
    if size:
        font.setPointSize(size)
    return font


def plugin_version():
    parser = configparser.RawConfigParser()
    try:
        parser.read(os.path.join(PLUGIN_DIR, 'metadata.txt'), encoding='utf-8')
        return parser.get('general', 'version')
    except Exception:
        return ''


TRANSLATIONS = {
    'en': {
        'script_manager': 'Script Manager',
        'script_browser': 'Script Browser',
        'quick_access': 'Quick Access',
        'reload_scripts': 'Reload Scripts',
        'open_scripts_folder': 'Open Scripts Folder',
        'scripts_folder_settings': 'Scripts Folder...',
        'about': 'About',
        'no_scripts_found': 'No scripts found',
        'available_scripts': 'Available Scripts',
        'scripts_found': 'scripts found',
        'select_script': 'Select a script',
        'description': 'Description',
        'location': 'Location',
        'file': 'File',
        'category': 'Category',
        'default_description': 'PyQGIS script',
        'execute_script': 'Execute Script',
        'running': 'Running...',
        'refresh_list': 'Refresh List',
        'open_folder': 'Open Folder',
        'close': 'Close',
        'output': 'Output',
        'console_output': 'Console Output',
        'clear_output': 'Clear Output',
        'console_placeholder': 'The output of the script (print() and errors) will appear here while it runs.',
        'executing': 'Executing: {name}',
        'path': 'Path: {path}',
        'risky_accepted': 'Potentially risky operations (run confirmed by the user):',
        'execution_ok': 'Finished successfully in {seconds:.2f} s',
        'execution_failed': 'Finished with errors in {seconds:.2f} s',
        'execution_cancelled': 'Execution cancelled by the user',
        'script_executed': 'Script executed: {name}',
        'script_failed': 'Error executing script: {name}',
        'script_cancelled': 'Execution cancelled: {name}',
        'scripts_reloaded': 'Scripts reloaded ({count})',
        'no_scripts_warning': 'No scripts found in the scripts folder',
        'error_opening_folder': 'Could not open the folder',
        'output_captured': 'Output of {name}',
        'risk_title': 'Potentially risky operations',
        'risk_intro': (
            'This script uses operations that can change files, run external programs or execute dynamic '
            'code:'
        ),
        'risk_question': 'Do you want to run it anyway?',
        'risk_line': 'Line {line}: {name}()',
        'syntax_error': 'syntax error',
        'syntax_error_desc': 'This script cannot be run because it has a syntax error:',
        'folder_dialog_title': 'Scripts Folder',
        'folder_current': 'Scripts are read from this folder:',
        'folder_hint': (
            'The default folder is inside your QGIS profile, so your scripts are kept when the plugin is '
            'updated.'
        ),
        'folder_change': 'Change...',
        'folder_default': 'Restore Default',
        'folder_choose': 'Choose the scripts folder',
        'folder_updated': 'Scripts folder set to {path}',
        'folder_not_writable': 'The selected folder cannot be written to:\n{path}',
        'folder_missing': 'The configured scripts folder was not found ({path}). Using the default folder.',
        'migrated': '{count} script(s) copied from the old plugin folder to {path}',
        'error': 'Error',
        'script_error': 'Script Error',
        'check_log': 'See the Script Manager tab of the QGIS log for details.',
        'tooltip_browser': 'Browse scripts, read their descriptions and run them with output capture',
        'tooltip_reload': 'Read the scripts folder again',
        'tooltip_folder': 'Open the folder where the scripts are stored',
        'tooltip_folder_settings': 'Choose where the scripts are stored',
        'tooltip_about': 'Information about Script Manager',
        'about_subtitle': 'Organize, check and run PyQGIS scripts',
        'about_description': (
            'Script Manager lists the PyQGIS scripts of a folder, shows their descriptions and runs them '
            'inside QGIS, capturing print() output and errors.'
        ),
        'key_features': 'Features',
        'feature_browser': '<b>Script Browser:</b> descriptions, real-time output console and detailed error messages',
        'feature_quick': '<b>Quick Access:</b> run scripts straight from the menu; subfolders become submenus',
        'feature_monitor': '<b>Automatic monitoring:</b> new and changed scripts are detected automatically',
        'feature_check': (
            '<b>Risk check:</b> warns before running scripts that change files, run external programs or '
            'execute dynamic code'
        ),
        'feature_errors': '<b>Error handling:</b> errors are caught and reported without closing QGIS',
        'feature_folder': '<b>Configurable folder:</b> by default in your QGIS profile, kept across plugin updates',
        'note_trust': (
            'Scripts run with the same permissions as QGIS. The risk check is a warning, not a sandbox: '
            'only run scripts you trust.'
        ),
        'scripts_location': 'Scripts folder',
        'currently_loaded': 'Scripts loaded',
        'getting_started': 'Getting started',
        'getting_started_1': 'Put your .py files in the scripts folder (subfolders become categories).',
        'getting_started_2': 'Use "Script Browser" to read descriptions and run scripts with output capture.',
        'getting_started_3': 'Use "Quick Access" to run a script straight from the menu.',
        'getting_started_4': 'Add a "Description:" line to the docstring to describe the script.',
        'script_format': 'Script format example',
    },
    'pt_BR': {
        'script_manager': 'Gerenciador de Scripts',
        'script_browser': 'Navegador de Scripts',
        'quick_access': 'Acesso Rápido',
        'reload_scripts': 'Recarregar Scripts',
        'open_scripts_folder': 'Abrir Pasta de Scripts',
        'scripts_folder_settings': 'Pasta de Scripts...',
        'about': 'Sobre',
        'no_scripts_found': 'Nenhum script encontrado',
        'available_scripts': 'Scripts Disponíveis',
        'scripts_found': 'scripts encontrados',
        'select_script': 'Selecione um script',
        'description': 'Descrição',
        'location': 'Localização',
        'file': 'Arquivo',
        'category': 'Categoria',
        'default_description': 'Script PyQGIS',
        'execute_script': 'Executar Script',
        'running': 'Executando...',
        'refresh_list': 'Atualizar Lista',
        'open_folder': 'Abrir Pasta',
        'close': 'Fechar',
        'output': 'Saída',
        'console_output': 'Saída do Console',
        'clear_output': 'Limpar Saída',
        'console_placeholder': 'A saída do script (print() e erros) aparece aqui enquanto ele roda.',
        'executing': 'Executando: {name}',
        'path': 'Caminho: {path}',
        'risky_accepted': 'Operações potencialmente arriscadas (execução confirmada pelo usuário):',
        'execution_ok': 'Concluído com sucesso em {seconds:.2f} s',
        'execution_failed': 'Concluído com erros em {seconds:.2f} s',
        'execution_cancelled': 'Execução cancelada pelo usuário',
        'script_executed': 'Script executado: {name}',
        'script_failed': 'Erro ao executar o script: {name}',
        'script_cancelled': 'Execução cancelada: {name}',
        'scripts_reloaded': 'Scripts recarregados ({count})',
        'no_scripts_warning': 'Nenhum script encontrado na pasta de scripts',
        'error_opening_folder': 'Não foi possível abrir a pasta',
        'output_captured': 'Saída de {name}',
        'risk_title': 'Operações potencialmente arriscadas',
        'risk_intro': (
            'Este script usa operações que podem alterar arquivos, executar programas externos ou executar '
            'código dinâmico:'
        ),
        'risk_question': 'Deseja executá-lo mesmo assim?',
        'risk_line': 'Linha {line}: {name}()',
        'syntax_error': 'erro de sintaxe',
        'syntax_error_desc': 'Este script não pode ser executado porque tem um erro de sintaxe:',
        'folder_dialog_title': 'Pasta de Scripts',
        'folder_current': 'Os scripts são lidos desta pasta:',
        'folder_hint': (
            'A pasta padrão fica no seu perfil do QGIS, então seus scripts são mantidos quando o plugin é '
            'atualizado.'
        ),
        'folder_change': 'Alterar...',
        'folder_default': 'Restaurar Padrão',
        'folder_choose': 'Escolha a pasta de scripts',
        'folder_updated': 'Pasta de scripts definida como {path}',
        'folder_not_writable': 'Não é possível gravar na pasta escolhida:\n{path}',
        'folder_missing': 'A pasta de scripts configurada não foi encontrada ({path}). Usando a pasta padrão.',
        'migrated': '{count} script(s) copiado(s) da pasta antiga do plugin para {path}',
        'error': 'Erro',
        'script_error': 'Erro no Script',
        'check_log': 'Veja a aba Script Manager do log do QGIS para mais detalhes.',
        'tooltip_browser': 'Navegar pelos scripts, ler as descrições e executá-los com captura de saída',
        'tooltip_reload': 'Ler a pasta de scripts novamente',
        'tooltip_folder': 'Abrir a pasta onde os scripts ficam guardados',
        'tooltip_folder_settings': 'Escolher onde os scripts ficam guardados',
        'tooltip_about': 'Informações sobre o Gerenciador de Scripts',
        'about_subtitle': 'Organize, verifique e execute scripts PyQGIS',
        'about_description': (
            'O Gerenciador de Scripts lista os scripts PyQGIS de uma pasta, mostra suas descrições e os '
            'executa dentro do QGIS, capturando a saída de print() e os erros.'
        ),
        'key_features': 'Recursos',
        'feature_browser': (
            '<b>Navegador de Scripts:</b> descrições, console de saída em tempo real e mensagens de erro '
            'detalhadas'
        ),
        'feature_quick': '<b>Acesso Rápido:</b> execute scripts direto do menu; subpastas viram submenus',
        'feature_monitor': '<b>Monitoramento automático:</b> scripts novos e alterados são detectados automaticamente',
        'feature_check': (
            '<b>Verificação de risco:</b> avisa antes de executar scripts que alteram arquivos, executam '
            'programas externos ou executam código dinâmico'
        ),
        'feature_errors': '<b>Tratamento de erros:</b> os erros são capturados e informados sem fechar o QGIS',
        'feature_folder': (
            '<b>Pasta configurável:</b> por padrão no seu perfil do QGIS, mantida entre atualizações do '
            'plugin'
        ),
        'note_trust': (
            'Os scripts rodam com as mesmas permissões do QGIS. A verificação de risco é um aviso, não um '
            'isolamento: execute apenas scripts de confiança.'
        ),
        'scripts_location': 'Pasta de scripts',
        'currently_loaded': 'Scripts carregados',
        'getting_started': 'Como começar',
        'getting_started_1': 'Coloque seus arquivos .py na pasta de scripts (subpastas viram categorias).',
        'getting_started_2': (
            'Use o "Navegador de Scripts" para ler as descrições e executar scripts com captura de saída.'
        ),
        'getting_started_3': 'Use o "Acesso Rápido" para executar um script direto do menu.',
        'getting_started_4': 'Inclua uma linha "Descrição:" na docstring para descrever o script.',
        'script_format': 'Exemplo de formato de script',
    },
}


def _detect_language():
    locale = ''
    try:
        locale = QgsApplication.locale() or ''
    except Exception:
        locale = ''
    if not locale:
        try:
            locale = QgsSettings().value('locale/userLocale', '', type=str) or ''
        except Exception:
            locale = ''
    return 'pt_BR' if locale.lower().startswith('pt') else 'en'


_LANGUAGE = _detect_language()


def tr(key, **kwargs):
    text = TRANSLATIONS.get(_LANGUAGE, {}).get(key) or TRANSLATIONS['en'].get(key, key)
    return text.format(**kwargs) if kwargs else text


DESCRIPTION_LABELS = ('description', 'descrição', 'descricao', 'descripción', 'descripcion')


def extract_description(content, tree):
    doc = ast.get_docstring(tree) if tree is not None else None
    comments = '\n'.join(line for line in content.splitlines() if line.lstrip().startswith('#'))
    sources = [doc, comments] if doc else [comments]
    if tree is None:
        sources.append(content)
    for text in sources:
        for line in text.splitlines():
            stripped = line.strip().lstrip('#').strip()
            lowered = stripped.lower()
            for label in DESCRIPTION_LABELS:
                if lowered.startswith(label + ':'):
                    value = stripped[len(label) + 1:].strip().strip('"\'').strip()
                    if value:
                        return value
    if doc:
        for line in doc.splitlines():
            if line.strip():
                return line.strip()
    return ''


RISKY_CALLS = {
    'eval', 'exec', 'compile', '__import__', 'importlib.import_module',
    'os.system', 'os.popen', 'os.startfile', 'os.remove', 'os.unlink', 'os.rmdir', 'os.removedirs',
    'shutil.rmtree', 'shutil.move',
}
RISKY_MODULES = ('subprocess', 'ctypes')


def _dotted_name(node, aliases):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(aliases.get(node.id, node.id))
    return '.'.join(reversed(parts))


def find_risky_operations(tree):
    if tree is None:
        return []
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    aliases[alias.asname] = alias.name
                else:
                    root = alias.name.split('.')[0]
                    aliases[root] = root
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _dotted_name(node.func, aliases)
            if name and (name in RISKY_CALLS or name.split('.')[0] in RISKY_MODULES):
                found.add((node.lineno, name))
    return sorted(found)


def read_script_info(path, root):
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as handle:
            content = handle.read()
    except OSError as e:
        log(f"Could not read {path}: {e}", LEVEL_WARNING)
        return None
    error = None
    tree = None
    try:
        tree = ast.parse(content, filename=path)
    except SyntaxError as e:
        error = f"{e.msg} (line {e.lineno})"
        log(f"Syntax error in {path}: {error}", LEVEL_WARNING)
    rel = os.path.relpath(path, root)
    category = os.path.dirname(rel).replace(os.sep, ' / ')
    name = os.path.splitext(os.path.basename(path))[0].replace('_', ' ').strip()
    return {
        'key': rel,
        'name': name,
        'path': path,
        'category': category,
        'description': extract_description(content, tree) or tr('default_description'),
        'error': error,
    }


def discover_scripts(root):
    scripts = {}
    if not os.path.isdir(root):
        return scripts
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(('.', '__')))
        for filename in sorted(filenames):
            if filename.endswith('.py') and not filename.startswith('__'):
                info = read_script_info(os.path.join(dirpath, filename), root)
                if info:
                    scripts[info['key']] = info
    return scripts


NAMESPACE_IMPORTS = (
    ('qgis.core', ('QgsProject', 'QgsVectorLayer', 'QgsRasterLayer', 'QgsFeature', 'QgsGeometry',
                   'QgsCoordinateReferenceSystem', 'QgsCoordinateTransform', 'QgsMessageLog', 'QgsUnitTypes',
                   'QgsWkbTypes', 'QgsMapLayerProxyModel', 'QgsProcessingContext', 'Qgis')),
    ('qgis.gui', ('QgsMapCanvas', 'QgsMapTool')),
    ('qgis.PyQt.QtWidgets', ('QMessageBox', 'QInputDialog', 'QFileDialog', 'QProgressBar', 'QComboBox',
                             'QCheckBox')),
    ('qgis.PyQt.QtCore', ('Qt', 'QTimer', 'QThread', 'pyqtSignal')),
    ('qgis.PyQt.QtGui', ('QIcon', 'QPixmap', 'QColor')),
)


def build_namespace(path):
    namespace = {'__name__': '__main__', '__file__': path, 'QT_VERSION': QT_VERSION, 'iface': iface}
    for module_name, names in NAMESPACE_IMPORTS:
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            continue
        for name in names:
            if hasattr(module, name):
                namespace[name] = getattr(module, name)
    for module_name in ('json', 'math', 'datetime', 're'):
        namespace[module_name] = importlib.import_module(module_name)
    return namespace


class OutputStream(io.TextIOBase):
    encoding = 'utf-8'

    def __init__(self, callback, is_error=False):
        super().__init__()
        self._callback = callback
        self._is_error = is_error
        self._parts = []

    def write(self, text):
        if text:
            self._parts.append(text)
            if self._callback:
                self._callback(text, self._is_error)
        return len(text)

    def writable(self):
        return True

    def flush(self):
        pass

    def getvalue(self):
        return ''.join(self._parts)


def _script_traceback(path):
    exc_type, exc, tb = sys.exc_info()
    this_file = os.path.abspath(__file__)
    frames = [f for f in traceback.extract_tb(tb) if os.path.abspath(f.filename) != this_file]
    text = ''.join(traceback.format_exception_only(exc_type, exc))
    if frames:
        text = 'Traceback (most recent call last):\n' + ''.join(traceback.format_list(frames)) + text
    return text


def confirm_risky(parent, risky):
    lines = '\n'.join(tr('risk_line', line=line, name=name) for line, name in risky)
    yes = QMessageBox.StandardButton.Yes
    no = QMessageBox.StandardButton.No
    reply = QMessageBox.question(parent, tr('risk_title'),
                                 f"{tr('risk_intro')}\n\n{lines}\n\n{tr('risk_question')}", yes | no, no)
    return reply == yes


def run_script(info, parent=None, sink=None):
    result = {'success': False, 'cancelled': False, 'output': '', 'errors': '', 'risky': [], 'seconds': 0.0}
    path = info['path']
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            content = handle.read()
        tree = ast.parse(content, filename=path)
    except SyntaxError as e:
        result['errors'] = f"SyntaxError: {e.msg} (line {e.lineno})\n"
        if sink:
            sink(result['errors'], True)
        return result
    except OSError as e:
        result['errors'] = f"{e}\n"
        if sink:
            sink(result['errors'], True)
        return result

    result['risky'] = find_risky_operations(tree)
    if result['risky'] and not confirm_risky(parent, result['risky']):
        result['cancelled'] = True
        return result

    namespace = build_namespace(path)
    out = OutputStream(sink)
    err = OutputStream(sink, is_error=True)
    script_dir = os.path.dirname(path)
    added_path = script_dir not in sys.path
    if added_path:
        sys.path.insert(0, script_dir)
    old_stdout, old_stderr = sys.stdout, sys.stderr
    start = time.perf_counter()
    try:
        sys.stdout, sys.stderr = out, err
        code = compile(tree, path, 'exec')
        exec(code, namespace)  # nosec B102 - running the user's own script is the purpose of the plugin
        result['success'] = True
    except SystemExit as e:
        result['success'] = e.code in (None, 0)
    except Exception:
        err.write(_script_traceback(path))
    finally:
        sys.stdout, sys.stderr = old_stdout, old_stderr
        if added_path:
            try:
                sys.path.remove(script_dir)
            except ValueError:
                pass
    result['seconds'] = time.perf_counter() - start
    result['output'] = out.getvalue()
    result['errors'] = err.getvalue()
    return result


class ScriptWatcher(QObject):
    """Watches the scripts folder, its subfolders and the script files"""

    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self._on_change)
        self.watcher.fileChanged.connect(self._on_change)

    def watch(self, root, files):
        self.clear()
        targets = []
        if os.path.isdir(root):
            for dirpath, dirnames, _ in os.walk(root):
                dirnames[:] = [d for d in dirnames if not d.startswith(('.', '__'))]
                targets.append(dirpath)
        targets.extend(f for f in files if os.path.exists(f))
        if targets:
            self.watcher.addPaths(targets)

    def clear(self):
        paths = self.watcher.directories() + self.watcher.files()
        if paths:
            self.watcher.removePaths(paths)

    def _on_change(self, _path):
        self.changed.emit()


class ScriptBrowserDialog(QDialog):
    """Browser with script descriptions and a real-time output console"""

    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.current = None
        self._last_events = 0.0
        self._running = False
        self.setup_ui()
        self.set_scripts(manager.scripts)

    def setup_ui(self):
        self.setWindowTitle(f"📋 {tr('script_browser')}")
        self.setModal(False)
        self.resize(950, 620)

        layout = QVBoxLayout(self)

        header = QHBoxLayout()
        title = QLabel(f"📚 {tr('available_scripts')}")
        title.setFont(bold_font(self, 11))
        title.setStyleSheet("color: #2E86AB;")
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: gray; font-style: italic;")
        header.addWidget(title)
        header.addWidget(self.count_label)
        header.addStretch()
        layout.addLayout(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(220)
        self.tree.currentItemChanged.connect(self.on_item_changed)
        self.tree.itemDoubleClicked.connect(lambda item, _col: self.run_selected_script())
        splitter.addWidget(self.tree)

        details = QWidget()
        details_layout = QVBoxLayout(details)
        details_layout.setContentsMargins(6, 0, 0, 0)

        self.script_name = QLabel(tr('select_script'))
        self.script_name.setFont(bold_font(self, 12))
        self.script_name.setStyleSheet("color: #2E86AB;")
        self.script_meta = QLabel("")
        self.script_meta.setStyleSheet("color: gray;")
        details_layout.addWidget(self.script_name)
        details_layout.addWidget(self.script_meta)

        self.tabs = QTabWidget()

        desc_tab = QWidget()
        desc_layout = QVBoxLayout(desc_tab)
        self.description = QTextEdit()
        self.description.setReadOnly(True)
        self.description.setMaximumHeight(140)
        path_label = QLabel(f"{tr('location')}:")
        path_label.setFont(bold_font(self))
        self.path_label = QLabel("")
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.path_label.setStyleSheet("color: gray; font-family: monospace;")
        desc_layout.addWidget(self.description)
        desc_layout.addWidget(path_label)
        desc_layout.addWidget(self.path_label)
        desc_layout.addStretch()
        self.tabs.addTab(desc_tab, f"📝 {tr('description')}")

        out_tab = QWidget()
        out_layout = QVBoxLayout(out_tab)
        controls = QHBoxLayout()
        controls.addWidget(QLabel(f"{tr('console_output')}:"))
        controls.addStretch()
        clear_btn = QPushButton(f"🗑️ {tr('clear_output')}")
        clear_btn.clicked.connect(self.clear_output)
        controls.addWidget(clear_btn)
        out_layout.addLayout(controls)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(tr('console_placeholder'))
        self.output.setStyleSheet(
            "QPlainTextEdit { background-color: #1e1e1e; color: #f0f0f0; "
            "font-family: 'Consolas', 'Monaco', 'Courier New', monospace; font-size: 10pt; }")
        out_layout.addWidget(self.output)
        self.tabs.addTab(out_tab, f"📺 {tr('output')}")

        details_layout.addWidget(self.tabs)

        self.run_button = QPushButton(f"▶️ {tr('execute_script')}")
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self.run_selected_script)
        self.run_button.setStyleSheet(
            "QPushButton { background-color: #28a745; color: white; border: none; padding: 8px 16px; "
            "border-radius: 4px; font-weight: bold; }"
            "QPushButton:hover { background-color: #218838; }"
            "QPushButton:disabled { background-color: #6c757d; }")
        details_layout.addWidget(self.run_button)

        splitter.addWidget(details)
        splitter.setSizes([280, 670])
        layout.addWidget(splitter, 1)

        buttons = QHBoxLayout()
        refresh_btn = QPushButton(f"🔄 {tr('refresh_list')}")
        refresh_btn.clicked.connect(lambda: self.manager.reload_scripts(quiet=False))
        folder_btn = QPushButton(f"📁 {tr('open_folder')}")
        folder_btn.clicked.connect(self.manager.open_scripts_folder)
        close_btn = QPushButton(f"❌ {tr('close')}")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(refresh_btn)
        buttons.addWidget(folder_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def set_scripts(self, scripts):
        selected = self.current['key'] if self.current else None
        self.tree.blockSignals(True)
        self.tree.clear()
        categories = {}
        first_item = None
        reselect = None
        root_scripts = [s for s in scripts.values() if not s['category']]
        grouped = sorted((s for s in scripts.values() if s['category']),
                         key=lambda s: (s['category'].lower(), s['name'].lower()))
        for info in grouped:
            parent = categories.get(info['category'])
            if parent is None:
                parent = QTreeWidgetItem([f"📁 {info['category']}"])
                parent.setFlags(parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                self.tree.addTopLevelItem(parent)
                categories[info['category']] = parent
            item = self._make_item(info)
            parent.addChild(item)
            first_item = first_item or item
            if info['key'] == selected:
                reselect = item
        for info in sorted(root_scripts, key=lambda s: s['name'].lower()):
            item = self._make_item(info)
            self.tree.addTopLevelItem(item)
            first_item = first_item or item
            if info['key'] == selected:
                reselect = item
        self.tree.expandAll()
        self.tree.blockSignals(False)
        self.count_label.setText(f"({len(scripts)} {tr('scripts_found')})")
        target = reselect or first_item
        if target is not None:
            self.tree.setCurrentItem(target)
        self.on_item_changed(self.tree.currentItem(), None)

    def _make_item(self, info):
        label = f"⚠️ {info['name']} ({tr('syntax_error')})" if info['error'] else f"📄 {info['name']}"
        item = QTreeWidgetItem([label])
        item.setData(0, USER_ROLE, info['key'])
        item.setToolTip(0, info['description'])
        return item

    def on_item_changed(self, current, _previous):
        key = current.data(0, USER_ROLE) if current is not None else None
        info = self.manager.scripts.get(key) if key else None
        self.current = info
        if not info:
            self.script_name.setText(tr('select_script'))
            self.script_meta.setText("")
            self.description.clear()
            self.path_label.setText("")
            self.run_button.setEnabled(False)
            return
        self.script_name.setText(info['name'])
        meta = f"{tr('file')}: {os.path.basename(info['path'])}"
        if info['category']:
            meta += f"   |   {tr('category')}: {info['category']}"
        self.script_meta.setText(meta)
        if info['error']:
            self.description.setPlainText(f"{tr('syntax_error_desc')}\n{info['error']}")
        else:
            self.description.setPlainText(info['description'])
        self.path_label.setText(info['path'])
        self.run_button.setEnabled(not info['error'] and not self._running)

    def run_selected_script(self):
        info = self.current
        if not info or info['error'] or self._running:
            return
        self._running = True
        self.run_button.setEnabled(False)
        self.run_button.setText(f"⏳ {tr('running')}")
        self.tabs.setCurrentIndex(1)
        self.output.clear()
        self.write_line(f"🚀 {tr('executing', name=info['name'])}")
        self.write_line(f"📁 {tr('path', path=info['path'])}")
        self.write_line("=" * 60)
        try:
            result = self.manager.execute(info, parent=self, sink=self.write_stream)
        finally:
            self._running = False
            self.run_button.setText(f"▶️ {tr('execute_script')}")
            self.run_button.setEnabled(bool(self.current and not self.current['error']))
        if result['cancelled']:
            self.write_line(f"⏹️ {tr('execution_cancelled')}")
            return
        if not self.output.toPlainText().endswith('\n'):
            self.write_stream('\n', False)
        self.write_line("=" * 60)
        if result['risky']:
            self.write_line(f"⚠️ {tr('risky_accepted')}")
            for line, name in result['risky']:
                self.write_line(f"   {tr('risk_line', line=line, name=name)}")
        if result['success']:
            self.write_line(f"✅ {tr('execution_ok', seconds=result['seconds'])}")
        else:
            self.write_line(f"❌ {tr('execution_failed', seconds=result['seconds'])}")

    def write_line(self, text):
        self.write_stream(text + '\n', False)

    def write_stream(self, text, _is_error):
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        self.output.setTextCursor(cursor)
        self.output.ensureCursorVisible()
        now = time.monotonic()
        if now - self._last_events > 0.05:
            self._last_events = now
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def clear_output(self):
        self.output.clear()


class ScriptsFolderDialog(QDialog):
    """Lets the user choose where the scripts are stored"""

    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.setWindowTitle(tr('folder_dialog_title'))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr('folder_current')))
        self.path_edit = QLineEdit(manager.scripts_dir)
        self.path_edit.setReadOnly(True)
        layout.addWidget(self.path_edit)
        hint = QLabel(tr('folder_hint'))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray;")
        layout.addWidget(hint)
        buttons = QHBoxLayout()
        change_btn = QPushButton(tr('folder_change'))
        change_btn.clicked.connect(self.choose_folder)
        default_btn = QPushButton(tr('folder_default'))
        default_btn.clicked.connect(self.restore_default)
        close_btn = QPushButton(tr('close'))
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(change_btn)
        buttons.addWidget(default_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, tr('folder_choose'), self.manager.scripts_dir)
        if not path:
            return
        if not os.access(path, os.W_OK):
            QMessageBox.warning(self, tr('folder_dialog_title'), tr('folder_not_writable', path=path))
            return
        self.manager.set_scripts_dir(path)
        self.path_edit.setText(self.manager.scripts_dir)

    def restore_default(self):
        self.manager.set_scripts_dir(None)
        self.path_edit.setText(self.manager.scripts_dir)


class ScriptManager:
    """Script Manager plugin class for QGIS"""

    def __init__(self, iface):
        self.iface = iface
        self.menu = None
        self.quick_menu = None
        self.scripts = {}
        self.scripts_dir = ''
        self.browser_dialog = None
        self.watcher = None
        self.reload_timer = None

    @staticmethod
    def default_scripts_dir():
        return os.path.join(QgsApplication.qgisSettingsDirPath(), 'script_manager', 'scripts')

    def initGui(self):
        try:
            self.scripts_dir = self._configured_scripts_dir()
            self._prepare_scripts_dir()

            self.watcher = ScriptWatcher()
            self.watcher.changed.connect(self.schedule_reload)
            self.reload_timer = QTimer()
            self.reload_timer.setSingleShot(True)
            self.reload_timer.timeout.connect(lambda: self.reload_scripts(quiet=True))

            self.menu = QMenu(f"📋 {tr('script_manager')}", self.iface.mainWindow().menuBar())
            self.menu.setToolTipsVisible(True)
            self._insert_menu()
            self.reload_scripts(quiet=True)
            log(f"Script Manager {plugin_version()} initialized (Qt{QT_VERSION}), scripts folder: {self.scripts_dir}")
        except Exception as e:
            log(f"Error initializing GUI: {e}\n{traceback.format_exc()}", LEVEL_CRITICAL)
            QMessageBox.critical(None, tr('script_manager'), f"{tr('error')}:\n{e}")

    def unload(self):
        try:
            if self.reload_timer:
                self.reload_timer.stop()
                self.reload_timer.deleteLater()
                self.reload_timer = None
            if self.watcher:
                self.watcher.changed.disconnect(self.schedule_reload)
                self.watcher.clear()
                self.watcher.deleteLater()
                self.watcher = None
            if self.browser_dialog:
                self.browser_dialog.close()
                self.browser_dialog.deleteLater()
                self.browser_dialog = None
            if self.menu:
                self.iface.mainWindow().menuBar().removeAction(self.menu.menuAction())
                self.menu.deleteLater()
                self.menu = None
        except Exception as e:
            log(f"Error during unload: {e}", LEVEL_WARNING)

    def _configured_scripts_dir(self):
        configured = QgsSettings().value(SETTINGS_KEY, '', type=str) or ''
        if configured and os.path.isdir(configured):
            return configured
        if configured:
            message = tr('folder_missing', path=configured)
            log(message, LEVEL_WARNING)
            self.iface.messageBar().pushMessage(tr('script_manager'), message, LEVEL_WARNING, 8)
        return self.default_scripts_dir()

    def _prepare_scripts_dir(self):
        os.makedirs(self.scripts_dir, exist_ok=True)
        migrated = self._migrate_legacy_scripts()
        if migrated:
            message = tr('migrated', count=migrated, path=self.scripts_dir)
            log(message, LEVEL_INFO)
            self.iface.messageBar().pushMessage(tr('script_manager'), message, LEVEL_INFO, 10)
        if not discover_scripts(self.scripts_dir):
            self._copy_examples()

    def _migrate_legacy_scripts(self):
        legacy = os.path.join(PLUGIN_DIR, 'scripts')
        if not os.path.isdir(legacy) or os.path.abspath(legacy) == os.path.abspath(self.scripts_dir):
            return 0
        if QgsSettings().value(MIGRATED_KEY, False, type=bool):
            return 0
        copied = 0
        for dirpath, _, filenames in os.walk(legacy):
            for filename in filenames:
                if not filename.endswith('.py'):
                    continue
                source = os.path.join(dirpath, filename)
                target = os.path.join(self.scripts_dir, os.path.relpath(source, legacy))
                if os.path.exists(target):
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(source, target)
                copied += 1
        QgsSettings().setValue(MIGRATED_KEY, True)
        return copied

    def _copy_examples(self):
        examples = os.path.join(PLUGIN_DIR, 'examples')
        if not os.path.isdir(examples):
            return
        for filename in os.listdir(examples):
            source = os.path.join(examples, filename)
            target = os.path.join(self.scripts_dir, filename)
            if filename.endswith('.py') and not os.path.exists(target):
                shutil.copy2(source, target)

    def _insert_menu(self):
        menubar = self.iface.mainWindow().menuBar()
        before = None
        try:
            help_menu = self.iface.helpMenu()
            before = help_menu.menuAction() if help_menu else None
        except Exception:
            before = None
        if before is not None:
            menubar.insertMenu(before, self.menu)
        else:
            menubar.addMenu(self.menu)

    def _action(self, text, slot, tooltip=None, parent_menu=None):
        action = QAction(text, self.iface.mainWindow())
        if tooltip:
            action.setToolTip(tooltip)
            action.setStatusTip(tooltip)
        action.triggered.connect(slot)
        (parent_menu or self.menu).addAction(action)
        return action

    def build_menu(self):
        if not self.menu:
            return
        self.menu.clear()
        self._action(f"🔍 {tr('script_browser')}", self.open_script_browser, tr('tooltip_browser'))
        self.menu.addSeparator()

        if not self.scripts:
            empty = QAction(f"❌ {tr('no_scripts_found')}", self.iface.mainWindow())
            empty.setEnabled(False)
            self.menu.addAction(empty)
        else:
            quick = self.menu.addMenu(f"⚡ {tr('quick_access')} ({len(self.scripts)})")
            quick.setToolTipsVisible(True)
            submenus = {}
            grouped = sorted((s for s in self.scripts.values() if s['category']),
                             key=lambda s: (s['category'].lower(), s['name'].lower()))
            for info in grouped:
                submenu = submenus.get(info['category'])
                if submenu is None:
                    submenu = quick.addMenu(f"📁 {info['category']}")
                    submenu.setToolTipsVisible(True)
                    submenus[info['category']] = submenu
                self._quick_action(info, submenu)
            root = sorted((s for s in self.scripts.values() if not s['category']), key=lambda s: s['name'].lower())
            if submenus and root:
                quick.addSeparator()
            for info in root:
                self._quick_action(info, quick)

        self.menu.addSeparator()
        self._action(f"🔄 {tr('reload_scripts')}", lambda: self.reload_scripts(quiet=False), tr('tooltip_reload'))
        self._action(f"📁 {tr('open_scripts_folder')}", self.open_scripts_folder, tr('tooltip_folder'))
        self._action(f"⚙️ {tr('scripts_folder_settings')}", self.open_folder_settings, tr('tooltip_folder_settings'))
        self._action(f"ℹ️ {tr('about')}", self.show_info, tr('tooltip_about'))

    def _quick_action(self, info, menu):
        if info['error']:
            action = QAction(f"{info['name']} ({tr('syntax_error')})", self.iface.mainWindow())
            action.setEnabled(False)
            menu.addAction(action)
            return
        self._action(info['name'], lambda _checked=False, key=info['key']: self.run_from_menu(key),
                     info['description'], menu)

    def schedule_reload(self):
        if self.reload_timer:
            self.reload_timer.start(500)

    def reload_scripts(self, quiet=False):
        try:
            self.scripts = discover_scripts(self.scripts_dir)
            if self.watcher:
                self.watcher.watch(self.scripts_dir, [s['path'] for s in self.scripts.values()])
            self.build_menu()
            if self.browser_dialog:
                self.browser_dialog.set_scripts(self.scripts)
            log(f"Loaded {len(self.scripts)} script(s) from {self.scripts_dir}")
            if not quiet:
                self.iface.statusBarIface().showMessage(tr('scripts_reloaded', count=len(self.scripts)), 3000)
        except Exception as e:
            log(f"Error reloading scripts: {e}\n{traceback.format_exc()}", LEVEL_CRITICAL)

    def set_scripts_dir(self, path):
        settings = QgsSettings()
        if path:
            settings.setValue(SETTINGS_KEY, path)
            self.scripts_dir = path
        else:
            settings.remove(SETTINGS_KEY)
            self.scripts_dir = self.default_scripts_dir()
            os.makedirs(self.scripts_dir, exist_ok=True)
            if not discover_scripts(self.scripts_dir):
                self._copy_examples()
        self.reload_scripts(quiet=True)
        message = tr('folder_updated', path=self.scripts_dir)
        log(message)
        self.iface.messageBar().pushMessage(tr('script_manager'), message, LEVEL_INFO, 5)

    def open_script_browser(self):
        if not self.scripts:
            self.iface.messageBar().pushMessage(tr('script_manager'), tr('no_scripts_warning'), LEVEL_WARNING, 4)
        if self.browser_dialog is None:
            self.browser_dialog = ScriptBrowserDialog(self, self.iface.mainWindow())
        else:
            self.browser_dialog.set_scripts(self.scripts)
        self.browser_dialog.show()
        self.browser_dialog.raise_()
        self.browser_dialog.activateWindow()

    def open_folder_settings(self):
        dialog = ScriptsFolderDialog(self, self.iface.mainWindow())
        dialog.exec()

    def execute(self, info, parent=None, sink=None):
        result = run_script(info, parent=parent or self.iface.mainWindow(), sink=sink)
        name = info['name']
        if result['cancelled']:
            log(tr('script_cancelled', name=name), LEVEL_INFO)
            return result
        if result['output'].strip():
            log(f"{tr('output_captured', name=name)}:\n{result['output']}", LEVEL_INFO)
        if result['success']:
            log(tr('script_executed', name=name), LEVEL_SUCCESS)
            self.iface.messageBar().pushMessage(tr('script_manager'), tr('script_executed', name=name),
                                                LEVEL_SUCCESS, 3)
        else:
            log(f"{tr('script_failed', name=name)}\n{result['errors']}", LEVEL_CRITICAL)
            self.iface.messageBar().pushMessage(tr('script_manager'), tr('script_failed', name=name),
                                                LEVEL_CRITICAL, 6)
        return result

    def run_from_menu(self, key):
        info = self.scripts.get(key)
        if not info:
            return
        result = self.execute(info)
        if not result['success'] and not result['cancelled']:
            details = result['errors'].strip().splitlines()
            summary = details[-1] if details else ''
            QMessageBox.critical(self.iface.mainWindow(), tr('script_error'),
                                 f"{tr('script_failed', name=info['name'])}\n\n{summary}\n\n{tr('check_log')}")

    def open_scripts_folder(self):
        os.makedirs(self.scripts_dir, exist_ok=True)
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(self.scripts_dir)):
            QMessageBox.information(self.iface.mainWindow(), tr('open_scripts_folder'),
                                    f"{tr('error_opening_folder')}:\n{self.scripts_dir}")

    def show_info(self):
        version = plugin_version()
        description_label = 'Descrição' if _LANGUAGE == 'pt_BR' else 'Description'
        features = ''.join(f"<li>{tr(k)}</li>" for k in (
            'feature_browser', 'feature_quick', 'feature_monitor', 'feature_check', 'feature_errors',
            'feature_folder'))
        steps = ''.join(f"<li>{tr(f'getting_started_{i}')}</li>" for i in range(1, 5))
        info_text = f"""
<h3>📋 {tr('script_manager')} {version}</h3>
<p><b>{tr('about_subtitle')}</b></p>
<p>{tr('about_description')}</p>
<p><b>{tr('key_features')}:</b></p>
<ul>{features}</ul>
<p><i>{tr('note_trust')}</i></p>
<p><b>{tr('scripts_location')}:</b><br><code>{self.scripts_dir}</code></p>
<p><b>{tr('currently_loaded')}:</b> {len(self.scripts)}</p>
<p><b>{tr('getting_started')}:</b></p>
<ol>{steps}</ol>
<p><b>{tr('script_format')}:</b></p>
<pre>
# -*- coding: utf-8 -*-
\"\"\"
My Custom Script
{description_label}: This script does something useful
\"\"\"

from qgis.core import QgsProject

def main():
    layers = QgsProject.instance().mapLayers()
    print(f"Project has {{len(layers)}} layers")

if __name__ == "__main__":
    main()
</pre>
<p><a href="https://github.com/TiagoJoseMS/script-manager">github.com/TiagoJoseMS/script-manager</a></p>
"""
        dialog = QDialog(self.iface.mainWindow())
        dialog.setWindowTitle(tr('about'))
        dialog.resize(650, 560)
        layout = QVBoxLayout(dialog)
        label = QLabel(info_text)
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setWordWrap(True)
        label.setOpenExternalLinks(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        scroll = QScrollArea()
        scroll.setWidget(label)
        scroll.setWidgetResizable(True)
        ok_button = QPushButton("OK")
        ok_button.clicked.connect(dialog.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(ok_button)
        row.addStretch()
        layout.addWidget(scroll)
        layout.addLayout(row)
        dialog.exec()


def classFactory(iface):
    """Return the ScriptManager class instance"""
    return ScriptManager(iface)
