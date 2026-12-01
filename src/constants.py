import os

TITLE_ID = "PCSG00786"
MDF_KEY = "a23e898ef1032"
MDF_KEY_LEN = 131

SCENARIO_BODY_FILENAME = "scenario_body.bin"
SCENARIO_INFOPSB_FILENAME = "scenario_info.psb.m"
PATCH_BODY_FILENAME = "patch_body.bin"
PATCH_INFOPSB_FILENAME = "patch_info.psb.m"
SCRIPT_BODY_FILENAME = "script_body.bin"
SCRIPT_INFOPSB_FILENAME = "script_info.psb.m"
MOTION_BODY_FILENAME = "motion_body.bin"
MOTION_INFOPSB_FILENAME = "motion_info.psb.m"
MOTION_MAIN_FILENAME = "main.psb.m"
SCENALIST_FILENAME = "scenelist.scn.m.json"
SPEAKERS_FILENAME = "speakers.json"

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_DIR = os.path.join(ROOT_DIR, "workspace")
TOOLS_DIR = os.path.join(WORKSPACE_DIR, "tools")
CACHE_DIR = os.path.join(WORKSPACE_DIR, "cache")
RAW_DIR = os.path.join(WORKSPACE_DIR, "raw")
OUT_EXTRACTED_DIR = os.path.join(WORKSPACE_DIR, "extracted")
SCENARIO_EXTRACTED_DIR = os.path.join(OUT_EXTRACTED_DIR, "scenario")
MOTION_EXTRACTED_DIR = os.path.join(OUT_EXTRACTED_DIR, "motion")
MOTION_TEMPLATES_DIR = os.path.join(WORKSPACE_DIR, "motion_templates")
BUILD_DIR = os.path.join(WORKSPACE_DIR, "build")

PATCHES_DIR = os.path.join(ROOT_DIR, "patches")
BADGES_DIR = os.path.join(ROOT_DIR, "badges")
PROGRESS_FILE = os.path.join(ROOT_DIR, "progress.json")

SCENARIO_BODY_PATH = os.path.join(WORKSPACE_DIR, SCENARIO_BODY_FILENAME)
SCENARIO_INFOPSB_PATH = os.path.join(WORKSPACE_DIR, SCENARIO_INFOPSB_FILENAME)
SCRIPT_BODY_PATH = os.path.join(WORKSPACE_DIR, SCRIPT_BODY_FILENAME)
SCRIPT_INFOPSB_PATH = os.path.join(WORKSPACE_DIR, SCRIPT_INFOPSB_FILENAME)
MOTION_BODY_PATH = os.path.join(WORKSPACE_DIR, MOTION_BODY_FILENAME)
MOTION_INFOPSB_PATH = os.path.join(WORKSPACE_DIR, MOTION_INFOPSB_FILENAME)
MOTION_DIR = os.path.join(WORKSPACE_DIR, "motion")
MOTION_MAIN_PATH = os.path.join(MOTION_DIR, MOTION_MAIN_FILENAME)
INFOPSB_JSON_PATH = os.path.join(OUT_EXTRACTED_DIR, f"{SCENARIO_INFOPSB_FILENAME}.json")

SUPPORTED_LANGUAGES = {
    "en": "English",
    "id": "Bahasa Indonesia",
}

STATUS_UNTRANSLATED = "untranslated"
STATUS_MACHINE_TRANSLATED = "machine_translated"
STATUS_PROOFREAD = "proofread"
VALID_STATUSES = {STATUS_UNTRANSLATED, STATUS_MACHINE_TRANSLATED, STATUS_PROOFREAD}

FREEMOTE_DOWNLOAD_URL = {
    "linux": {
        "file_name": "FreeMote-Linux-x64.zip",
        "download_url": "https://github.com/crazydw4rf/FreeMote/releases/latest/download/FreeMote-Linux-x64.zip",
    },
    "windows": {
        "file_name": "FreeMote-Windows.zip",
        "download_url": "https://github.com/crazydw4rf/FreeMote/releases/latest/download/FreeMote-Windows.zip",
    },
}

R2_PUBLIC_BASE_URL = "https://pub-beaf40f3da71480396bd470780ca5129.r2.dev"

GAME_SCENARIO_FILE_URL = {
    SCENARIO_BODY_FILENAME: f"{R2_PUBLIC_BASE_URL}/scenario_body.bin",
    SCENARIO_INFOPSB_FILENAME: f"{R2_PUBLIC_BASE_URL}/scenario_info.psb.m",
}

GAME_SCRIPT_FILE_URL = {
    SCRIPT_BODY_FILENAME: f"{R2_PUBLIC_BASE_URL}/script_body.bin",
    SCRIPT_INFOPSB_FILENAME: f"{R2_PUBLIC_BASE_URL}/script_info.psb.m",
}

GAME_MOTION_FILE_URL = {
    MOTION_BODY_FILENAME: f"{R2_PUBLIC_BASE_URL}/motion_body.bin",
    MOTION_INFOPSB_FILENAME: f"{R2_PUBLIC_BASE_URL}/motion_info.psb.m",
    MOTION_MAIN_FILENAME: f"{R2_PUBLIC_BASE_URL}/motion/main.psb.m",
}
