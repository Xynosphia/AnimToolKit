import math
import os
import sys
import builtins
import importlib
import functools
from functools import partial

import maya.cmds as cmds
import maya.OpenMayaUI as omui


# Project paths and imports

# Get the directory containing this script
script_root = os.path.dirname(os.path.abspath(__file__))

# Add project directory to sys.path if necessary
if script_root not in sys.path:
    sys.path.insert(0, script_root)
    print(f'Added to sys.path: {script_root}')
else:
    print('Already in sys.path')


# Import project utilities and data from utilities.py
from utilities import get_selected_cam, get_selected_geo, ui_file, get_scene_cam, get_scene_geo, get_memory, get_distance_to_active_camera


# Maya version and Qt imports
version = int(cmds.about(version=True)[:4])
print(f'Maya version: {version}')

if version >= 2025:
    from PySide6 import QtWidgets as QW
    from PySide6 import QtCore as QC
    from PySide6 import QtGui as QG
    from PySide6 import QtUiTools as QTU
    import shiboken6

    from shiboken6 import wrapInstance

    print('Using PySide6')

else:
    from PySide2 import QtWidgets as QW
    from PySide2 import QtCore as QC
    from PySide2 import QtGui as QG
    from PySide2 import QtUiTools as QTU
    import shiboken2

    from shiboken2 import wrapInstance

    print('Using PySide2')


# Get Maya main window
def maya_main_window():
    main_window_ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(main_window_ptr), QW.QWidget)


# Main UI class
class AnimToolKit():

    def __init__(self):

        # Create UI loader
        self.loader = QTU.QUiLoader()

        # Create QFile object
        self.ui_file = QC.QFile(ui_file)

        # Open UI file
        if not self.ui_file.open(QC.QIODevice.ReadOnly):
            print(
                f'Could not open UI file: '
                f'{self.ui_file.errorString()}'
            )

            return

        # Load UI and parent to Maya
        self.ui = self.loader.load(self.ui_file, maya_main_window())

        self.ui_file.close()

        # Check UI loaded successfully
        if self.ui is None:
            print('QUiLoader failed to load UI')
            return

        print('UI loaded successfully')

        # Set window properties
        self.ui.setWindowFlags(QC.Qt.Window)
        self.ui.setWindowTitle('AnimToolKit')

        # Connect buttons to class method and imported function from utilities.py

        # Selection comboboxes
        cam_list = get_scene_cam()
        sub_list = get_scene_geo()
        self.ui.Camera_List.addItems(cam_list)
        self.ui.Subject_List.addItems(sub_list)
        self.ui.Camera_List.activated.connect(self.current_camera)
        self.ui.Camera_List.activated.connect(self.viewport_camera)
        self.ui.Subject_List.activated.connect(self.current_subject)
        self.ui.refresh_button.clicked.connect(self.refresh_lists)

        # Focus Box
        self.ui.camfocus_button.clicked.connect(self.focus_on_selected_subject)

        #Distance Button (TEST)
        self.ui.pushButton_4.clicked.connect(self.distance_from_selected_subject)



        #viewport 
        # https://blog.lidia-martinez.com/embed-maya-native-ui-objects-in-pyside2-maya-2017
        #HELP ME!!!!!!
        user_cam = self.current_camera()
        # set the parent layout to the viewport window
        cmds.setParent("Viewport_Window")
        camViewport = cmds.paneLayout()
        # make a model panel
        modelPanel = cmds.modelPanel("embeddedModelPanel#", camera=user_cam, menuBarVisible=False)
        # find the pointer to the panel layout
        ptr = omui.MQtUtil.findControl(camViewport)
        # wrap the pointer to a QWidget, long changed to int
        self.viewport_widget = wrapInstance(int(ptr), QW.QWidget)
        # Use a Qt layout owned by the UI's viewport container
        self.ui.Viewport_Window.layout().addWidget(self.viewport_widget)
        

        # memoryPressur_bar
        current_memory, max_memory, free_memory = get_memory()
        self.ui.memory_bar.setValue(current_memory)
        self.ui.memory_bar.setMaximum(max_memory)

    # Class methods
    def current_camera(self):
        #for any camera selected by user in dropdown combobox, fallback to selected cam, 
        cam_name = self.ui.Camera_List.currentText()
        if cam_name == cam_name:
            print(f"Current camera from dropdown: {cam_name}")
            return cam_name
            
        else:
            cam_name = get_selected_cam()
            if cam_name:
                print(f"Current camera from selection: {cam_name}")
                return cam_name


    def current_subject(self):
        #for any subject selected by user in dropdown combobox, fall back to selected geo in scene,
        global sub_name
        sub_name = self.ui.Subject_List.currentText()
        if sub_name == sub_name:
            print(f"Current subject from dropdown: {sub_name}")
            return sub_name
        else:
            sub_name = get_selected_geo()
            print(f"Current subject from selection: {sub_name}")
            return sub_name

    def distance_from_selected_subject(self):
        # Get the current camera and subject
        # APPARENTLY MAYA IS SILLY AND DONT WANT ME TO WORK WITH THE "SHAPE" NODE BUT THEN THE LIST DOESNT EVEN FRICKING POPULATE WITHOUT SHORTNAME=TRUE OR LONG=FALSE WORKING 
        current_cam_name = self.current_camera()
        if not current_cam_name:
            print("No camera selected or available in the scene.")
        cam_name = current_cam_name.replace("Shape", "")
        current_sub_name = self.current_subject()
        if not current_sub_name:
            print("No subject selected or available in the scene.")
        sub_name = current_sub_name.replace("Shape", "")
        #get the world space position of the subject
        subj_pos = cmds.xform(sub_name, query=True, worldSpace=True, rotatePivot=True)
        #get the world space position of the camera
        cam_pos = cmds.xform(cam_name, query=True, worldSpace=True, rotatePivot=True)
        #calculate the distance between the camera and the subject
        global distance 
        distance = math.dist(cam_pos, subj_pos)
        print(f"Distance from camera '{cam_name}' to subject '{sub_name}': {distance}")
        return distance

    def focus_on_selected_subject(self):
        focal_distance = self.distance_from_selected_subject()
        cam_focus = self.current_camera()
        cmds.camera(cam_focus, edit=True, depthOfField=True, focusDistance=focal_distance)
        print(f"Camera '{cam_focus}' focus distance set to {focal_distance}")
        

    def memory_data(self):
        #update the memory bar
        global memoryData, max_memory, current_memory
        memoryData = get_memory()
        max_memory = memoryData[1]
        current_memory = memoryData[0]

    def viewport_camera(self):
        self.ui.Viewport_Window.layout().removeWidget(self.viewport_widget)
        #viewport 
        # https://blog.lidia-martinez.com/embed-maya-native-ui-objects-in-pyside2-maya-2017
        #HELP ME!!!!!!
        user_cam = self.current_camera()
        # set the parent layout to the viewport window
        cmds.setParent("Viewport_Window")
        camViewport = cmds.paneLayout()
        # make a model panel
        modelPanel = cmds.modelPanel("embeddedModelPanel#", camera=user_cam, menuBarVisible=False)
        # find the pointer to the panel layout
        ptr = omui.MQtUtil.findControl(camViewport)
        # wrap the pointer to a QWidget, long changed to int
        self.viewport_widget = wrapInstance(int(ptr), QW.QWidget)
        # Use a Qt layout owned by the UI's viewport container
        self.ui.Viewport_Window.layout().addWidget(self.viewport_widget)

    def refresh_lists(self):
        #refresh the camera and subject lists in the UI
        cam_list = get_scene_cam()
        sub_list = get_scene_geo()

        self.ui.Camera_List.clear()
        self.ui.Camera_List.addItems(cam_list)

        self.ui.Subject_List.clear()
        self.ui.Subject_List.addItems(sub_list)

        print("Camera and Subject lists refreshed.")

        #update the viewport camera if the current selection is no longer valid
        
        


        #update memory bar
        self.memory_data()
        self.ui.memory_bar.setValue(current_memory)
        self.ui.memory_bar.setMaximum(max_memory)







# Launch UI

# Close existing window instance
if hasattr(builtins, 'my_window'):

    try:
        builtins.my_window.ui.close()
        builtins.my_window.ui.deleteLater()

    except (AttributeError, RuntimeError):
        pass



# Create new instance
builtins.my_window = AnimToolKit()

# Check UI exists before displaying
if hasattr(builtins.my_window, 'ui'):

    builtins.my_window.ui.show()
    builtins.my_window.ui.raise_()
    builtins.my_window.ui.activateWindow()
    print('Window created and displayed')

else:
    print('Window could not be created')
     
        

