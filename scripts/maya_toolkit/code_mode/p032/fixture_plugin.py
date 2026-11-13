"""Original QA-only MPxNode. Loaded only in a disposable profile, never installed."""
import maya.api.OpenMaya as om


def maya_useNewAPI(): pass


class FixtureNode(om.MPxNode):
    TYPE_NAME = 'forgeP032FixtureData'
    TYPE_ID = om.MTypeId(0x0013F7A1)  # private disposable fixture, no deployment grant

    @staticmethod
    def creator(): return FixtureNode()

    @staticmethod
    def initialize():
        attr = om.MFnTypedAttribute()
        FixtureNode.payload = attr.create('payload', 'pld', om.MFnData.kStringArray)
        attr.storable = True
        FixtureNode.addAttribute(FixtureNode.payload)


def initializePlugin(obj):
    om.MFnPlugin(obj, 'FORGE isolated QA', '0.1', 'Any').registerNode(
        FixtureNode.TYPE_NAME, FixtureNode.TYPE_ID, FixtureNode.creator, FixtureNode.initialize)


def uninitializePlugin(obj):
    om.MFnPlugin(obj).deregisterNode(FixtureNode.TYPE_ID)
