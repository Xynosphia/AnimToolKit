import os
import sys
import re

import maya.cmds as cmds
from collections import defaultdict
import math

# Directory containing utilities.py
script_root = os.path.dirname(os.path.abspath(__file__))

# UI file path
ui_file = os.path.join(script_root, 'ui', 'AnimToolKit.ui')


# dictionary

cam_dict = {'CAM_SHAPE': [],
            'SUBJECT': [],
            'SELECTED': [],
            }

# utility functions and other functions 

def get_scene_cam():
    # for choosing camera
    cameras = cmds.ls(type='camera', long=False, objectsOnly=True, shortNames=True)
    exclude = ["frontShape","perspShape","sideShape","topShape","bottomShape","leftShape","backShape"]
    user_cam = list(set(cameras) - set(exclude))
    return user_cam

def get_selected_cam():
    # selected cam
    return cmds.ls(selection=True, type='camera', long=False, objectsOnly=True, shortNames=True)

def get_scene_geo():
    # for choosing cubject
    geo = cmds.ls(geometry=True, long=False, objectsOnly=True, shortNames=True)
    return geo

def get_selected_geo():
    # for choosing selected subject
    selgeo = cmds.ls(selection=True, long=False, geometry=True, objectsOnly=True, shortNames=True)
    return selgeo

def get_memory():
    # for memory pressure bar at the bottom
    totalMemory = cmds.memory(physicalMemory=True, gigaByte=True)
    freeMemory = cmds.memory(freeMemory=True, gigaByte=True)
    usedMemory = totalMemory - freeMemory
    return usedMemory, totalMemory, freeMemory 
    #can i use it less frequently to reduce performance impact? maybe every 10 mins or when a button is pressed?


def create_locator():
    locator = cmds.spaceLocator(name='Locator', radius=1.0)
    return locator

def locator_to_subject():
    locator = create_locator
    subject = get_selected_geo
    # MATCH XFROM
    xform = cmds.matchTransform('locator','subject')
    return xform

def current_frame_range():
    global start_frame, end_frame
    start_frame = cmds.playbackOptions(q=True, min=True)
    end_frame = cmds.playbackOptions(q=True, max=True)
    return start_frame, end_frame













    












   




