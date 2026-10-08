import maya.cmds as cmds
import maya.mel as mel
import maya.api.OpenMaya as om

from webbrowser import open_new_tab
from functools import partial
from pathlib import Path
import re
import difflib

from ..GN_source import GN_GetSelection, GN_Print, GN_Name
from ..GN_source.fbx_utils import get_element


def sorted_alphanumeric(data):
    convert = lambda text: int(text) if text.isdigit() else text.lower()
    alphanum_key = lambda key: [convert(c) for c in re.split(r"([0-9]+)", str(key))]
    return sorted(data, key=alphanum_key)


def replace_obj_string(match):
    return f"g {match.group(1)}"


def check_obj(file):
    polygroups = False
    fileContent = open(file, "r", encoding="utf-8", errors="ignore").read()

    # Fix OBJ if it's from Blender
    blender = re.match(r"^# Blender.*$\n", fileContent, flags=re.MULTILINE)
    if blender and re.search(r"^o \w+$\n", fileContent, flags=re.MULTILINE):
        # Remove vertex groups
        if re.search(r"^g .+$\n", fileContent, flags=re.MULTILINE):
            fileContent = re.sub(r"^g .+$\n", "", fileContent, flags=re.MULTILINE)

        # Convert objects to geometry
        fileContent = re.sub(r"^o (\w+$\n)", replace_obj_string, fileContent, flags=re.MULTILINE)

        with open(file, "w", encoding="utf-8", errors="ignore") as f:
            f.write(fileContent)
    else:
        # Check for polygroups
        geometry = re.findall(r"^g ([\w| ]+)$\n", fileContent, flags=re.MULTILINE)
        polygroups = re.match(r"^# Exported with polygroups\n", fileContent, flags=re.MULTILINE)

        if polygroups:
            polygroups = len(geometry) > 1
        elif len(geometry) != len(set(geometry)):
            polygroups = True

    return polygroups


def read_objects(geometry, increment=True, prefix="|GN_Import:"):
    objects = []

    for geo in geometry:
        obj = prefix + geo

        if increment:
            while obj in objects:
                obj = GN_Name.GN_IncrementName(obj)
        elif obj in objects:
            continue

        objects.append(obj)

    return objects


def hex_to_rgba(hex_value):
    if len(hex_value) == 8:
        rgba = [int(hex_value[i:i + 2], 16) / 255.0 for i in (2, 4, 6, 0)]
    else:
        rgba = [1.0, 1.0, 1.0, 1.0]
    return rgba


def hex_to_color(hexList):
    colorList = om.MColorArray()
    for hex_value in hexList:
        if len(hex_value) == 8:
            rgba = [int(hex_value[i:i + 2], 16) / 255.0 for i in (2, 4, 6, 0)]
            color = om.MColor().setColor(rgba, model=om.MColor.kRGB, dataType=om.MColor.kFloat)
        else:
            rgba = [1.0, 1.0, 1.0, 1.0]
            color = om.MColor().setColor(rgba, model=om.MColor.kRGB, dataType=om.MColor.kFloat)

        colorList.append(color)

    return colorList


def rgb_to_color(rgbList):
    colorList = om.MColorArray()
    for rgb in rgbList:
        rgba = [float(n) for n in rgb.split(" ")] + [1.0]
        color = om.MColor().setColor(rgba, model=om.MColor.kRGB, dataType=om.MColor.kFloat)
        colorList.append(color)
    return colorList


def GN_importVertexColor(objects, file, polygroups=False):
    # Initialize variables
    objectsAll, colorAll, vtxAll = [], [], []

    # Read file content and check where file was exported from
    fileContent = open(file, "r", encoding="utf-8", errors="ignore").read()
    zbrush = re.match(r"^# File exported by ZBrush.*$\n", fileContent, flags=re.MULTILINE)
    blender = re.match(r"^# Blender.*$\n", fileContent, flags=re.MULTILINE)

    # Get object names
    if polygroups:
        geometry = []
        objectsAll = objects
    else:
        geometry = re.findall(r"^g ([\w| ]+)$\n", fileContent, flags=re.MULTILINE)
        objectsAll = read_objects(geometry, increment=False)

    # If file from ZBrush
    if zbrush:
        # ZBrush writes a strange unreadable line at the end of the file, so remove it
        fileContent = fileContent[:fileContent.rfind("\n")]

        # Get vertex colors
        hexList = []
        mrgb_lines = re.findall(r"^#MRGB ([a-z0-9]+)$\n", fileContent, flags=re.MULTILINE)
        for line in mrgb_lines:
            hexList.extend([line[i:i + 8] for i in range(0, len(line), 8)])

        # Build color and vertex list
        if len(geometry) > 1:
            total = 0
            objects_data = re.split(r"^g [\w| ]+$\n", fileContent, 0, flags=re.MULTILINE)[1:]
            for data in objects_data:
                # Read vertices from object data
                vertices = re.findall(r"\b\s(\d+)/", data) or re.findall(r"\b\s(\d+)", data)

                # Remove duplicate indices
                vertices = list(dict.fromkeys(vertices))
                vertexCount = len(vertices)

                # Get vertex range
                if total <= 0:
                    vertices = list(range(vertexCount))
                else:
                    minimum = total + 1
                    vertices = [int(vtx) - minimum for vtx in vertices]

                # Get color values
                maximum = total + vertexCount
                hex_chunk = hexList[total:maximum]
                color = hex_to_color(hex_chunk)

                # Update main list
                colorAll.append(color)
                vtxAll.append(vertices)
                total += vertexCount
        else:
            vertices = list(range(len(hexList)))
            color = hex_to_color(hexList)
            colorAll.append(color)
            vtxAll.append(vertices)

    # If file from Blender
    elif blender:
        # Get vertex colors
        objects_data = re.split(r"^g [\w| ]+$\n", fileContent, 0, flags=re.MULTILINE)[1:]
        for data in objects_data:
            rgb = re.findall(r"^v(?: [\d.-]+){3} ((?:[\d.-]+ ){2}(?:[\d.-]+))$\n", data, flags=re.MULTILINE)
            color = rgb_to_color(rgb)
            colorAll.append(color)
            vtxAll.append([])

    # If file from Maya
    else:
        print("maya")

        # Get vertex colors
        objects_data = re.split(r"(?:^v .+$\n)+", fileContent, 0, flags=re.MULTILINE)[1:]
        for data in objects_data:
            mrgb_lines = re.findall(r"^#MRGB ([a-z0-9]+)$\n", data, flags=re.MULTILINE)
            if len(mrgb_lines):
                hexList = []
                for line in mrgb_lines:
                    hexList.extend([line[i:i + 8] for i in range(0, len(line), 8)])
                color = hex_to_color(hexList)
                colorAll.append(color)
                vtxAll.append([])
            else:
                colorAll.append([])
                vtxAll.append([])

    # Stop if we can't find any vertex color
    if not objectsAll:
        return

    # Progress bar
    gMainProgressBar = mel.eval("$gMainProgressBar = $gMainProgressBar")
    cmds.progressBar(
        gMainProgressBar,
        e=True,
        bp=True,
        ii=True,
        st="Importing vertex color...",
        max=len(objectsAll)
    )

    # Loop objects
    for i, obj in enumerate(objectsAll):
        # Progress bar
        if cmds.progressBar(gMainProgressBar, q=True, ic=True):
            break

        # Check that object has color data
        if not len(colorAll[i]):
            continue

        # Get corresponding object
        if not polygroups:
            matches = difflib.get_close_matches(obj, objects)
            if not matches:
                continue
            obj = matches[0]

        # Make sure object does exist
        if not cmds.objExists(obj):
            continue

        # Get fnMesh
        objList = om.MSelectionList().add(obj)
        dag = objList.getDagPath(0)
        fnMesh = om.MFnMesh(dag)

        # Get vertices if file not from ZBrush
        if not zbrush:
            vertexCount = fnMesh.numVertices
            vtxAll[i] = list(range(vertexCount))

        # Set & display vertex color
        try:
            fnMesh.setVertexColors(colorAll[i], vtxAll[i], rep=om.MFnMesh.kRGBA)
            fnMesh.displayColors = True
        except Exception:
            pass

        # Progress bar
        cmds.progressBar(gMainProgressBar, e=True, s=1)

    # Progress bar
    cmds.progressBar(gMainProgressBar, e=True, ep=True)


def GN_DeleteMaterial(material):
    if cmds.objExists(material):
        defaultNodes = cmds.ls(l=True, dn=True)
        connections = [conn for conn in (cmds.listConnections(material) or []) if conn not in defaultNodes]
        cmds.delete(material)
        if connections:
            cmds.delete(connections)


def GN_GetMaterialSG(material):
    sg = cmds.listConnections(material, t="shadingEngine")
    if sg:
        sgName = sg[0]
    else:
        sgName = cmds.sets(r=True, nss=True, em=True, n=material + "SG")
        cmds.connectAttr(material + ".outColor", sgName + ".surfaceShader", f=True)
    return sgName


# Main function
def GN_PerformImport_NEW(filetype=2):
    """
    filetype:
    1 = ma
    2 = obj
    3 = fbx
    """

    path = Path("C:/temp")

    if not path.exists():
        om.MGlobal.displayWarning("No folder")
        return

    extension_map = {
        1: ".ma",
        2: ".obj",
        3: ".fbx",
    }
    ext = extension_map.get(filetype, ".obj")

    files = sorted(path.glob(f"*{ext}"), key=lambda p: p.stat().st_mtime, reverse=True)

    if not files:
        om.MGlobal.displayWarning(f"NO {ext.upper()} FOUND")
        return

    file_path = files[0].as_posix()
    print("IMPORT:", file_path)

    if ext == ".obj":
        try:
            if not cmds.pluginInfo("objImport", q=True, loaded=True):
                cmds.loadPlugin("objImport")
        except Exception:
            try:
                cmds.loadPlugin("objExport")
            except Exception:
                pass

    if ext == ".fbx":
        try:
            if not cmds.pluginInfo("fbxmaya", q=True, loaded=True):
                cmds.loadPlugin("fbxmaya")
        except Exception:
            pass

    try:
        if ext == ".obj":
            cmds.file(file_path, i=True, type="OBJ", ignoreVersion=True, ra=True)
        elif ext == ".ma":
            cmds.file(file_path, i=True, type="mayaAscii", ignoreVersion=True, ra=True)
        elif ext == ".fbx":
            cmds.file(file_path, i=True, type="FBX", ignoreVersion=True, ra=True)
        else:
            om.MGlobal.displayWarning(f"Unsupported file type: {ext}")
            return
    except Exception as e:
        om.MGlobal.displayError(f"Import failed: {e}")
        return

    objects = cmds.listRelatives(cmds.ls(geometry=True), p=True, f=True) or []

    print("IMPORTED:", objects)

    if not objects:
        om.MGlobal.displayWarning("IMPORT FAILED")
        return

    try:
        if ext == ".obj":
            polygroups = check_obj(file_path)
            GN_importVertexColor(objects, file_path, polygroups)
    except Exception as e:
        print("Vertex color error:", e)

    om.MGlobal.displayInfo("DONE")


# Create window
class GN_Import(object):
    def __init__(self, optionBox=False, *args, **kwargs):
        # Create default variables
        self.pfx = "GNI_"
        self.windowName = self.pfx + "window"
        self.windowSizeMenuItem = self.pfx + "saveWindowSize_menuItem"

        self.windowTitle = "GN Import"
        self.runLabel = "Import"
        self.windowSize = [546, 350]

        # Create option variables
        self.saveWindowSize = self.pfx + "saveWindowSize"
        self.mode = self.pfx + "mode"
        self.filetype = self.pfx + "filetype"
        self.axisConversion = self.pfx + "axisConversion"
        self.selectObject = self.pfx + "selectObject"
        self.mergeUvs = self.pfx + "mergeUvs"
        self.smoothingGroups = self.pfx + "smoothingGroups"
        self.polyClean = self.pfx + "polyClean"
        self.vertexColor = self.pfx + "vertexColor"
        self.materialsMode = self.pfx + "materialsMode"

        # Create window or run command
        if optionBox:
            self.createWindow()
        elif optionBox is not None:
            self.runCmd(closeWindow=False, **kwargs)

    # Help command
    def helpCmd(self, *args):
        open_new_tab("https://gabrielnadeau.com/pages/gn-zbrushmaya-importexport-tool")

    # Run command
    def runCmd(self, closeWindow=False, **kwargs):
        # Get option variables
        self.defaultSettings(reset=False)

        if "filetype" in kwargs:
            filetype = kwargs["filetype"]
        else:
            filetype = cmds.optionVar(q="GNIE_filetype")

        # Import
        GN_PerformImport_NEW(filetype)

        # Close window if specified
        if closeWindow:
            self.closeWindow()

    def sync(self):
        if cmds.window("GNE_window", ex=True):
            from ..GN_scripts import GN_Export
            GN_Export.GN_Export(optionBox=None).windowSetup()

    # Close window
    def closeWindow(self):
        if cmds.window(self.windowName, ex=True):
            cmds.evalDeferred(
                'import maya.cmds as cmds; cmds.deleteUI("' + self.windowName + '", wnd=True)'
            )

    # Window size
    def resizeWindow(self):
        if cmds.optionVar(q=self.saveWindowSize) == 0:
            cmds.window(self.windowName, e=True, wh=self.windowSize)

    # Default settings
    def defaultSettings(self, reset=False):
        if cmds.optionVar(ex=self.saveWindowSize) == 0:
            cmds.optionVar(iv=(self.saveWindowSize, 1))
        if reset or cmds.optionVar(ex="GNIE_mode") == 0:
            cmds.optionVar(iv=("GNIE_mode", 1))
        if reset or cmds.optionVar(ex="GNIE_filetype") == 0:
            cmds.optionVar(iv=("GNIE_filetype", 1))
        if reset or cmds.optionVar(ex=self.axisConversion) == 0:
            cmds.optionVar(iv=(self.axisConversion, 1))
        if reset or cmds.optionVar(ex=self.selectObject) == 0:
            cmds.optionVar(iv=(self.selectObject, 1))
        if reset or cmds.optionVar(ex=self.mergeUvs) == 0:
            cmds.optionVar(iv=(self.mergeUvs, 1))
        if reset or cmds.optionVar(ex=self.smoothingGroups) == 0:
            cmds.optionVar(fv=(self.smoothingGroups, 1))
        if reset or cmds.optionVar(ex=self.polyClean) == 0:
            cmds.optionVar(iv=(self.polyClean, 1))
        if reset or cmds.optionVar(ex="GNIE_vertexColor") == 0:
            cmds.optionVar(iv=("GNIE_vertexColor", 0))
        if reset or cmds.optionVar(ex=self.materialsMode) == 0:
            cmds.optionVar(iv=(self.materialsMode, 2))

    # Reset settings
    def resetSettings(self, sync=False, *args):
        self.defaultSettings(reset=True)
        self.windowSetup()
        if sync:
            self.sync()

    # Save settings
    def saveSettings(self, sync=False, *args):
        cmds.optionVar(iv=(self.saveWindowSize, cmds.menuItem(self.windowSizeMenuItem, q=True, cb=True)))
        cmds.optionVar(iv=("GNIE_mode", cmds.radioButtonGrp(self.mode, q=True, sl=True)))
        filetype = cmds.optionMenu(self.filetype, q=True, sl=True)
        cmds.optionVar(iv=("GNIE_filetype", filetype))
        cmds.optionVar(iv=(self.axisConversion, cmds.checkBoxGrp(self.axisConversion, q=True, v1=True)))
        cmds.optionVar(iv=(self.selectObject, cmds.checkBoxGrp(self.selectObject, q=True, v1=True)))
        cmds.optionVar(iv=(self.mergeUvs, cmds.checkBoxGrp(self.mergeUvs, q=True, v1=True)))
        cmds.optionVar(iv=(self.smoothingGroups, cmds.checkBoxGrp(self.smoothingGroups, q=True, v1=True)))
        cmds.optionVar(iv=(self.polyClean, cmds.checkBoxGrp(self.polyClean, q=True, v1=True)))
        cmds.optionVar(iv=("GNIE_vertexColor", cmds.checkBoxGrp(self.vertexColor, q=True, v1=True)))
        cmds.optionVar(iv=(self.materialsMode, cmds.radioButtonGrp(self.materialsMode, q=True, sl=True)))

        # Options visibility
        if filetype == 1:
            cmds.checkBoxGrp(self.axisConversion, e=True, vis=False)
            cmds.checkBoxGrp(self.mergeUvs, e=True, vis=True)
            cmds.checkBoxGrp(self.smoothingGroups, e=True, vis=True)
            cmds.checkBoxGrp(self.polyClean, e=True, vis=False)
            cmds.checkBoxGrp(self.vertexColor, e=True, vis=False)
        elif filetype == 2:
            cmds.checkBoxGrp(self.axisConversion, e=True, vis=False)
            cmds.checkBoxGrp(self.mergeUvs, e=True, vis=True)
            cmds.checkBoxGrp(self.smoothingGroups, e=True, vis=False)
            cmds.checkBoxGrp(self.polyClean, e=True, vis=True)
            cmds.checkBoxGrp(self.vertexColor, e=True, vis=True)
        elif filetype == 3:
            cmds.checkBoxGrp(self.axisConversion, e=True, vis=True)
            cmds.checkBoxGrp(self.mergeUvs, e=True, vis=False)
            cmds.checkBoxGrp(self.smoothingGroups, e=True, vis=False)
            cmds.checkBoxGrp(self.polyClean, e=True, vis=False)
            cmds.checkBoxGrp(self.vertexColor, e=True, vis=False)

        if sync:
            self.sync()

    # Setup window
    def windowSetup(self):
        cmds.menuItem(self.windowSizeMenuItem, e=True, cb=cmds.optionVar(q=self.saveWindowSize))
        cmds.radioButtonGrp(self.mode, e=True, sl=cmds.optionVar(q="GNIE_mode"))
        cmds.optionMenu(self.filetype, e=True, sl=cmds.optionVar(q="GNIE_filetype"))
        cmds.checkBoxGrp(self.axisConversion, e=True, v1=cmds.optionVar(q=self.axisConversion))
        cmds.checkBoxGrp(self.selectObject, e=True, v1=cmds.optionVar(q=self.selectObject))
        cmds.checkBoxGrp(self.mergeUvs, e=True, v1=cmds.optionVar(q=self.mergeUvs))
        cmds.checkBoxGrp(self.smoothingGroups, e=True, v1=cmds.optionVar(q=self.smoothingGroups))
        cmds.checkBoxGrp(self.polyClean, e=True, v1=cmds.optionVar(q=self.polyClean))
        cmds.checkBoxGrp(self.vertexColor, e=True, v1=cmds.optionVar(q="GNIE_vertexColor"))
        cmds.radioButtonGrp(self.materialsMode, e=True, sl=cmds.optionVar(q=self.materialsMode))
        self.saveSettings()

    def initializeWindow(self):
        cmds.showWindow(self.windowName)
        self.resizeWindow()
        cmds.setFocus(self.windowName)

    # Create window
    def createWindow(self):
        # If window already opened, set focus on it
        if cmds.window(self.windowName, ex=True):
            self.initializeWindow()
            return

        # Window
        cmds.window(self.windowName, t=self.windowTitle, mb=True, wh=self.windowSize)

        # Edit Menu
        cmds.menu(l="Edit")
        cmds.menuItem(l="Save Settings", c=partial(self.saveSettings), ecr=False)
        cmds.menuItem(l="Reset Settings", c=partial(self.resetSettings, True), ecr=False)
        cmds.menuItem(d=True)
        cmds.menuItem(self.windowSizeMenuItem, l="Save Window Size", c=partial(self.saveSettings), cb=False, ecr=False)
        cmds.setParent("..")

        # Help Menu
        cmds.menu(l="Help", helpMenu=True)
        cmds.menuItem(l="Help on " + self.windowTitle, i="help.png", c=partial(self.helpCmd), ecr=False)
        cmds.setParent("..")

        # Window Form (START)
        cmds.formLayout(self.pfx + "window_formLayout")

        # Tab Layout (START)
        cmds.tabLayout(self.pfx + "window_tabLayout", tv=False)
        cmds.formLayout(self.pfx + "scroll_formLayout")

        # Scroll Layout (START)
        cmds.scrollLayout(self.pfx + "settings_scrollLayout", cr=True)
        cmds.formLayout(self.pfx + "settings_formLayout")

        # Settings Frame (START)
        cmds.frameLayout(self.pfx + "settings_frameLayout", cll=True, l="Settings", li=5, bgs=True, mh=4, mw=0)

        # Settings Column (START)
        cmds.columnLayout(adj=1)

        # Mode
        cmds.radioButtonGrp(self.mode, nrb=2, l="Mode:  ", la2=("Single-File", "Multi-File"), cc=partial(self.saveSettings, True))

        # File type
        cmds.rowLayout(nc=2, cw=(1, 138), cat=(1, "right", 4), ct2=("left", "left"))
        cmds.text(l="File type:")
        cmds.optionMenu(self.filetype, w=124, cc=partial(self.saveSettings, True))
        cmds.menuItem(l="Maya ASCII")
        cmds.menuItem(l="OBJ")
        cmds.menuItem(l="FBX")
        cmds.setParent("..")

        # Axis conversion
        cmds.checkBoxGrp(self.axisConversion, l1="Axis Conversion", cat=(1, "left", 143), cc=partial(self.saveSettings))

        # Separation
        cmds.rowLayout(h=3)
        cmds.setParent("..")
        cmds.rowLayout(h=2, bgc=[0.266, 0.266, 0.266])
        cmds.setParent("..")
        cmds.rowLayout(h=3)
        cmds.setParent("..")

        # Options
        cmds.checkBoxGrp(self.selectObject, l1="Select Object", cat=(1, "left", 143), cc=partial(self.saveSettings))
        cmds.checkBoxGrp(self.mergeUvs, l1="Merge UVs", cat=(1, "left", 143), cc=partial(self.saveSettings))
        cmds.checkBoxGrp(self.smoothingGroups, l1="Soften/Harden Edges from Creases", cat=(1, "left", 143), cc=partial(self.saveSettings))
        cmds.checkBoxGrp(self.polyClean, l1="Remove Invalid Components", cat=(1, "left", 143), cc=partial(self.saveSettings))
        cmds.checkBoxGrp(self.vertexColor, l1="Vertex Color", cat=(1, "left", 143), cc=partial(self.saveSettings, True))
        cmds.radioButtonGrp(
            self.materialsMode,
            nrb=3,
            l="Materials:  ",
            la3=("Ignore", "Use existing materials", "Create new materials"),
            cw4=(140, 65, 142, 0),
            cc=partial(self.saveSettings, True),
        )

        # Settings Column (END)
        cmds.setParent("..")

        # Settings Frame (END)
        cmds.setParent("..")

        # Scroll Layout (END)
        cmds.setParent("..")
        cmds.setParent("..")

        # Tab Layout (END)
        cmds.setParent("..")
        cmds.setParent("..")

        # Buttons
        cmds.formLayout(self.pfx + "buttons_formLayout", nd=150)
        cmds.iconTextButton(self.pfx + "applyAndClose_button", st="textOnly", l=self.runLabel, c=partial(self.runCmd, closeWindow=True), fla=False, h=26, rpt=True)
        cmds.iconTextButton(self.pfx + "apply_button", st="textOnly", l="Apply", c=partial(self.runCmd, closeWindow=False), fla=False, h=26, rpt=True)
        cmds.iconTextButton(self.pfx + "close_button", st="textOnly", l="Close", c=partial(self.closeWindow), fla=False, h=26, rpt=True)
        cmds.setParent("..")

        # Window Form (END)
        cmds.setParent("..")

        # Window Form Layout
        cmds.formLayout(
            self.pfx + "window_formLayout",
            e=True,
            af=[
                (self.pfx + "window_tabLayout", "top", 0),
                (self.pfx + "window_tabLayout", "left", 0),
                (self.pfx + "window_tabLayout", "right", 0),
                (self.pfx + "window_tabLayout", "bottom", 36),
            ],
        )

        cmds.formLayout(
            self.pfx + "window_formLayout",
            e=True,
            ac=(self.pfx + "buttons_formLayout", "top", 5, self.pfx + "window_tabLayout"),
            af=[(self.pfx + "buttons_formLayout", "left", 5), (self.pfx + "buttons_formLayout", "right", 5)],
            an=(self.pfx + "buttons_formLayout", "bottom"),
        )

        # Scroll Form Layout
        cmds.formLayout(
            self.pfx + "scroll_formLayout",
            e=True,
            af=[
                (self.pfx + "settings_scrollLayout", "top", 2),
                (self.pfx + "settings_scrollLayout", "left", 2),
                (self.pfx + "settings_scrollLayout", "right", 2),
                (self.pfx + "settings_scrollLayout", "bottom", 2),
            ],
        )

        # Settings Form Layout
        cmds.formLayout(
            self.pfx + "settings_formLayout",
            e=True,
            af=[
                (self.pfx + "settings_frameLayout", "top", 0),
                (self.pfx + "settings_frameLayout", "left", 0),
                (self.pfx + "settings_frameLayout", "right", 0),
            ],
            an=(self.pfx + "settings_frameLayout", "bottom"),
        )

        # Buttons Form Layout
        cmds.formLayout(
            self.pfx + "buttons_formLayout",
            e=True,
            af=[(self.pfx + "applyAndClose_button", "top", 0), (self.pfx + "applyAndClose_button", "left", 0)],
            ap=(self.pfx + "applyAndClose_button", "right", 2, 50),
            an=(self.pfx + "applyAndClose_button", "bottom"),
        )

        cmds.formLayout(
            self.pfx + "buttons_formLayout",
            e=True,
            af=(self.pfx + "apply_button", "top", 0),
            ap=[(self.pfx + "apply_button", "left", 2, 50), (self.pfx + "apply_button", "right", 2, 100)],
            an=(self.pfx + "apply_button", "bottom"),
        )

        cmds.formLayout(
            self.pfx + "buttons_formLayout",
            e=True,
            af=[(self.pfx + "close_button", "top", 0), (self.pfx + "close_button", "right", 0)],
            ap=(self.pfx + "close_button", "left", 2, 100),
            an=(self.pfx + "close_button", "bottom"),
        )

        # Window Setup
        self.defaultSettings(reset=False)
        self.windowSetup()
        self.initializeWindow()