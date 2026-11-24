try:
    from PySide6 import QtWidgets, QtCore, QtGui
    from shiboken6 import isValid, wrapInstance
except ImportError:
    from PySide2 import QtWidgets, QtCore, QtGui
    from shiboken2 import isValid, wrapInstance

#
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from maya import OpenMayaUI as omui
import maya.OpenMaya as om

# import pymel.core as pm
import maya.cmds as cmds
import maya.mel as mel
import os, platform, subprocess, sys
import uuid
import hashlib
import re
import logging
from logging.handlers import RotatingFileHandler
from contextlib import contextmanager
from maya.api import OpenMaya as om2
import xml.dom.minidom as xml  # For XML settings

DEBUG = False
PRNT_STRING = "<RizomUV Bridge>"

try:
    # Python 3
    from . import scriptlist, session_store, link_controller
except ImportError:
    import scriptlist
    import session_store
    import link_controller

# om.MGlobal.displayError('ERROR!')

class TopologyChanged(RuntimeError):
    pass


class TransferCancelled(Exception):
    pass


class Settings():
    def __init__(self):
        config_path = os.path.join('%s/RizomBridge' % os.getenv('APPDATA'))
        config_file = 'uisettings.xml'

        # TODO: Create a unique id for the lua script tied to the Maya instance.
        # rizom_script_path = tempfile.gettempdir() + os.sep + "MayaRizomBridgeScript.lua"
        rizom_script_path = os.path.join(config_path, "MayaRizomBridgeScript.lua")
        self.rizom_script_path = rizom_script_path.replace('\\', '/')

        self.apppath = None
        self.config_file_path = os.path.join(config_path, config_file)
        self.check_config_exists(config_path)

        try:
            self.read_settings()
        except:
            print("<UVD_SETTINGS> Failed to read settings, creating new xml file.")
            self.set_defaults()
            self.save_xml()
            self.read_settings()

        self.exportFile = os.path.join(config_path, self.objname)
        self.exportFile = self.exportFile.replace('\\', '/')

    def read_settings(self):
        doc = xml.parse(self.config_file_path)

        ui_app = doc.getElementsByTagName("Application")[0]
        self.apppath 		= ui_app.getAttribute("apppath")
        self.objname 		= ui_app.getAttribute("objname")
        self.upaxis 		= ui_app.getAttribute("upaxis")
        self.loaduvs 		= self.str_to_bool(ui_app.getAttribute("loaduvs"))

        ui_packer = doc.getElementsByTagName("Packer")[0]
        self.quality 		= int(ui_packer.getAttribute("quality"))
        self.mutations 		= int(ui_packer.getAttribute("mutations"))
        self.margin 		= int(ui_packer.getAttribute("margin"))
        self.spacing 		= int(ui_packer.getAttribute("spacing"))
        self.resolution		= int(ui_packer.getAttribute("resolution"))
        self.initscaleavg 	= self.str_to_bool(ui_packer.getAttribute("initscaleavg"))
        self.autofit 		= self.str_to_bool(ui_packer.getAttribute("autofit"))

    def set_defaults(self):
        self.objname = "MayaRizomExport.fbx"
        self.upaxis = "Y"
        self.loaduvs = True

        self.quality = 2
        self.mutations = 256
        self.margin = 2
        self.spacing = 2
        self.resolution = 1024
        self.initscaleavg = True
        self.autofit = True
        self.apppath = self.findall_rizom_installs()[-1]
        pass

    def save_xml(self):
        print(PRNT_STRING, "Saving settings to disk: {}".format(self.config_file_path))
        doc = xml.Document()
        root_element = doc.createElement("RizomBridge")

        element_application = doc.createElement("Application")
        element_application.setAttribute("apppath", str(self.apppath))
        element_application.setAttribute("objname", str(self.objname))
        element_application.setAttribute("upaxis", str(self.upaxis))
        element_application.setAttribute("loaduvs", str(self.loaduvs))

        element_packer = doc.createElement("Packer")
        element_packer.setAttribute("quality", str(self.quality))
        element_packer.setAttribute("mutations", str(self.mutations))
        element_packer.setAttribute("margin", str(self.margin))
        element_packer.setAttribute("spacing", str(self.spacing))
        element_packer.setAttribute("resolution", str(self.resolution))
        element_packer.setAttribute("initscaleavg", str(self.initscaleavg))
        element_packer.setAttribute("autofit", str(self.autofit))

        doc.appendChild(root_element)
        root_element.appendChild(element_application)
        root_element.appendChild(element_packer)
        doc.writexml(open(self.config_file_path, 'w'), indent="  ", addindent="  ", newl='\n')

    def check_config_exists(self, config_path):
        print(PRNT_STRING, "Checking for config file:{}".format(self.config_file_path))

        if not os.path.exists(config_path):
            os.makedirs(config_path)
        if not os.path.exists(self.config_file_path):
            print(PRNT_STRING, "Config not found.")
            self.set_defaults()
            self.save_xml()
        else:
            print(PRNT_STRING, "Config found.")

    def findall_rizom_installs(self):
        """ Returns list of all rizom.exe in registry that exist on disk """
        try:        
            import winreg
        except:
            self.manual_locate_rizom()
            return [self.apppath]

        key_path = "SOFTWARE\\Rizom Lab\\"
        parent_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path)
        installs = []
        i = 0
        while i < 1000:
            try:
                key = winreg.EnumKey(parent_key, i)
                try:
                    exe_path = winreg.QueryValue(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path + key),
                                                 "rizomuv.exe") + ".exe"
                except FileNotFoundError:
                    exe_path = ""
                if os.path.exists(exe_path):
                    installs.append(exe_path.replace("\\", "/"))

            except WindowsError:
                break
            i += 1
        print (PRNT_STRING, "Found RizomUV installs in Windows Registry:")
        for inst in sorted(installs):
            print(" ..", inst)
        return sorted(installs)
    
    def manual_locate_rizom(self):
        om.MGlobal.displayWarning("Could not locate rizomuv.exe: %s" % self.apppath)
        fname = QtWidgets.QFileDialog.getOpenFileName(None, 'Locate rizomuv.exe', 'C:/Program Files/Rizom Lab/', "Executable (*.exe)")

        self.apppath = fname[0]
        self.appver = self.get_version()
        self.save_xml()

    def get_version(self):
        """ Return version number as list as read from the folder name, eg. [2022, 2] """
        return os.path.dirname(self.apppath).split()[-1].split('.')

    def check_lua_path(self):
        if not os.path.exists(self.rizom_script_path):
            with open(self.rizom_script_path, 'w') as f:
                if DEBUG: print(PRNT_STRING, "Creating blank lua file at", self.rizom_script_path)
                f.write('')

    def str_to_bool(self, s):
        if s == 'True':
            return True
        elif s == 'False':
            return False


class RizomUVBridgeWindow(MayaQWidgetDockableMixin, QtWidgets.QDialog):
    def __init__(self, rootWidget=None, *args, **kwargs):
        super(RizomUVBridgeWindow, self).__init__()

        """
        if not os.path.exists(config_path):
            reset_config()
        if DEBUG: print("<RizomUV Bridge>", config_path)
        Config.read(config_path)
        """
        self.conf = Settings()
        self.conf.check_lua_path()

        # self.rizomPath = self.conf.apppath
        print("Rizom Path:", self.conf.apppath)
        self.setWindowTitle("Bridge")

        self.sj_num_selchange = cmds.scriptJob(parent=self.objectName(), event=['SelectionChanged', self.ui_update_uvchannels])

        # self.setMinimumSize(200, 300)
        self.resize(250, 300)

        self.create_widgets()
        self.create_layouts()
        self.create_connections()
        self.exported_objects = []
        self.ui_update_uvchannels()
        self.config_updated = False
        if not os.path.exists(self.conf.apppath):
            self.conf.manual_locate_rizom()
            v = self.conf.get_version()
            self.btn_run.setText('Run RizomUV {}.{}'.format(v[0], v[1]))

        self.port = None
        self.link_ready = False
        self._link_busy = False
        self._link = link_controller.LinkController(self)
        self._last_connected_fbx = None

        self.restore_exchange()

    def exchange_log(self, message):
        folder = os.path.dirname(self.conf.exportFile)
        log = logging.getLogger("RizomUVBridge.Exchange." + folder)
        try:
            if not log.handlers:
                handler = RotatingFileHandler(os.path.join(folder, "exchange.log"),
                                              maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
                handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
                log.addHandler(handler)
                log.setLevel(logging.INFO)
                log.propagate = False
            log.info("%s", message)
        except OSError:
            pass

    def exchange_status(self, status, message=""):
        self.lbl_exchange_status.setText(status + ('\n' + message if message else ''))
        port = getattr(self, "port", None)
        link_status = f"Link {port}" if getattr(self, "link_ready", False) else "Link disconnected"
        last = getattr(self, "_last_exchange_operation", "none")
        self.lbl_exchange_status.setToolTip(f"{message}\n{link_status}\nLast success: {last}")
        self.exchange_log(f"{status}: {message}")

    def scene_identity(self):
        return session_store.scene_identity(cmds.file(query=True, sceneName=True))

    @staticmethod
    def resolve_target(identity, previous_path):
        paths = cmds.ls(identity, long=True, type="transform") or []
        if len(paths) != 1 or cmds.ls(paths[0], uuid=True) != [identity]:
            raise RuntimeError("Cannot resolve Maya target UUID: " + previous_path)
        return paths[0]

    def commit_exchange(self, path, baseline, index):
        targets = []
        for key, (node, identity, mesh) in index.items():
            leaf = node.rsplit("|", 1)[-1]
            namespace = leaf.rsplit(":", 1)[0] if ":" in leaf else ""
            targets.append(dict(key=key, dag=node, uuid=identity, namespace=namespace,
                                topology=session_store.fingerprint(mesh[:2]),
                                points=session_store.fingerprint(mesh[2]), uv_sets=list(mesh[3]),
                                active_uv=cmds.polyUVSet(node, query=True, currentUVSet=True)[0]))
        session_store.record(path, self.scene_identity(), baseline, targets)
        self._exchange_scene = self.scene_identity()
        self.active_export_file = path
        self.export_digest = baseline
        self.export_index = index
        self.btn_import.setEnabled(True)
        self._last_exchange_operation = "Export"
        self.exchange_status("SESSION READY", ", ".join(index) + "\n" + path)

    def restore_exchange(self):
        self._exchange_scene = self.scene_identity()
        self.active_export_file = None
        self.export_index = {}
        self.export_digest = None
        self.btn_import.setEnabled(False)
        path, record = session_store.latest(self.conf.exportFile, self._exchange_scene)
        if record is None:
            self.exchange_status("READY", "Select polygon meshes to export.")
            return
        if not path.is_file():
            self.exchange_status("SESSION MISMATCH", "Missing session FBX: " + str(path))
            return
        try:
            baseline = record["sha256"]
            if len(baseline) != 64 or any(c not in "0123456789abcdef" for c in baseline):
                raise ValueError("Invalid export SHA-256")
            restored = {}
            identities = set()
            for target in record["targets"]:
                key, identity = target["key"], target["uuid"]
                if key in restored or identity in identities:
                    raise RuntimeError("Duplicate export name or UUID in session: " + key)
                node = self.resolve_target(identity, target["dag"])
                mesh = self.indexed_mesh(node)
                if (session_store.fingerprint(mesh[:2]) != target["topology"]
                        or ("points" in target and session_store.fingerprint(mesh[2]) != target["points"])):
                    raise TopologyChanged("Target topology or vertex positions changed: " + node)
                if (list(mesh[3]) != target["uv_sets"]
                        or cmds.polyUVSet(node, query=True, currentUVSet=True) != [target["active_uv"]]):
                    raise RuntimeError("Target UV sets changed: " + node)
                restored[key] = (node, identity, mesh)
                identities.add(identity)
        except (OSError, TypeError, ValueError, RuntimeError, KeyError) as error:
            self.import_error(error)
            return
        self.active_export_file = path.as_posix()
        self.export_digest = baseline
        self.export_index = restored
        self.btn_import.setEnabled(True)
        self._last_exchange_operation = "Recovered binding"
        self.exchange_status("SESSION RECOVERED", ", ".join(restored) + "\n" + path.as_posix())

    # noinspection PyAttributeOutsideInit
    def create_widgets(self):
        v = self.conf.get_version()
        self.btn_run = QtWidgets.QPushButton('Run RizomUV {}.{}'.format(v[0], v[1]), self)
        self.btn_export = QtWidgets.QPushButton('Export', self)
        self.btn_import = QtWidgets.QPushButton('Import', self)
        self.btn_import_fbx = QtWidgets.QPushButton('IMPORT FBX', self)
        self.btn_select_errors = QtWidgets.QPushButton('Select Errors', self)
        self.btn_select_errors.setEnabled(False)
        self.topology_details = QtWidgets.QPlainTextEdit(self)
        self.topology_details.setReadOnly(True)
        self.topology_details.setMaximumHeight(130)
        self.topology_details.hide()
        self._preflight_targets = {}
        self._preflight_scene = None
        self.lbl_exchange_status = QtWidgets.QLabel(self)
        self.lbl_exchange_status.setTextFormat(QtCore.Qt.PlainText)
        self.lbl_exchange_status.setWordWrap(True)
        self.lbl_exchange_status.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)

        self.cbx_use_link = QtWidgets.QCheckBox('Attempt to use CRizomUVLink', self)
        self.cbx_use_link.setChecked(True)
        # self.btn_edit = QtWidgets.QPushButton('Edit', self)
        # self.btn_export.setEnabled(False)
        self.btn_import.setEnabled(False)

        # Export settings widgets
        self.radioAxisY = QtWidgets.QRadioButton('Y')
        self.radioAxisZ = QtWidgets.QRadioButton('Z')
        if self.conf.upaxis == 'Y':
            self.radioAxisY.setChecked(True)
        else:
            self.radioAxisZ.setChecked(True)

        self.cbx_keepuv = QtWidgets.QCheckBox('Load Existing UVs', self)
        self.cbx_keepuv.setChecked(self.conf.loaduvs)

        self.combo_scripts = QtWidgets.QComboBox(self)
        self.combo_scripts.addItem("No Script")
        for s in scriptlist.scripts:
            self.combo_scripts.addItem(s[1])

        # Utilities widgets
        self.btn_fix_shell_normals = QtWidgets.QPushButton('Set UV border edges to Hard')
        self.btn_edit_settings = QtWidgets.QPushButton('Open settings folder')
        # self.btn_uvl_edges = QtWidgets.QPushButton('[Link] Select Edges')
        # self.btn_uvl_edges.setEnabled(False)

        self.combo_pack_uvset = QtWidgets.QComboBox(self)
        #
        self.btn_pack = QtWidgets.QPushButton('Export and Pack UVs', self)
        self.combo_pack_quality = QtWidgets.QComboBox(self)
        self.combo_pack_quality.addItems(['Low', 'Normal', 'High', 'Higher', 'Ultra'])
        self.combo_pack_quality.setCurrentIndex(self.conf.quality)
        #
        self.slider_pack_uvmap = QtWidgets.QSlider(QtCore.Qt.Orientation(1))
        self.slider_pack_uvmap.setMinimum(0)
        self.slider_pack_uvmap.setMaximum(5)
        self.slider_pack_uvmap.setValue(1)

        self.label_uvmap = QtWidgets.QLabel("1")

        self.dspin_pack_mutations = QtWidgets.QSpinBox()
        self.dspin_pack_mutations.setSingleStep(1)
        self.dspin_pack_mutations.setRange(1, 1000)
        self.dspin_pack_mutations.setWrapping(False)
        self.dspin_pack_mutations.setValue(self.conf.mutations)
        #
        self.dspin_pack_resolution = QtWidgets.QSpinBox()
        self.dspin_pack_resolution.setSingleStep(8)
        self.dspin_pack_resolution.setRange(8, 8192)
        self.dspin_pack_resolution.setWrapping(False)
        self.dspin_pack_resolution.setValue(self.conf.resolution)
        #
        self.dspin_pack_margin = QtWidgets.QSpinBox()
        self.dspin_pack_margin.setSingleStep(1)
        self.dspin_pack_margin.setWrapping(False)
        self.dspin_pack_margin.setValue(self.conf.margin)
        #
        self.dspin_pack_spacing = QtWidgets.QSpinBox()
        self.dspin_pack_spacing.setSingleStep(1)
        self.dspin_pack_spacing.setWrapping(False)
        self.dspin_pack_spacing.setValue(self.conf.spacing)
        #
        self.cbx_initial_scale_avg = QtWidgets.QCheckBox("Use 'Avarage' Initial Scale", self)
        self.cbx_initial_scale_avg.setChecked(self.conf.initscaleavg)
        #
        self.cbx_layout_scaling = QtWidgets.QCheckBox("Layout: Auto Fit", self)
        self.cbx_layout_scaling.setChecked(self.conf.autofit)

        pass

    # noinspection PyAttributeOutsideInit
    def create_layouts(self):
        main_layout = QtWidgets.QVBoxLayout(self)

        grp_layout = QtWidgets.QVBoxLayout()
        grp_layout.addWidget(self.btn_run)
        grp_layout.addWidget(self.btn_export)
        grp_layout.addWidget(self.btn_import)
        grp_layout.addWidget(self.btn_import_fbx)
        grp_layout.addWidget(self.lbl_exchange_status)
        grp_layout.addWidget(self.topology_details)
        grp_layout.addWidget(self.btn_select_errors)
        grp_layout.addWidget(self.cbx_use_link)

        # grp_layout.addWidget(self.btn_edit)
        grp = QtWidgets.QGroupBox("UV Operations")
        grp.setLayout(grp_layout)
        main_layout.addWidget(grp)

        # Export Settings
        grp_layout = QtWidgets.QVBoxLayout()
        grp_layout.addWidget(self.cbx_keepuv)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(QtWidgets.QLabel("Scripts"))
        hor_layout.addWidget(self.combo_scripts)
        grp_layout.addLayout(hor_layout)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(QtWidgets.QLabel("Up Axis"))
        hor_layout.addWidget(self.radioAxisY)
        hor_layout.addWidget(self.radioAxisZ)
        grp_layout.addLayout(hor_layout)

        grp = QtWidgets.QGroupBox("Export Settings")
        grp.setLayout(grp_layout)
        main_layout.addWidget(grp)

        # Utilites
        grp_layout = QtWidgets.QVBoxLayout()
        grp_layout.addWidget(self.btn_fix_shell_normals)
        grp_layout.addWidget(self.btn_edit_settings)
        # hor_layout = QtWidgets.QHBoxLayout()
        # hor_layout.addWidget(self.btn_uvl_edges)
        # grp_layout.addLayout(hor_layout)

        grp = QtWidgets.QGroupBox("Utilities")
        grp.setLayout(grp_layout)
        main_layout.addWidget(grp)

        # UV Packer
        grp_layout = QtWidgets.QVBoxLayout()
        grp = QtWidgets.QGroupBox("UV Packer")

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(self.btn_pack)
        grp_layout.addLayout(hor_layout)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(QtWidgets.QLabel("UV Set to pack"))
        hor_layout.addWidget(self.combo_pack_uvset)
        grp_layout.addLayout(hor_layout)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(QtWidgets.QLabel("Packing Quality"))
        hor_layout.addWidget(self.combo_pack_quality)
        grp_layout.addLayout(hor_layout)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(QtWidgets.QLabel("Mutations"))
        hor_layout.addWidget(self.dspin_pack_mutations)
        hor_layout.addWidget(QtWidgets.QLabel("Resolution"))
        hor_layout.addWidget(self.dspin_pack_resolution)
        grp_layout.addLayout(hor_layout)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(QtWidgets.QLabel("Margin"))
        hor_layout.addWidget(self.dspin_pack_margin)
        hor_layout.addWidget(QtWidgets.QLabel("Spacing"))
        hor_layout.addWidget(self.dspin_pack_spacing)
        grp_layout.addLayout(hor_layout)

        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(self.cbx_initial_scale_avg)
        grp_layout.addLayout(hor_layout)
        hor_layout = QtWidgets.QHBoxLayout()
        hor_layout.addWidget(self.cbx_layout_scaling)
        grp_layout.addLayout(hor_layout)

        grp_layout.addStretch()
        grp.setLayout(grp_layout)
        main_layout.addWidget(grp)
        pass

    def create_connections(self):
        self.btn_run.clicked.connect(self.riz_run)
        self.btn_export.clicked.connect(self.export_selected_meshes)
        self.btn_select_errors.clicked.connect(self.select_topology_errors)
        self.btn_import.clicked.connect(self.import_saved_uvs)
        self.btn_import_fbx.clicked.connect(self.import_explicit_fbx)
        self.btn_fix_shell_normals.clicked.connect(fix_shell_border_normals)
        self.btn_edit_settings.clicked.connect(self.browse_settings_location)

        self.cbx_keepuv.stateChanged.connect(self.set_config)
        self.slider_pack_uvmap.valueChanged.connect(self.ui_pack_update_labels)

        self.radioAxisY.clicked.connect(self.set_config)
        self.radioAxisZ.clicked.connect(self.set_config)
        # self.combo_scripts.currentIndexChanged.connect(self.ui_toggle_roundtrip_option)

        self.dspin_pack_mutations.valueChanged.connect(self.set_config)
        self.dspin_pack_resolution.valueChanged.connect(self.set_config)
        self.dspin_pack_margin.valueChanged.connect(self.set_config)
        self.dspin_pack_spacing.valueChanged.connect(self.set_config)
        self.cbx_layout_scaling.stateChanged.connect(self.set_config)

        self.btn_pack.clicked.connect(self.riz_pack)
        return    

    def link_busy(self, busy):
        self._link_busy = busy
        self.btn_run.setEnabled(not busy)
        self.btn_export.setEnabled(not busy)
        self.btn_import.setEnabled(not busy and bool(getattr(self, "export_index", {})))

    def link_error(self, message):
        self.link_ready = False
        self.link_busy(False)
        self.exchange_status("LINK ERROR", message)
        om.MGlobal.displayWarning("RizomUV Bridge: " + message)

    def ensure_link(self, callback, on_error=None):
        if self._link_busy:
            return False
        if not self.cbx_use_link.isChecked():
            self.link_error("Enable RizomUVLink for a verified exchange.")
            return False
        if not os.path.isfile(self.conf.apppath):
            self.link_error("The configured RizomUV executable is missing.")
            return False
        self.link_busy(True)
        self.exchange_status("LINK CONNECTING", "Waiting for a version reply from RizomUV.")
        def ready(reply):
            if not reply["ok"]:
                self.link_error(reply["error"])
                return
            endpoint = reply["data"]
            self.port = endpoint["port"]
            self.link_ready = True
            self.exchange_status("LINK CONNECTED", f"RizomUV {endpoint['version']}, PID {endpoint['pid']}")
            try:
                callback(endpoint)
            except (OSError, RuntimeError, ValueError) as error:
                (on_error or self.link_error)(str(error))
        self._link.request(self.conf.apppath, "ensure", ready)
        return True

    def riz_run(self):
        def connected(endpoint):
            self.link_busy(False)
        return self.ensure_link(connected)

    def riz_pack(self):
        resolution = self.dspin_pack_resolution.value()
        options = {
            "MapResolution": resolution,
            "Resolution": min(resolution, (128, 256, 512, 1024, 2048)[self.combo_pack_quality.currentIndex()]),
            "MaxMutations": self.dspin_pack_mutations.value(),
            "MarginSize": self.dspin_pack_margin.value() / resolution,
            "PaddingSize": self.dspin_pack_spacing.value() / resolution,
            "Translate": True,
            "Rotate.Step": 90,
            "LayoutScalingMode": 2 if self.cbx_layout_scaling.isChecked() else 0,
            "Scaling.Mode": 2 if self.cbx_initial_scale_avg.isChecked() else 0,
        }
        return self.riz_export(pack={"options": options, "uv_set": self.combo_pack_uvset.currentText()})

    def fbx_export(self, path=None):
        # FBX Export
        if not cmds.pluginInfo("fbxmaya", loaded=True, query=True):
            cmds.loadPlugin("fbxmaya")

        mel.eval("FBXPushSettings;")
        try:
            mel.eval('FBXExportSmoothingGroups -v true;')
            mel.eval('FBXExportTriangulate -v false;')
            mel.eval('FBXExportSmoothMesh -v false;')
            mel.eval('FBXExportUpAxis {};'.format(self.conf.upaxis))
            command = 'FBXExport -s -f "{}";'.format(path or self.conf.exportFile)
            print(command)
            mel.eval(command)
        finally:
            mel.eval("FBXPopSettings;")

        # End FBX Export
        return

    @staticmethod
    def indexed_mesh(transform):
        shapes = cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True, type="mesh") or []
        if len(shapes) != 1:
            raise RuntimeError("Bridge requires a transform with one polygon shape: " + transform)
        path = om2.MSelectionList().add(shapes[0]).getDagPath(0)
        if path.isInstanced():
            raise RuntimeError("Bridge cannot exchange instanced meshes: " + transform)
        mesh = om2.MFnMesh(path)
        counts, vertices = mesh.getVertices()
        return (tuple(counts), tuple(vertices), [tuple(p) for p in mesh.getPoints()],
                tuple(mesh.getUVSetNames()))

    @staticmethod
    def selected_mesh_transforms():
        transforms = {}
        for node in cmds.ls(selection=True, objectsOnly=True, long=True) or []:
            if cmds.nodeType(node) == "mesh":
                node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
            if cmds.nodeType(node) != "transform":
                raise RuntimeError("Select polygon meshes or their group: " + node)
            shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True,
                                        fullPath=True, type="mesh") or []
            shapes += cmds.listRelatives(node, allDescendents=True, noIntermediate=True,
                                         fullPath=True, type="mesh") or []
            if not shapes:
                raise RuntimeError("No polygon mesh under " + node)
            for shape in shapes:
                parent = shape.rsplit("|", 1)[0]
                transforms[parent] = None
        if not transforms:
            raise RuntimeError("Select at least one polygon mesh before Export.")
        return list(transforms)

    def build_export_index(self):
        index = {}
        identities = set()
        for node in self.selected_mesh_transforms():
            identity, = cmds.ls(node, uuid=True)
            if identity in identities:
                raise RuntimeError("Bridge cannot exchange instanced meshes: " + node)
            key = f"RIZ_{len(index) + 1:06d}"
            index[key] = (node, identity, self.indexed_mesh(node))
            identities.add(identity)
        return index

    def export_staged_meshes(self, path, index):
        selection = om2.MGlobal.getActiveSelectionList()
        dirty = cmds.file(query=True, modified=True)
        undo_enabled = cmds.undoInfo(query=True, state=True)
        group = None
        cmds.undoInfo(stateWithoutFlush=False)
        try:
            group_name = cmds.createNode("transform", name=":RizomUVExport_" + uuid.uuid4().hex,
                                         skipSelect=True)
            group = cmds.ls(group_name, long=True)[0]
            staged = om2.MSelectionList()
            for key, (node, _, _) in index.items():
                transform = cmds.createNode("transform", name=":" + key, parent=group, skipSelect=True)
                target = group + "|" + key
                if cmds.ls(transform, long=True) != [target]:
                    raise RuntimeError("Cannot stage technical FBX name: " + key)
                shape, = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type="mesh")
                src = om2.MSelectionList().add(shape).getDagPath(0)
                dst = om2.MSelectionList().add(target).getDependNode(0)
                copied = om2.MFnMesh().copy(src.node(), dst)
                copied_path = om2.MFnDagNode(copied).fullPathName()
                cmds.rename(copied_path, ":" + key + "Shape")
                cmds.sets(target, edit=True, forceElement="initialShadingGroup")
                matrix = cmds.xform(node, query=True, worldSpace=True, matrix=True)
                cmds.xform(target, worldSpace=True, matrix=matrix)
                staged.add(target)
            om2.MGlobal.setActiveSelectionList(staged)
            self.fbx_export(path)
        finally:
            try:
                if group is not None:
                    cmds.delete(group)
            finally:
                try:
                    om2.MGlobal.setActiveSelectionList(selection)
                    cmds.file(modified=dirty)
                finally:
                    cmds.undoInfo(stateWithoutFlush=undo_enabled)

    def export_error(self, message):
        self.link_busy(False)
        self.exchange_status("EXPORT ERROR", message)
        om.MGlobal.displayWarning("RizomUV Bridge: " + message)

    def import_error(self, error):
        status = "TOPOLOGY CHANGED" if isinstance(error, TopologyChanged) else "SESSION MISMATCH"
        self.exchange_status(status, str(error))

    @staticmethod
    def topology_preflight(nodes):
        flags = (
            ("nonManifoldEdges", "Non-manifold edge"),
            ("nonManifoldVertices", "Non-manifold vertex"),
            ("laminaFaces", "Lamina face"),
            ("invalidEdges", "Invalid edge"),
            ("invalidVertices", "Invalid vertex"),
        )
        issues = []
        for node in nodes:
            shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True,
                                        fullPath=True, type="mesh") or []
            for shape in shapes:
                path = om2.MSelectionList().add(shape).getDagPath(0)
                mesh = om2.MFnMesh(path)
                edges = {tuple(sorted(mesh.getEdgeVertices(edge))): edge for edge in range(mesh.numEdges)}
                faces = om2.MItMeshPolygon(path)
                while not faces.isDone():
                    vertices = tuple(faces.getVertices())
                    if len(vertices) > 3:
                        perimeter = {tuple(sorted((a, b))) for a, b in zip(vertices, vertices[1:] + vertices[:1])}
                        triangles = faces.getTriangles()[1]
                        sides = {tuple(sorted((triangles[start + i], triangles[start + (i + 1) % 3])))
                                 for start in range(0, len(triangles), 3) for i in range(3)}
                        for side in sorted((sides - perimeter) & edges.keys()):
                            face = faces.index()
                            issues.append((f"{shape}.f[{face}]", f"Tessellation overlaps mesh edge e[{edges[side]}]"))
                            issues.append((f"{shape}.e[{edges[side]}]", f"Edge reused by tessellation of f[{face}]"))
                    faces.next()
                for flag, label in flags:
                    for row in cmds.polyInfo(shape, **{flag: True}) or []:
                        component = re.search(r"\.(e|vtx|f)\[([0-9:]+)\]", row)
                        if not component:
                            raise RuntimeError(f"{label} on {shape}: {row.strip()}")
                        issues.append((shape + component.group(), label))
        return issues

    def show_preflight(self, issues):
        self.topology_details.setPlainText("\n".join(f"{label}: {path}" for path, label in issues))
        self.topology_details.setVisible(bool(issues))
        self.btn_select_errors.setEnabled(bool(issues))
        if issues:
            self.exchange_status("EXPORT ERROR", f"Topology preflight found {len(issues)} component records.")

    def select_topology_errors(self):
        try:
            if self._preflight_scene != self.scene_identity():
                raise RuntimeError("The scene changed. Run Export to check the current selection.")
            nodes = [self.resolve_target(identity, path) for identity, path in self._preflight_targets.items()]
            issues = self.topology_preflight(nodes)
            self.show_preflight(issues)
            if issues:
                cmds.select(list(dict.fromkeys(path for path, _ in issues)), replace=True)
            else:
                self.exchange_status("READY", "No topology errors remain in the checked meshes.")
        except (RuntimeError, ValueError) as error:
            self.show_preflight([])
            self.export_error(str(error))

    def export_selected_meshes(self):
        return self.riz_export()

    def riz_export(self, use_script=True, load_model=True, pack=None):
        if self._link_busy:
            return False
        try:
            self.show_preflight([])
            index = self.build_export_index()
            scene = self.scene_identity()
            self._preflight_scene = scene
            self._preflight_targets = {identity: node for node, identity, _ in index.values()}
            issues = self.topology_preflight(self._preflight_targets.values())
            if issues:
                self.show_preflight(issues)
                return False
        except (RuntimeError, ValueError) as error:
            self.export_error(str(error))
            return False

        def send(endpoint):
            if endpoint["existing"] or self._last_connected_fbx:
                answer = QtWidgets.QMessageBox.question(
                    self, "RizomUV Bridge Export",
                    "Save the open RizomUV document with Ctrl+S before replacing it. Continue only if it is saved.",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.Cancel,
                    QtWidgets.QMessageBox.Cancel)
                if answer != QtWidgets.QMessageBox.Yes:
                    self.link_busy(False)
                    self.exchange_status("LINK CONNECTED", "Export cancelled. Previous exchange retained.")
                    return
            def verify_scene():
                if scene != self.scene_identity():
                    raise RuntimeError("Maya scene changed during Export.")
                for node, identity, mesh in index.values():
                    if cmds.ls(node, uuid=True) != [identity] or self.indexed_mesh(node) != mesh:
                        raise RuntimeError("Maya target changed during Export: " + node)
            verify_scene()
            # Preserve previous verified files. Publish only after readiness and readback.
            folder, filename = os.path.split(self.conf.exportFile)
            generation = os.path.join(folder, "sessions", uuid.uuid4().hex)
            os.makedirs(generation)
            exchange = os.path.join(generation, filename).replace(chr(92), "/")
            staged = exchange[:-4] + ".pending.fbx"
            try:
                self.export_staged_meshes(staged, index)
            except (OSError, RuntimeError, ValueError):
                if os.path.isfile(staged):
                    os.remove(staged)
                raise
            if not os.path.getsize(staged):
                raise RuntimeError("FBX export produced an empty file.")
            baseline = self.exchange_digest(staged)
            os.replace(staged, exchange)
            expected = sorted(size for _, _, mesh in index.values() for size in mesh[0])
            self._last_connected_fbx = exchange
            self.active_export_file = None
            self.export_index = {}
            self.export_digest = None
            self.exchange_status("LINK CONNECTED", "Checking the exported FBX in RizomUV.")
            def accepted(reply):
                if not reply["ok"]:
                    self.export_error(reply["error"])
                    return
                try:
                    verify_scene()
                    self.commit_exchange(exchange, baseline, index)
                except (OSError, RuntimeError, ValueError) as error:
                    self.export_error(str(error))
                    return
                self.link_busy(False)
            self._link.request(self.conf.apppath, "load", accepted, path=exchange, expected=expected, pack=pack)
        return self.ensure_link(send, on_error=self.export_error)

    @staticmethod
    def exchange_digest(path):
        digest = hashlib.sha256()
        with open(path, "rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def import_saved_uvs(self):
        try:
            return self.riz_import()
        except (OSError, RuntimeError) as error:
            self.import_error(error)
            om.MGlobal.displayError("RizomUV Bridge: " + str(error))
            return False

    def riz_import(self):
        if getattr(self, "_exchange_scene", None) != self.scene_identity():
            self.restore_exchange()
        return_file = getattr(self, "active_export_file", None)
        if return_file and not os.path.isfile(return_file):
            self.exchange_status("SESSION MISMATCH", "Missing session FBX: " + return_file)
        if not getattr(self, "export_index", None) or not return_file or not os.path.isfile(return_file):
            om.MGlobal.displayWarning("Export meshes from this Bridge window before importing.")
            return False

        if not getattr(self, "export_digest", None) or self.exchange_digest(return_file) == self.export_digest:
            self.exchange_status("SESSION READY", "Save the FBX in RizomUV before importing.\n" + return_file)
            return False
        changed = self.transfer_fbx(return_file, self.export_index)
        if changed:
            self._last_exchange_operation = "Import"
            self.exchange_status("IMPORT SUCCESS", ", ".join(self.export_index) + "\n" + return_file)
        return changed

    @contextmanager
    def stage_fbx(self, path, inspect_only=False):
        if not os.path.isfile(path):
            raise OSError("Source FBX is missing: " + path)
        if not cmds.pluginInfo("fbxmaya", loaded=True, query=True):
            cmds.loadPlugin("fbxmaya")
        namespace = "RIZOMUV_" + uuid.uuid4().hex
        previous_namespace = cmds.namespaceInfo(currentNamespace=True, absoluteName=True)
        selection = om2.MGlobal.getActiveSelectionList()
        undo_enabled = cmds.undoInfo(query=True, state=True)
        dirty = cmds.file(query=True, modified=True)
        staged = False
        cmds.undoInfo(stateWithoutFlush=False)
        try:
            cmds.namespace(add=":" + namespace)
            cmds.namespace(set=":" + namespace)
            mel.eval("FBXPushSettings;")
            try:
                mel.eval("FBXImportMode -v add;")
                cmds.file(path, i=True, type="FBX", returnNewNodes=True, executeScriptNodes=False)
            finally:
                mel.eval("FBXPopSettings;")
                cmds.namespace(set=previous_namespace)
            members = cmds.namespaceInfo(":" + namespace, listOnlyDependencyNodes=True,
                                         recurse=True, dagPath=True) or []
            meshes = {}
            for node in (cmds.ls(members, long=True, type="transform") or []) if members else []:
                if cmds.listRelatives(node, shapes=True, noIntermediate=True, type="mesh"):
                    source_path = node.replace("|" + namespace + ":", "|")
                    meshes[source_path] = node
            if not meshes:
                raise RuntimeError("The FBX contains no polygon meshes.")
            yield meshes, "RizomUV Transfer UVs " + namespace[-8:], selection
            staged = True
        finally:
            cmds.undoInfo(stateWithoutFlush=False)
            try:
                if cmds.namespaceInfo(currentNamespace=True, absoluteName=True) != previous_namespace:
                    cmds.namespace(set=previous_namespace)
                if cmds.namespace(exists=":" + namespace):
                    cmds.namespace(removeNamespace=":" + namespace, deleteNamespaceContent=True)
                om2.MGlobal.setActiveSelectionList(selection)
                if inspect_only or not staged:
                    cmds.file(modified=dirty)
            finally:
                cmds.undoInfo(stateWithoutFlush=undo_enabled)

    def transfer_fbx(self, path, targets, explicit=False, confirm=None):
        if not cmds.undoInfo(query=True, state=True):
            raise RuntimeError("Enable Maya Undo before importing UVs.")
        originals = {}
        resolved = {}
        if not targets or len({value[1] for value in targets.values()}) != len(targets):
            raise RuntimeError("Map each FBX mesh to a distinct Maya target.")
        for key, (target, identity, exported) in targets.items():
            target = self.resolve_target(identity, target)
            current = self.indexed_mesh(target)
            if current[:3] != exported[:3]:
                raise TopologyChanged("Maya target topology or vertex positions changed: " + target)
            if current[3] != exported[3]:
                raise RuntimeError("Maya target UV sets changed: " + target)
            originals[key] = cmds.polyUVSet(target, currentUVSet=True, query=True)
            resolved[key] = (target, identity, exported)
        targets = resolved

        with self.stage_fbx(path) as (meshes, label, selection):
            if explicit:
                by_name = meshes
                if not targets.keys() <= by_name.keys():
                    raise RuntimeError("An explicitly selected source mesh is missing.")
            else:
                by_name = {}
                for source, node in meshes.items():
                    name = source.rsplit("|", 1)[-1].rsplit(":", 1)[-1]
                    if name in by_name:
                        raise RuntimeError("Duplicate mesh name in return FBX: " + name)
                    by_name[name] = node
                if by_name.keys() != targets.keys():
                    raise RuntimeError("Return meshes do not match the last export.")
            for name, (target, identity, exported) in targets.items():
                candidate = self.indexed_mesh(by_name[name])
                if candidate[:2] != exported[:2] or len(candidate[2]) != len(exported[2]):
                    raise TopologyChanged("FBX vertex/face order changed: " + name)
                for before, after in zip(exported[2], candidate[2]):
                    if any(abs(x-y)>1e-5*max(1,abs(x)) for x,y in zip(before, after)):
                        raise TopologyChanged("FBX vertex positions or numbering changed: " + name)
                required = set(exported[3])
                if not required.issubset(candidate[3]):
                    raise RuntimeError("FBX is missing original UV set names: " + name)
                # Rizom can add a channel from another mesh in a multi-object FBX.
                # Trim only the transient donor; never add that channel to a Maya target.
                for extra in set(candidate[3]) - required:
                    cmds.polyUVSet(by_name[name], delete=True, uvSet=extra)
            if explicit:
                for source, (_, _, exported) in targets.items():
                    shape, = cmds.listRelatives(by_name[source], shapes=True, fullPath=True,
                                                noIntermediate=True, type="mesh")
                    mesh = om2.MFnMesh(om2.MSelectionList().add(shape).getDagPath(0))
                    for uv_set in exported[3]:
                        u, v = mesh.getUVs(uv_set)
                        counts, ids = mesh.getAssignedUVs(uv_set)
                        if (len(counts) != len(exported[0]) or any(count not in (0, size)
                                for count, size in zip(counts, exported[0])) or sum(counts) != len(ids)
                                or len(u) != len(v) or any(i < 0 or i >= len(u) for i in ids)):
                            raise RuntimeError("Invalid face-corner UV assignments: " + source)
            if confirm is not None and not confirm():
                raise TransferCancelled()
            # FBX imports are not fully undoable. Only the explicitly duplicated
            # donors belong to the Maya undo chunk; the FBX staging nodes never do.
            cmds.undoInfo(stateWithoutFlush=True)
            om2.MGlobal.setActiveSelectionList(selection)
            cmds.undoInfo(openChunk=True, chunkName=label)
            try:
                for name, (target, _, _) in targets.items():
                    donor = cmds.duplicate(target, name=":RizomUVUndoDonor_" + uuid.uuid4().hex)[0]
                    def mesh_fn(transform):
                        shape = cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True)[0]
                        return om2.MFnMesh(om2.MSelectionList().add(shape).getDagPath(0))
                    imported_fn = mesh_fn(by_name[name])
                    donor_fn = mesh_fn(donor)
                    for uv_set in imported_fn.getUVSetNames():
                        us, vs = imported_fn.getUVs(uv_set)
                        counts, ids = imported_fn.getAssignedUVs(uv_set)
                        donor_fn.clearUVs(uv_set)
                        if len(us):
                            donor_fn.setUVs(us, vs, uv_set)
                            donor_fn.assignUVs(counts, ids, uv_set)
                    cmds.polyTransfer(target, alternateObject=donor, constructionHistory=False,
                                      uvSets=True, vertices=False, vertexColor=False)
                    current = originals[name]
                    if current:
                        cmds.polyUVSet(target, currentUVSet=True, uvSet=current[0])
                    cmds.delete(donor)
            except Exception:
                cmds.undoInfo(closeChunk=True)
                if cmds.undoInfo(query=True, undoName=True) == label:
                    cmds.undo()
                raise
            else:
                cmds.undoInfo(closeChunk=True)
        return True

    def import_explicit_fbx(self):
        try:
            selected = self.selected_mesh_transforms()
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Import RizomUV FBX", "", "FBX (*.fbx)")
            if not path:
                return False
            baseline = self.exchange_digest(path)
            with self.stage_fbx(path, inspect_only=True) as (meshes, _, __):
                sources = sorted(meshes)
            targets = {}
            for target in selected:
                source, ok = QtWidgets.QInputDialog.getItem(self, "Match FBX mesh", target, sources, editable=False)
                if not ok:
                    return False
                targets[source] = (target, cmds.ls(target, uuid=True)[0], self.indexed_mesh(target))
                sources.remove(source)
                if not sources and len(targets) < len(selected):
                    raise RuntimeError("The FBX has fewer meshes than the Maya selection.")
            if self.exchange_digest(path) != baseline:
                raise RuntimeError("The selected FBX changed during mapping.")
            def confirm():
                labels = [f"{source} Р Р†РІР‚В РІР‚в„ў {item[0]}" for source, item in targets.items()]
                message = "Topology, vertex positions and UV sets matched. Transfer UVs?\n\n"
                return QtWidgets.QMessageBox.question(self, "Import FBX", message + "\n".join(labels)) == QtWidgets.QMessageBox.Yes
            changed = self.transfer_fbx(path, targets, explicit=True, confirm=confirm)
            if changed:
                self._last_exchange_operation = "Import FBX"
                self.exchange_status("IMPORT SUCCESS", path)
            return changed
        except TransferCancelled:
            return False
        except (OSError, RuntimeError) as error:
            self.exchange_status("SESSION MISMATCH", str(error))
            QtWidgets.QMessageBox.warning(self, "Import FBX", str(error))
            return False

    def riz_link(self):
        """
        Establishes link with RizomUV. Even though this is just a single line, I want it in a function to refresh UI.
        """


    def browse_settings_location(self):
        os.startfile(os.path.dirname(self.conf.config_file_path))

    def ui_pack_update_labels(self):
        print("Value changed")
        self.label_uvmap.setText(str(self.slider_pack_uvmap.value()))

    def ui_update_uvchannels(self):
        self.combo_pack_uvset.clear()
        try:
            node = self.selected_mesh_transforms()[0]
        except RuntimeError:
            return
        uv_sets = cmds.polyUVSet(node, allUVSets=True, query=True) or []
        current = cmds.polyUVSet(node, currentUVSet=True, query=True) or []
        self.combo_pack_uvset.addItems(uv_sets)
        if current and current[0] in uv_sets:
            self.combo_pack_uvset.setCurrentIndex(uv_sets.index(current[0]))

    def cleanse_namespaces(self):
        """ Step One --
            Try to delete all existing RIZOMUV namespaces until it fails, this should get rid of stacked instances like
            RIZOMUV:RIZOMUV:RIZOMUV
        """
        fail = False
        while(not fail):
            try:
                cmds.namespace(rm=':RIZOMUV', mnr=True)
            except:
                fail = True

        """ Step Two -- 
            In one scene I got the namespaces had gotten renamed to RIZOMUV1, RIZOMUV2, RIZOMUV3 etc
            so this finds any leftoverrs and deletes them.
        """
        # existing_ns = cmds.namespaceInfo(listNamespace=True, listOnlyNamespaces=True)
        # for entry in existing_ns:
        # 	if 'RIZOMUV' in entry:
        # 		cmds.namespace(rm=entry, mnr=True)
        #
        # return

        """ Step Two, updated --
            Let's try to remove other namespaces than simply RIZOM as having others can prevent the import from working
        """
        c = cmds.listRelatives(ad=True)
        if not c:
            return

        for obj in c:
            ns_split = obj.split(':')
            if len(ns_split)>1:
                result = cmds.confirmDialog(m="Selected objects have namespaces assigned. \n"
                                            "These must go before you can use the tool correctly\n"
                                            "Should I delete them for you? (Including on unselected objects)\n\n"
                                            "Namespace on object: \n%s" % ns_split[0], button=['Remove', 'Cancel'])
                if result == 'Remove':
                    cmds.namespace(rm=ns_split[0], mnr=True)
                else:
                    return
        return

    def write_to_lua_file(self, command):
        with open(self.conf.rizom_script_path, 'w') as f:
            f.write(command)
            print("<RIZOM> Wrote command to lua file:", self.conf.rizom_script_path)
            for line in command.split("\n"):
                print("\t", line)
        return

    def set_config(self):
        self.conf.loaduvs = self.cbx_keepuv.isChecked()

        if self.radioAxisY.isChecked():
            self.conf.upaxis = "Y"
        else:
            self.conf.upaxis = "Z"

        self.conf.mutations = self.dspin_pack_mutations.value()
        self.conf.resolution = self.dspin_pack_resolution.value()
        self.conf.margin = self.dspin_pack_margin.value()
        self.conf.spacing = self.dspin_pack_spacing.value()
        self.conf.autofit = self.cbx_layout_scaling.isChecked()

        self.config_updated = True
        self.conf.save_xml()

    def closeEvent(self, event):
        self.conf.save_xml()


def GetMayaWidget():
    """
    Return the Maya main window widget as a Python object
    """
    main_window_ptr = omui.MQtUtil.mainWindow()
    if sys.version_info.major >= 3:
        return wrapInstance(int(main_window_ptr), QtWidgets.QWidget)
    else:
        return wrapInstance(long(main_window_ptr), QtWidgets.QWidget)


def fix_shell_border_normals():
    obj_list = cmds.ls(sl=True, o=True)
    all_final_borders = []

    for sub_obj in obj_list:
        cmds.select(sub_obj, r=True)

        cmds.polyNormalPerVertex(ufn=True)
        cmds.polySoftEdge(sub_obj, a=180, ch=1)
        print("Soften all")

        # Select object UVs
        cmds.select(sub_obj + '.map[*]')
        mel.eval('polySelectBorderShell 1;')
        uv_border = cmds.polyListComponentConversion(te=True, internal=True)
        uv_border = cmds.ls(uv_border, fl=True)
        final_border = []

        # Magical filter
        for curEdge in uv_border:
            edge_uvs = cmds.polyListComponentConversion(curEdge, tuv=True)
            edge_uvs = cmds.ls(edge_uvs, fl=True)

            if len(edge_uvs) > 2:
                final_border.append(curEdge)

        cmds.polySoftEdge(final_border, a=0, ch=1)
        all_final_borders.append(final_border)

    cmds.select(cl=True)
    for sel_l in all_final_borders:
        cmds.select(sel_l, add=True)
    cmds.hilite(obj_list)

_bridge_window = None


def run():
    global _bridge_window
    if _bridge_window is not None and isValid(_bridge_window):
        if getattr(_bridge_window, "_exchange_scene", None) != _bridge_window.scene_identity():
            _bridge_window.restore_exchange()
        _bridge_window.show(dockable=True)
        _bridge_window.raise_()
        return _bridge_window

    scriptJobs = cmds.scriptJob(listJobs=True) or []
    for sj in scriptJobs:
        if "RizomBridge" in sj:
            print(PRNT_STRING, "Killing preexisting scriptJob:", sj)
            cmds.scriptJob(kill=int(sj.split(':')[0]))

    _bridge_window = RizomUVBridgeWindow()
    _bridge_window.show(dockable=True)
    return _bridge_window


if __name__ == "__main__":
    run()









