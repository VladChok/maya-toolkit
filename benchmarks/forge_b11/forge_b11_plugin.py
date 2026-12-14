"""Maya plug-in with one undoable command. It takes no plan of its own, only a transaction prepared by the host."""
import maya.api.OpenMaya as om
from forge_b11 import transaction


def maya_useNewAPI():
    pass


class AssemblyCommand(om.MPxCommand):
    def __init__(self):
        super().__init__()
        self.work = transaction.take()

    def doIt(self, args):
        if self.work is not None:
            self.work.do()

    def isUndoable(self):
        # Maya asks after doIt and keeps the instance only for True. A reversed or empty call leaves no entry.
        return self.work is not None and self.work.retain()

    def undoIt(self):
        self.work.undo()

    def redoIt(self):
        self.work.redo()


def initializePlugin(obj):
    om.MFnPlugin(obj, 'FORGE isolated QA', '0.1', 'Any').registerCommand(transaction.COMMAND, AssemblyCommand)


def uninitializePlugin(obj):
    om.MFnPlugin(obj).deregisterCommand(transaction.COMMAND)
