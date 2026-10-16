"""Joint names (and drawing bones) of every skeleton format the readers return.

The index of a name in its list = the joint's position in Recording.joints[:, j, :].
Phase 2 (MAP) converts all of them to our common 13-joint skeleton.
"""

# Microsoft Kinect v2 (IntelliRehabDS, KIMORE, KERAAL kinect files)
KINECT_V2_25 = [
    "SpineBase", "SpineMid", "Neck", "Head",
    "ShoulderLeft", "ElbowLeft", "WristLeft", "HandLeft",
    "ShoulderRight", "ElbowRight", "WristRight", "HandRight",
    "HipLeft", "KneeLeft", "AnkleLeft", "FootLeft",
    "HipRight", "KneeRight", "AnkleRight", "FootRight",
    "SpineShoulder", "HandTipLeft", "ThumbLeft", "HandTipRight", "ThumbRight",
]

# UI-PRMD Kinect (recorded with Brekel Pro Body; order from the authors' Animation.m).
# "UpperArm" = shoulder joint, "Forearm" = elbow, "Hand" = wrist,
# "UpperLeg" = hip, "LowerLeg" = knee, "Foot" = ankle.
UIPRMD_KINECT_22 = [
    "Waist", "Spine", "Chest", "Neck", "Head", "HeadTip",
    "LeftCollar", "LeftUpperArm", "LeftForearm", "LeftHand",
    "RightCollar", "RightUpperArm", "RightForearm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftLegToes",
    "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightLegToes",
]

# Azure Kinect, the 21-joint subset used by ExeCheck (processing_scripts/joints21_handfoot.txt)
AZURE_21 = [
    "PELVIS", "SPINE_NAVEL", "SPINE_CHEST", "NECK",
    "SHOULDER_LEFT", "ELBOW_LEFT", "WRIST_LEFT",
    "SHOULDER_RIGHT", "ELBOW_RIGHT", "WRIST_RIGHT",
    "HIP_LEFT", "KNEE_LEFT", "ANKLE_LEFT",
    "HIP_RIGHT", "KNEE_RIGHT", "ANKLE_RIGHT",
    "NOSE", "HAND_LEFT", "HAND_RIGHT", "FOOT_LEFT", "FOOT_RIGHT",
]

# MediaPipe Pose / BlazePose (our app, KERAAL blazepose files, MobiPhysio, QEVD)
MEDIAPIPE_33 = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer",
    "right_eye_inner", "right_eye", "right_eye_outer", "left_ear", "right_ear",
    "mouth_left", "mouth_right", "left_shoulder", "right_shoulder",
    "left_elbow", "right_elbow", "left_wrist", "right_wrist",
    "left_pinky", "right_pinky", "left_index", "right_index", "left_thumb", "right_thumb",
    "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
    "left_heel", "right_heel", "left_foot_index", "right_foot_index",
]

# OUR COMMON SKELETON (phase 2): the 13 points every dataset has, in MediaPipe order
# (MediaPipe index 0, 11-16, 23-28), so the app can take them straight from MediaPipe.
COMMON_13 = [
    "head", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle",
]

# Which source joint becomes each common joint (same order as COMMON_13).
# Note the different names for the same point: UI-PRMD "LeftUpperArm" = shoulder joint,
# "LeftForearm" = elbow, "LeftHand" = wrist, "LeftUpperLeg" = hip, "LeftLowerLeg" = knee, "LeftFoot" = ankle.
# "head" is the nose (MediaPipe, Azure) or the head centre (Kinect): about 10 cm apart, so use
# head-based measures as CHANGES from the person's own start, not as absolute values.
TO_COMMON_13 = {
    "mediapipe_33": ["nose", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
                     "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
                     "left_ankle", "right_ankle"],
    "kinect_v2_25": ["Head", "ShoulderLeft", "ShoulderRight", "ElbowLeft", "ElbowRight",
                     "WristLeft", "WristRight", "HipLeft", "HipRight", "KneeLeft", "KneeRight",
                     "AnkleLeft", "AnkleRight"],
    "azure_21": ["NOSE", "SHOULDER_LEFT", "SHOULDER_RIGHT", "ELBOW_LEFT", "ELBOW_RIGHT",
                 "WRIST_LEFT", "WRIST_RIGHT", "HIP_LEFT", "HIP_RIGHT", "KNEE_LEFT", "KNEE_RIGHT",
                 "ANKLE_LEFT", "ANKLE_RIGHT"],
    "uiprmd_kinect_22": ["Head", "LeftUpperArm", "RightUpperArm", "LeftForearm", "RightForearm",
                         "LeftHand", "RightHand", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg",
                         "RightLowerLeg", "LeftFoot", "RightFoot"],
}

SKELETONS = {
    "common_13": COMMON_13,
    "kinect_v2_25": KINECT_V2_25,
    "uiprmd_kinect_22": UIPRMD_KINECT_22,
    "azure_21": AZURE_21,
    "mediapipe_33": MEDIAPIPE_33,
}


def _sym(pairs):
    """Bones given once for the left side are repeated for the right side."""
    out = []
    for a, b in pairs:
        out.append((a, b))
        if "right" in (a + b).lower():          # already joins left and right (e.g. the shoulder line)
            continue
        for left, right in (("Left", "Right"), ("left", "right"), ("LEFT", "RIGHT")):
            if left in a or left in b:
                out.append((a.replace(left, right), b.replace(left, right)))
                break
    return out


# Bones, used only for drawing check pictures
BONES = {
    "common_13": _sym([
        ("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("head", "left_shoulder"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("left_shoulder", "left_hip"),
        ("left_hip", "left_knee"), ("left_knee", "left_ankle"),
    ]),
    "kinect_v2_25": _sym([
        ("SpineBase", "SpineMid"), ("SpineMid", "SpineShoulder"), ("SpineShoulder", "Neck"), ("Neck", "Head"),
        ("SpineShoulder", "ShoulderLeft"), ("ShoulderLeft", "ElbowLeft"), ("ElbowLeft", "WristLeft"),
        ("WristLeft", "HandLeft"), ("SpineBase", "HipLeft"), ("HipLeft", "KneeLeft"),
        ("KneeLeft", "AnkleLeft"), ("AnkleLeft", "FootLeft"),
    ]),
    "uiprmd_kinect_22": _sym([
        ("Waist", "Spine"), ("Spine", "Chest"), ("Chest", "Neck"), ("Neck", "Head"), ("Head", "HeadTip"),
        ("Chest", "LeftCollar"), ("LeftCollar", "LeftUpperArm"), ("LeftUpperArm", "LeftForearm"),
        ("LeftForearm", "LeftHand"), ("Waist", "LeftUpperLeg"), ("LeftUpperLeg", "LeftLowerLeg"),
        ("LeftLowerLeg", "LeftFoot"), ("LeftFoot", "LeftLegToes"),
    ]),
    "azure_21": _sym([
        ("PELVIS", "SPINE_NAVEL"), ("SPINE_NAVEL", "SPINE_CHEST"), ("SPINE_CHEST", "NECK"), ("NECK", "NOSE"),
        ("SPINE_CHEST", "SHOULDER_LEFT"), ("SHOULDER_LEFT", "ELBOW_LEFT"), ("ELBOW_LEFT", "WRIST_LEFT"),
        ("WRIST_LEFT", "HAND_LEFT"), ("PELVIS", "HIP_LEFT"), ("HIP_LEFT", "KNEE_LEFT"),
        ("KNEE_LEFT", "ANKLE_LEFT"), ("ANKLE_LEFT", "FOOT_LEFT"),
    ]),
    "mediapipe_33": _sym([
        ("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("nose", "left_ear"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("left_shoulder", "left_hip"),
        ("left_hip", "left_knee"), ("left_knee", "left_ankle"), ("left_ankle", "left_foot_index"),
    ]),
}
