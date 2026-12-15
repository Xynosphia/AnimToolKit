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
from utilities import get_selected_cam, get_selected_geo, ui_file, get_scene_cam, get_scene_geo, get_memory, current_frame_range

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
        self.ui.camfocus_button.clicked.connect(self.focus_on_selected_subject)

        #camera ctrl buttons
        self.ui.camdRange_radiobutton.clicked.connect(self.is_cam_range_bttn_checked)
        self.ui.camdThroughout_radiobutton.clicked.connect(self.is_cam_range_bttn_checked)
        self.ui.camoffsetStart_checkbox.stateChanged.connect(self.is_startOffset_checked)
        self.ui.camoffsetEnd_checkbox.stateChanged.connect(self.is_endOffset_checked)
        self.ui.do_button.clicked.connect(self.do_it_bttn)
        self.ui.undo_button.clicked.connect(self.undo_bttn)
        self.ui.bake_pushButton.clicked.connect(self.bake_sim)

        # These qTextEdits are disabled by default, and will be enabled when the required buttons are pressed. This is to prevent user from entering values when not needed.
        self.ui.frameStart_textEdit.setEnabled(False)
        self.ui.frameEnd_textEdit.setEnabled(False)
        self.ui.camoffsetStart_doubleSpinBox.setEnabled(False)
        self.ui.camoffsetEnd_doubleSpinBox_.setEnabled(False)
        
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

        ## PAGE 2
        #Space switching buttons
        self.ui.CreateLocator_pushButton.clicked.connect(self.create_spaceSwitching_locators)
        self.ui.LocatorName_textEdit.textChanged.connect(self.ctrl_name)
        self.ui.Loc_Con_pushButton.clicked.connect(self.bake_back_to_control)
        

        # memoryPressur_bar
        current_memory, max_memory, free_memory = get_memory()
        self.ui.memory_bar.setValue(current_memory)
        self.ui.memory_bar.setMaximum(max_memory)


    # Class methods
    def current_camera(self):
        #for any camera selected by user in dropdown combobox, fallback to selected cam, 
        global cam_name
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
         #update memory bar
        self.memory_data()
        self.ui.memory_bar.setValue(current_memory)
        self.ui.memory_bar.setMaximum(max_memory)

    def create_subj_locator(self):
        # create a locator at the selected subject's position
        current_sub = sub_name.replace("Shape", "")
        global sub_locator, sloc_name
        sub_locator = cmds.spaceLocator(name=f'{current_sub}_locator')
        subj_pos = cmds.xform(current_sub, query=True, worldSpace=True, rotatePivot=True)
        cmds.xform(f'{current_sub}_locator', translation=subj_pos, worldSpace=True)
        # constraint the locator to the subject without mainting offset
        cmds.parentConstraint(current_sub, sub_locator, maintainOffset=False)
        sloc_name = cmds.listRelatives(sub_locator, children=True, type='parentConstraint')
        print(f"Locator created at the position of subject '{current_sub}'")
        return sub_locator, sloc_name

    def create_cam_locator(self):
        #create a locator at the selected camera's position
        current_cam = cam_name.replace("Shape", "")
        global cam_locator, cam_locator_child, cam_loc_name
        cam_locator = cmds.spaceLocator(name=f'{current_cam}_Locator')
        cam_locator_child = cmds.spaceLocator(name=f'{cam_locator}_Child')
        cmds.matchTransform(cam_locator_child, current_cam)
        cmds.parent(cam_locator_child, cam_locator)
        cam_loc_name = cmds.listRelatives(cam_locator, children=True, type='parentConstraint')
        return cam_locator, cam_locator_child, cam_loc_name
       
    def cam_aim_control(self):
        # change the camera control to "camera and aim" for the selected camera
        # get the selected camera and subject locators
        cam = cam_name.replace("Shape", "")
        # make aim vector 10 units in front of the camera
        global aim_loc, aim_loc_name
        aim_loc = cmds.spaceLocator(name=f'{cam}_Aim_Locator') 
        cam_pos = cmds.xform(cam, query=True, worldSpace=True, rotatePivot=True)
        cmds.xform(aim_loc, translation=[cam_pos[0], cam_pos[1], cam_pos[2] - 10], worldSpace=True)
        # Create an aim constraint from the camera to the locator
        cmds.aimConstraint(aim_loc, cam, aimVector=(0, 0, -1), upVector=(0, 1, 0), worldUpType="scene")
        aim_loc_name = f'{cam}_Aim_Locator'
        return aim_loc, aim_loc_name
    
    def find_constraint_of_aim_vector(self):
        aim_vector_name = aim_loc
        global constraint_name
        constraint_name = cmds.listRelatives(aim_vector_name, children=True, type='aimConstraint')
        return constraint_name

    def cam_follow_subj_aim(self):
        # parent the aim vector to the subject locator so that the camera follows the subject
        subj_loc = sub_locator
        aim_vector = aim_loc
        if self.ui.camdThroughout_radiobutton.isChecked() == True:
            constraint = cmds.pointConstraint(subj_loc, aim_vector, maintainOffset=False)
            print(f"Aim vector '{aim_vector}' parented to subject locator '{subj_loc}' for camera follow through rotation.")
        if self.ui.camdRange_radiobutton.isChecked() == True:
            # get the start and end frames from the text edits
            start_frame = int(self.ui.frameStart_textEdit.toPlainText())
            end_frame = int(self.ui.frameEnd_textEdit.toPlainText())
            constraint = cmds.pointConstraint(subj_loc, aim_vector, maintainOffset=False)
            conAttr = cmds.listAttr(constraint[0], k=True, ud=True)
            # set keyframes for the constraint at the specified frames
            cmds.setKeyframe(constraint, time=0, attribute=f"{conAttr[0]}", value=0)
            cmds.setKeyframe(constraint, time=start_frame, attribute=f"{conAttr[0]}", value=1)
            cmds.setKeyframe(constraint, time=end_frame, attribute=f"{conAttr[0]}", value=1)
            cmds.setKeyframe(constraint, time=int(end_frame)+1, attribute=f"{conAttr[0]}", value=0)
            print(f"Aim vector '{aim_vector}' aimed at subject locator '{subj_loc}' from frame {start_frame} to {end_frame}.")
            if self.ui.camoffsetStart_checkbox.isChecked() == True:
                cmds.setKeyframe(constraint, time=sf, attribute=f"{conAttr[0]}", value=1)
                cmds.setKeyframe(constraint, time=start_offset_frame, attribute=f"{conAttr[0]}", value=0)
                print(f"Start offset is enabled, aim vector '{aim_vector}' will be aimed at subject locator '{subj_loc}' at frame {start_offset_frame}.")
            else:
                cmds.setKeyframe(constraint, time=int(start_frame)-1, attribute=f"{conAttr[0]}", value=0)
        
       
        else:
            print(f"Aim vector '{aim_vector}' aimed at subject locator '{subj_loc}' for camera follow through rotation.")

    def cam_follow_subj_track(self):
        # parent the camera to the subject locator so that the camera follows the subject
        cam = cam_name.replace("Shape", "")
        subj_loc = sub_locator
        cam_loc = cam_locator
        cam_loc_child = cam_locator_child
        aim_vector = aim_loc
        if self.ui.camdThroughout_radiobutton.isChecked() == True:
            cam_loc_constraint = cmds.pointConstraint(subj_loc, cam_loc, maintainOffset=False)
            cam_constraint = cmds.pointConstraint(cam_loc_child, cam, maintainOffset=False)
            aim_constraint = cmds.pointConstraint(subj_loc, aim_vector, maintainOffset=False)
        if self.ui.camdRange_radiobutton.isChecked() == True:
            # get the start and end frames from the text edits
            start_frame = int(self.ui.frameStart_textEdit.toPlainText())
            end_frame = int(self.ui.frameEnd_textEdit.toPlainText())
            # create parent constraints for the camera and aim vector
            cam_loc_constraint = cmds.pointConstraint(subj_loc, cam_loc, maintainOffset=False)
            clConstraint_name = cmds.listRelatives(cam_loc, children=True, type='pointConstraint')
            clConstraint_attr = cmds.listAttr(clConstraint_name[0], k=True, ud = True)
            cam_constraint = cmds.pointConstraint(cam_loc_child, cam, maintainOffset=False)
            cConstraint_name = cmds.listRelatives(cam, children=True, type='pointConstraint')
            cConstraint_attr = cmds.listAttr(cConstraint_name[0], k=True, ud = True)
            aim_constraint = cmds.pointConstraint(subj_loc, aim_vector, maintainOffset=False)
            aConstraint_name = cmds.listRelatives(aim_vector, children=True, type='pointConstraint')
            aConstraint_attr = cmds.listAttr(aConstraint_name[0], k=True, ud = True)
            # set keyframes for the constraints at the specified frames            
            cmds.setKeyframe(cam_loc_constraint, time=start_frame, attribute=f"{clConstraint_attr[0]}", value=1)
            cmds.setKeyframe(cam_loc_constraint, time=end_frame, attribute=f"{clConstraint_attr[0]}", value=1)
            cmds.setKeyframe(cam_loc_constraint, time=int(end_frame)+1, attribute=f"{clConstraint_attr[0]}", value=0)            
            cmds.setKeyframe(cam_constraint, time=start_frame, attribute=f"{cConstraint_attr[0]}", value=1)
            cmds.setKeyframe(cam_constraint, time=end_frame, attribute=f"{cConstraint_attr[0]}", value=1)
            cmds.setKeyframe(cam_constraint, time=int(end_frame)+1, attribute=f"{cConstraint_attr[0]}", value=0)
            cmds.setKeyframe(aim_constraint, time=start_frame, attribute=f"{aConstraint_attr[0]}", value=1)
            cmds.setKeyframe(aim_constraint, time=end_frame, attribute=f"{aConstraint_attr[0]}", value=1)
            cmds.setKeyframe(aim_constraint, time=int(end_frame)+1, attribute=f"{aConstraint_attr[0]}", value=0)
            print(f"Camera '{cam_locator}' and aim vector '{aim_vector}' will be aimed at subject locator '{subj_loc}' from frame {start_frame} to {end_frame}.")
            if self.ui.camoffsetStart_checkbox.isChecked() == True:
                cmds.setKeyframe(cam_loc_constraint, time=sf, attribute=f"{clConstraint_attr[0]}", value=1)
                cmds.setKeyframe(cam_loc_constraint, time=start_offset_frame, attribute=f"{clConstraint_attr[0]}", value=0)
                cmds.setKeyframe(cam_constraint, time=sf, attribute=f"{cConstraint_attr[0]}", value=1)
                cmds.setKeyframe(cam_constraint, time=start_offset_frame, attribute=f"{cConstraint_attr[0]}", value=0)
                cmds.setKeyframe(aim_constraint, time=sf, attribute=f"{aConstraint_attr[0]}", value=1)
                cmds.setKeyframe(aim_constraint, time=start_offset_frame, attribute=f"{aConstraint_attr[0]}", value=0)
            else:
                cmds.setKeyframe(cam_loc_constraint, time=int(start_frame)-1, attribute=f"{clConstraint_attr[0]}", value=0)
                cmds.setKeyframe(cam_constraint, time=int(start_frame)-1, attribute=f"{cConstraint_attr[0]}", value=0)
                cmds.setKeyframe(aim_constraint, time=int(start_frame)-1, attribute=f"{aConstraint_attr[0]}", value=0)
                print(f"Camera '{cam_locator}' parented to subject locator '{subj_loc}' for camera tracking.")

    def cam_follow_subj_translate(self):
        # parent the camera to the subject locator so that the camera follows the subject
        cam = cam_name.replace("Shape", "")
        subj_loc = sub_locator
        cam_loc = cam_locator
        cam_loc_child = cam_locator_child
        if self.ui.camdThroughout_radiobutton.isChecked() == True:
            cam_loc_constraint = cmds.pointConstraint(subj_loc, cam_loc, maintainOffset=False)
            cam_constraint = cmds.pointConstraint(cam_loc_child, cam, maintainOffset=False)
        if self.ui.camdRange_radiobutton.isChecked() == True:
            # get the start and end frames from the text edits
            start_frame = int(self.ui.frameStart_textEdit.toPlainText())
            end_frame = int(self.ui.frameEnd_textEdit.toPlainText())
            # create parent constraints for the camera and aim vector
            cam_loc_constraint = cmds.pointConstraint(subj_loc, cam_loc, maintainOffset=False)
            clConstraint_name = cmds.listRelatives(cam_loc, children=True, type='pointConstraint')
            clConstraint_attr = cmds.listAttr(clConstraint_name[0], k=True, ud = True)
            cam_constraint = cmds.pointConstraint(cam_loc_child, cam, maintainOffset=False)
            cConstraint_name = cmds.listRelatives(cam, children=True, type='pointConstraint')
            cConstraint_attr = cmds.listAttr(cConstraint_name[0], k=True, ud = True)
            aim_constraint = cmds.pointConstraint(subj_loc, aim_vector, maintainOffset=False)
            aConstraint_name = cmds.listRelatives(aim_vector, children=True, type='pointConstraint')
            aConstraint_attr = cmds.listAttr(aConstraint_name[0], k=True, ud = True)
            # set keyframes for the constraints at the specified frames
            cmds.setKeyframe(cam_loc_constraint, time=start_frame, attribute=f"{clConstraint_attr[0]}", value=1)
            cmds.setKeyframe(cam_loc_constraint, time=end_frame, attribute=f"{clConstraint_attr [0]}", value=1)
            cmds.setKeyframe(cam_loc_constraint, time=int(end_frame)+1, attribute=f"{clConstraint_attr[0]}", value=0)
            cmds.setKeyframe(cam_constraint, time=start_frame, attribute=f"{cConstraint_attr[0]}", value=1)
            cmds.setKeyframe(cam_constraint, time=end_frame, attribute=f"{cConstraint_attr[ 0]}", value=1)
            cmds.setKeyframe(cam_constraint, time=int(end_frame)+1, attribute=f"{cConstraint_attr[0]}", value=0)
            if self.ui.camoffsetStart_checkbox.isChecked() == True:
                cmds.setKeyframe(cam_loc_constraint, time=sf, attribute=f"{clConstraint_attr[0]}", value=1)
                cmds.setKeyframe(cam_loc_constraint, time=start_offset_frame, attribute=f"{clConstraint_attr[0]}", value=0)
                cmds.setKeyframe(cam_constraint, time=sf, attribute=f"{cConstraint_attr[0]}", value=1)
                cmds.setKeyframe(cam_constraint, time=start_offset_frame, attribute=f"{cConstraint_attr[0]}", value=0)
            print(f"Camera '{cam_locator}' will be aimed at subject locator '{subj_loc}' from frame {start_frame} to {end_frame}.")

    def cam_move_rotate_bttn(self):
        self.create_subj_locator()
        self.create_cam_locator()
        self.cam_aim_control()
        self.cam_follow_subj_aim()

    def cam_move_translate_bttn(self):
        self.create_subj_locator()
        self.create_cam_locator()
        self.cam_follow_subj_translate()

    def cam_track_bttn(self):
        # run the functions in order to create the camera follow setup
        self.create_subj_locator()
        self.create_cam_locator()
        self.cam_aim_control()
        self.cam_follow_subj_track()

    def cam_follow_offset(self):
        # check if spinbox is enabled or has value, then get the value 
        if self.ui.camoffsetStart_doubleSpinBox.isEnabled() == True:
            start_offset_value = self.ui.camoffsetStart_doubleSpinBox.value()
            if start_offset_value != 0:
                print(f"Start offset is enabled and has a value of {start_offset_value}") 
                # get the current frame range
                frame_range = current_frame_range()
                global sf
                sf = int(self.ui.frameStart_textEdit.toPlainText())
                ef = frame_range[1]
                global start_offset_frame
                start_offset_frame = int(sf)-int(start_offset_value)
                print(f"Start offset is {start_offset_frame} frames after the start frame of {sf}")
                return start_offset_frame, sf
            elif start_offset_value == 0:
                print("Start offset is enabled and has a value of 0")
            return start_offset_value
        else:
            print("Start offset is not enabled")
   

    def is_cam_range_bttn_checked(self):
        # Check if the "Camera Movement Duration Specific Range" radio button is checked
        global bttn_status
        bttn_status = self.ui.camdRange_radiobutton.isChecked()
        if bttn_status == True:
            self.ui.frameEnd_textEdit.setEnabled(True)
            self.ui.frameStart_textEdit.setEnabled(True)
            print("Camera Movement Duration Specific Range radio button is checked.")
            return True
        else:
            self.ui.frameEnd_textEdit.setEnabled(False)
            self.ui.frameStart_textEdit.setEnabled(False)
            print("Camera Movement Duration Specific Range radio button is not checked.")
            return False

    def is_startOffset_checked(self):
        if self.ui.camoffsetStart_checkbox.isChecked():
            self.ui.camoffsetStart_doubleSpinBox.setEnabled(True)
        else:
            self.ui.camoffsetStart_doubleSpinBox.setEnabled(False)

    def is_endOffset_checked(self):
        if self.ui.camoffsetEnd_checkbox.isChecked():
            self.ui.camoffsetEnd_doubleSpinBox_.setEnabled(True)
        else:
            self.ui.camoffsetEnd_doubleSpinBox_.setEnabled(False)



    def do_it_bttn(self):
        # run the functions in order to create the camera follow setup

        cmds.undoInfo(openChunk=True, chunkName="Do It")
        try:
            self.cam_follow_offset()
            if self.ui.rotateCamera_Button.isChecked():
                self.cam_move_rotate_bttn()
            if self.ui.trackCamera_Button.isChecked():
                self.cam_track_bttn()
            if self.ui.translateCamera_Button.isChecked():
                self.cam_move_translate_bttn()
        finally:
            cmds.undoInfo(closeChunk=True)

        print("Camera follow setup complete.")
        

    def undo_bttn(self):
        # undo everything under the "do it" button, including the creation of locators and constraints  

        if cmds.undoInfo(query=True, undoName=True) != "Do It":
            print("The last Maya action is not the Do It setup; nothing was undone.")
            return

        cmds.undo()
        print("Camera follow setup undone.")

    def bake_sim(self):
        # bake the camera animation to keyframes
        cam = cam_name.replace("Shape", "")
        start_frame, end_frame = current_frame_range()
        if self.is_smart_bake_checked():
            cmds.bakeResults(cam, time=(start_frame, end_frame), simulation=True, smart=True)
        else:
            cmds.bakeResults(cam, time=(start_frame, end_frame), simulation=True)
        print(f"Camera '{cam}' animation baked to keyframes from frame {start_frame} to {end_frame}.")

    def is_smart_bake_checked(self):
        if self.ui.smartBake_checkbox.isChecked():
            print("Smart Bake is enabled.")
            return True
        else:
            print("Smart Bake is not enabled.")
            return False

    def ctrl_name(self):
        global ctrl_name
        ctrl_name = self.ui.LocatorName_textEdit.toPlainText()
        return ctrl_name

    def create_spaceSwitching_locators(self):
        # create locators for space switching
        current_ctrl = cmds.ls(selection=True)
        parent_locator = cmds.spaceLocator(name= f'{ctrl_name}_Parent')
        child_locator = cmds.spaceLocator(name= f'{ctrl_name}_Child')
        start_frame, end_frame = current_frame_range()
        cmds.parent(child_locator, parent_locator)
        cmds.matchTransform(parent_locator, current_ctrl[0])
        cmds.pointConstraint(current_ctrl[0], parent_locator, maintainOffset=False)
        cmds.orientConstraint(current_ctrl[0], child_locator, maintainOffset=False)
        cmds.bakeResults(child_locator, time=(start_frame, end_frame), simulation=True, smart=True)
        child_locator_constraint_name = cmds.listRelatives(child_locator, children=True, type='orientConstraint')
        cmds.delete(f'{child_locator_constraint_name[0]}')
        cmds.orientConstraint(child_locator, current_ctrl[0], maintainOffset=False)
        print(f"Space switching locators created for control '{current_ctrl[0]}'.")

    def bake_back_to_control(self):
        # bake the animation back to the control after space switching
        current_ctrl = cmds.ls(selection=True)
        start_frame, end_frame = current_frame_range()
        cmds.bakeResults(current_ctrl[0], time=(start_frame, end_frame), simulation=True, smart=True)
        print(f"Animation baked back to control '{current_ctrl[0]}' from frame {start_frame} to {end_frame}.")

        
        
        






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
     
        

