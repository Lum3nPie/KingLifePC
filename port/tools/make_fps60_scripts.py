#!/usr/bin/env python3
"""Make the patched data archive (frame rate, options, menus...) of My Life as a King from Liara's own game files.

The game reads its Squirrel scripts from content 2 (00000002.app, an uncompressed U8 archive) through
ES/CNT, not from the DVD files. This tool copies that content and patches the script text in place,
always with replacements of the same length, so no offset of the archive moves. The runtime reads
the copy through LIFEKING_OVERLAY_ROOT/content (nand_isfs.cpp), set by the 60 FPS launcher.
The output is game content: never commit it.

Add-on content (DLC, port/lifeking-data/dlc, see install_dlc.py): packs 8 to 10 carry a newer copy
of the game's program scripts (script/*.nut.press, LZ11), which the game loads instead of content 2's.
Those copies get the same replacements: decompressed, patched, compressed again, and their U8
archive rebuilt into lifeking-mod60/dlc/.

Usage: python make_fps60_scripts.py [--data port/lifeking-data] [--out port/lifeking-mod60]
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lz11  # noqa: E402
import u8pack  # noqa: E402

HERE = Path(__file__).resolve().parent

# (pattern, replacement, expected count, what). Same length each; the count guards against a
# different game version.
RULES = [
    # Not a 60 Hz rule: F10 "UI scale" > "Over characters" (lifeking_ui_scale.cpp). ActorIcon.setScale
    # passes a negative x scale, which tells the runtime the object is an icon over a character (!,
    # smiley...); the runtime makes it positive again and applies the setting.
    (b"setObjectScale(_iconID, scale, scale, scale)", b"setObjectScale(_iconID,-scale, scale, scale)", 1,
     "icons over characters marked for the UI scale"),
    # Not 60 Hz rules either: title screen wishes (Liara). The boot save check (STEP_CHECKFILEBOOT)
    # no longer writes nor opens its "Checking Wii system memory" window (addText opens it too), so the screen stays black while the
    # game looks for a save (an error still opens its own window). The title menu no longer offers
    # "Purchase Add-on content" (the shop needs the Wii Shop servers; the add-on content is read
    # from the dlc folder instead, see install_dlc.py).
    (b"case STEP_CHECKFILEBOOT:\t\r\n\t\t\t\tif ( _timer == 20 ) {\r\n\t\t\t\t\t_menuSystem.clear();\r\n"
     b"\t\t\t\t\t_menuSystem.addText( ::TXT_MENU_NAND_CHECK );\t\r\n\t\t\t\t\t_menuSystem.open();",
     b"case STEP_CHECKFILEBOOT:\t\r\n\t\t\t\tif ( _timer == 20 ) {\r\n\t\t\t\t\t_menuSystem.clear();\r\n"
     b"\t\t\t\t\t                                             \t\r\n\t\t\t\t\t                   ", 1,
     "no save check window at boot"),
    (b"_window.addTextSelect( TXT_MENU_TITLE_CONTENT_STORE, STEP_CONTENT_STORE );",
     b"                                                                          ", 2,
     "no Purchase Add-on content in the title menu"),
    (b"_talkWindow.addTextSelect( TXT_MENU_CAS_menuH, additionalDataShop );",
     b"                                                                    ", 1,
     "no Purchase Add-on content in Chime's menu (castle)"),
]


def patch(data: bytearray, label: str) -> None:
    for pattern, repl, expected, what in RULES:
        assert len(pattern) == len(repl), what
        hits = [m.start() for m in re.finditer(re.escape(pattern), bytes(data))]
        print(f"{len(hits):5d}  {what}")
        if len(hits) != expected:
            sys.exit(f"{label}: expected {expected} matches of {pattern!r}")
        for at in hits:
            data[at:at + len(repl)] = repl


# The rules below change the length of the text, so the script's U8 archive is rebuilt. Each applies
# to the script files whose name holds its last field (the game's program, ProgramArchlordComp, or its
# menu system, ProgramSystemComp), and must match there the expected number of times.

# Whole classes replaced by a file of this folder: (first line, first line of the next class, file,
# expected count, what, script). options_menu.nut: the game's Options menu with the F10 settings
# (Liara), categories Controls, Display, Interface and Sound; its values come from the runtime
# (hle/lifeking_options.cpp).
CLASS_RULES = [
    (b"class MenuOption extends Menu\r\n", b"class MenuChapterTitle extends MenuSub\r\n", "options_menu.nut", 1,
     "Options menu with the F10 settings", "ProgramArchlordComp"),
]


def crlf(name: str) -> bytes:
    return (HERE / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


# Texts added to the scripts: (pattern, replacement, expected count, what, script).
# Title menu: "Quit" under "Options" (Liara). Step 90 fades to black, then asks the runtime to close
# the game (the "#lk:quit" command of hle/lifeking_options.cpp, through a text box of the options
# window, which is not shown on the title screen).
SIZED_RULES = [
    # CUpdateModels takes the microseconds since the last update. During camera events and demo
    # scenes the scripts pass one 30 Hz (or 25 Hz) frame instead, which above 30 FPS ran every
    # cutscene animation too fast: one frame of the engine's rate instead (CGetFPS()). (This Squirrel
    # does not take the literal 1e6: it broke the script load once.)
    (b"diff = 100000/3.0;", b"diff = 1000000.0/::CGetFPS();", 4,
     "camera-event model clock, 60 Hz branch", "ProgramArchlordComp"),
    (b"diff = 100000/2.5;", b"diff = 1000000.0/::CGetFPS();", 3,
     "camera-event model clock, 50 Hz branch", "ProgramArchlordComp"),
    # The title screen's attract demo (MenuTitle) is timed by hand in 30 FPS frames: the wait before it
    # starts (LOOP_DEMO_START_TIME frames on "Press A Button to Start"), then steps STEP_LOOP_DEMO to
    # STEP_LOOP_DEMO + 7 that count _loopDemoTimer once per frame and act at given counts. The wait is
    # made GAME_FPS-long; each demo step runs on 30 of each second's frames only (lkTitleStep), so its
    # counts keep their time; the camera speeds and changes it asks for (per frame, in frames) and its
    # narration windows' display time are scaled to the frame rate. The demo can still be left at any
    # frame (handleUI is apart).
    (b"class MenuTitle extends Menu\r\n",
     b"::lkTitleAcc <- 0;\r\n"
     b"function lkTitleStep()\r\n{\r\n"
     b"\t::lkTitleAcc += 30;\r\n"
     b"\tif ( ::lkTitleAcc >= ::GAME_FPS ) {\r\n\t\t::lkTitleAcc -= ::GAME_FPS;\r\n\t\treturn true;\r\n\t}\r\n"
     b"\treturn false;\r\n}\r\n"
     b"class MenuTitle extends Menu\r\n", 1, "title demo: 30 steps a second", "ProgramArchlordComp"),
    (b"static LOOP_DEMO_START_TIME = 450 - 90;", b"static LOOP_DEMO_START_TIME = (450 - 90)*::GAME_FPS/30;", 1,
     "title demo: wait before it starts", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO:", b"case STEP_LOOP_DEMO: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 0 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 1:", b"case STEP_LOOP_DEMO + 1: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 1 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 2:", b"case STEP_LOOP_DEMO + 2: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 2 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 3:", b"case STEP_LOOP_DEMO + 3: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 3 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 4:", b"case STEP_LOOP_DEMO + 4: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 4 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 5:", b"case STEP_LOOP_DEMO + 5: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 5 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 6:", b"case STEP_LOOP_DEMO + 6: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 6 at 30 a second", "ProgramArchlordComp"),
    (b"case STEP_LOOP_DEMO + 7:", b"case STEP_LOOP_DEMO + 7: if ( !lkTitleStep() ) { break; }", 1,
     "title demo: step 7 at 30 a second", "ProgramArchlordComp"),
    (b"::worldEngine.setCameraPosSpeed(::EVENT_CAMERA_ID, speed);",
     b"::worldEngine.setCameraPosSpeed(::EVENT_CAMERA_ID, speed*30.0/::GAME_FPS);", 1,
     "title demo: camera speed", "ProgramArchlordComp"),
    (b"::worldEngine.setCameraTargetSpeed(::EVENT_CAMERA_ID, speed);",
     b"::worldEngine.setCameraTargetSpeed(::EVENT_CAMERA_ID, speed*30.0/::GAME_FPS);", 1,
     "title demo: camera target speed", "ProgramArchlordComp"),
    (b"::worldEngine.changeCameraPosSpeed(::EVENT_CAMERA_ID, targetSpeed, frame);",
     b"::worldEngine.changeCameraPosSpeed(::EVENT_CAMERA_ID, targetSpeed*30.0/::GAME_FPS, frame*::GAME_FPS/30);", 1,
     "title demo: camera speed change", "ProgramArchlordComp"),
    (b"::worldEngine.changeCameraTargetSpeed(::EVENT_CAMERA_ID, targetSpeed, frame);",
     b"::worldEngine.changeCameraTargetSpeed(::EVENT_CAMERA_ID, targetSpeed*30.0/::GAME_FPS, frame*::GAME_FPS/30);", 1,
     "title demo: camera target speed change", "ProgramArchlordComp"),
    (b"_loopDemoNarrWin.setTimerMode(time);", b"_loopDemoNarrWin.setTimerMode(time*::GAME_FPS/30);", 1,
     "title demo: narration display time", "ProgramArchlordComp"),
    # Frame timers that the game wrote for 30 FPS, made to count in the scripts' own GAME_FPS
    # (CGetFPS() when the scripts load; the runtime's chosen frame rate, F10 "Frame rate"), so they keep
    # their time at 30, 60, 90, 120, 144 and 240 FPS alike (at 30 they are the original values):
    # the name keyboards (MenuKeyboard, MenuKeyboardParentalControlPassword) blink the input cursor
    # every EFFECT_TIME frames (6 at 30); adventuring parties (ArchParty) take a dungeon step every
    # FRAMES_PER_STEP frames (60: two seconds; faster, they came home early); the city checks every 60
    # frames whether to send villagers out, the adventurer dispatcher every 90.
    (b"static EFFECT_TIME\t= 6;\t", b"static EFFECT_TIME\t= ::GAME_FPS/5;\t", 1,
     "name keyboard cursor blink", "ProgramArchlordComp"),
    (b"static EFFECT_TIME\t\t= 6;\t", b"static EFFECT_TIME\t\t= ::GAME_FPS/5;\t", 1,
     "password keyboard cursor blink", "ProgramArchlordComp"),
    (b"static FRAMES_PER_STEP\t\t\t= 60;", b"static FRAMES_PER_STEP\t\t\t= 2*::GAME_FPS;", 1,
     "adventure step interval", "ProgramArchlordComp"),
    (b"if ( (time % 60) == 20 ) {", b"if ( (time % (2*::GAME_FPS)) == 20 ) {", 1,
     "villager pop check interval", "ProgramArchlordComp"),
    (b"(gameTime % 90) == 0", b"(gameTime % (3*::GAME_FPS)) == 0", 1,
     "party creation check interval", "ProgramArchlordComp"),
    (b"\t\t\t\t\t_window.addTextSelect( TXT_MENU_TITLE_OPTION, STEP_OPTION );\r\n",
     b"\t\t\t\t\t_window.addTextSelect( TXT_MENU_TITLE_OPTION, STEP_OPTION );\r\n"
     b"\t\t\t\t\t_window.addTextSelect( \"Quit\", 90 );\r\n", 2, "Quit in the title menu", "ProgramArchlordComp"),
    (b"case STEP_OPTION+1:\r\n\t\t\t\t_step = STEP_MENU;\r\n\t\t\t\tbreak;\r\n",
     b"case STEP_OPTION+1:\r\n\t\t\t\t_step = STEP_MENU;\r\n\t\t\t\tbreak;\r\n"
     b"\t\t\tcase 90:\r\n\t\t\t\t::CSetFadeColor(0, 0, 0);\r\n\t\t\t\t::CSetFadeOut();\r\n\t\t\t\t_step++;\r\n\t\t\t\tbreak;\r\n"
     b"\t\t\tcase 91:\r\n\t\t\t\tif( ::CIsFadeActive() ){\r\n\t\t\t\t\tbreak;\r\n\t\t\t\t}\r\n"
     b"\t\t\t\tMenuTextBox( this, \"opn_btn_tex_02\" ).setText( \"#lk:quit::\" );\r\n\t\t\t\t_step++;\r\n\t\t\t\tbreak;\r\n"
     b"\t\t\tcase 92:\r\n\t\t\t\tbreak;\r\n", 1, "Quit: fade out, then close the game", "ProgramArchlordComp"),
    # The mouse in the menus (Liara; menu_mouse.nut, runtime hle/lifeking_menu_mouse.cpp): its functions
    # before class MenuManager, a call once a frame from MenuManager.updateAction (before the buttons
    # are read), and every list of options (MenuCursor) noted as it is made.
    (b"\r\nclass MenuManager\r\n{\r\n",
     b"\r\n" + crlf("menu_mouse.nut") + b"class MenuManager\r\n{\r\n", 1, "mouse in the menus", "ProgramSystemComp"),
    (b"\t\t_bActionRepeat = false;\r\n\t\tlocal padAcc = 0.0;\r\n",
     b"\t\t_bActionRepeat = false;\r\n\t\tlkMenuMouse( this );\r\n\t\tlocal padAcc = 0.0;\r\n", 1,
     "mouse in the menus: once a frame", "ProgramSystemComp"),
    # Walking sideways as fast as forward (Liara: Q / D were slower than Z / S): the stick's x reaches 26
    # of the king's movement, its y 55 (Setting, used by every walking handler).
    (b"\t_xMovementMax = 26;\r\n\t_yMovementMax = 55;\r\n",
     b"\t_xMovementMax = 55;\r\n\t_yMovementMax = 55;\r\n", 1,
     "walking sideways as fast as forward", "ProgramArchlordComp"),
    # Esc / View / Create while the king walks (Liara): the game's Options menu (every setting there
    # applies live), the world waiting while it is open (options_menu.nut). The runtime asks through
    # menu_mouse.nut; "the king walks" goes back to it so that Esc stays Back everywhere else.
    (b"\t\tif( action==::MENU_ACTION_MINISTER_MENU ){\r\n",
     b"\t\t::lkWalkingFrames = 3;\r\n"
     b"\t\tif( ::lkOptionsWanted() && !::menuManager.getRootMenu().isMenuOpen() ){\r\n"
     b"\t\t\t::lkOptionsInPlay <- true;\r\n"
     b"\t\t\tMenuOption( ::menuManager, ::menuManager.getRootMenu() );\r\n"
     b"\t\t\treturn;\r\n"
     b"\t\t}\r\n"
     b"\t\tif( action==::MENU_ACTION_MINISTER_MENU ){\r\n", 1,
     "Options menu in play (Esc, View / Create)", "ProgramArchlordComp"),
    # The top view (Tab / X, ModeGameViewCity): the mouse moves its cursor too (Liara).
    (b"\t\t_cursorRot += (subStickX/30.0);\r\n",
     b"\t\tif ( !_bFollowMode ) {\r\n"
     b"\t\t\tlocal lkMove = ::lkMouseDelta( ::menuManager._platformMenuManager );\r\n"
     b"\t\t\tif ( lkMove != null ) {\r\n"
     b"\t\t\t\txDir += lkMove[0];\r\n"
     b"\t\t\t\tyDir += lkMove[1];\r\n"
     b"\t\t\t}\r\n"
     b"\t\t}\r\n"
     b"\t\t_cursorRot += (subStickX/30.0);\r\n", 1,
     "mouse moves the top view's cursor", "ProgramArchlordComp"),
    # Menus of their own for the mouse (an lkMouse method, see menu_mouse.nut): the name keyboard (a
    # click on a key or button) and the building menu (a click on the arrows of the building choice).
    (b"class MenuKeyboard extends Menu\r\n{\r\n",
     b"class MenuKeyboard extends Menu\r\n{\r\n" + crlf("keyboard_mouse.nut"), 1,
     "mouse on the name keyboard", "ProgramArchlordComp"),
    (b"class ArchConstructionTalkMenu extends Menu\r\n{\r\n",
     b"class ArchConstructionTalkMenu extends Menu\r\n{\r\n" + crlf("build_menu_mouse.nut"), 1,
     "mouse on the building menu's arrows", "ProgramArchlordComp"),
    # Discord status (Liara; discord.nut, runtime hle/lifeking_discord.cpp): the chapter and the day sent
    # to the runtime once a frame, after the mouse (only when one of them changes).
    (b"function\tlkMenuMouse( mm )\r\n",
     crlf("discord.nut") + b"function\tlkMenuMouse( mm )\r\n", 1,
     "Discord status: chapter and day", "ProgramSystemComp"),
    (b"\t\tlkMenuMouse( this );\r\n",
     b"\t\tlkMenuMouse( this );\r\n\t\tlkDiscord( _platformMenuManager );\r\n", 1,
     "Discord status: once a frame", "ProgramSystemComp"),
    (b"\t\t_arraySelectItem = array(0);\r\n",
     b"\t\t_arraySelectItem = array(0);\r\n\t\t::lkCursors.append( this.weakref() );\r\n", 1,
     "mouse in the menus: lists of options", "ProgramSystemComp"),
    # Add-on content on or off per kingdom (Liara; dlc_choice.nut). Only the DLC copies of the program
    # scripts (packs 8-10, ".nut.press"): without DLC there is nothing to choose. The New Game window
    # (MenuTitle steps 700-701) picks the groups, each save keeps its own (the pack list the game
    # already writes in it), and the save slots show it. The package manager's loops and the world's
    # createPackData go through ::lkActivePacks().
    (b"class ArchPackageManager\r\n",
     crlf("dlc_choice.nut") + b"class ArchPackageManager\r\n", 1,
     "DLC choice: functions", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t::DebugPrintLn(\"triggerFlags()\");\r\n\r\n\t\tforeach(packIndex, package in ::pack) {",
     b"\t\t::DebugPrintLn(\"triggerFlags()\");\r\n\r\n\t\tforeach(packIndex, package in ::lkActivePacks(\"flags\")) {", 1,
     "DLC choice: flags of the packs on", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t::DebugPrintLn(\"createPackageData()\");\r\n\r\n\t\tforeach(packIndex, package in ::pack) {",
     b"\t\t::DebugPrintLn(\"createPackageData()\");\r\n\r\n\t\tforeach(packIndex, package in ::lkActivePacks(null)) {", 1,
     "DLC choice: data of the packs on", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t::DebugPrintLn(\"unloadPackageData()\");\r\n\r\n\t\tforeach(packIndex, package in ::pack) {",
     b"\t\t::DebugPrintLn(\"unloadPackageData()\");\r\n\r\n\t\tforeach(packIndex, package in ::lkActivePacks(null)) {", 1,
     "DLC choice: unload of the packs on", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t::DebugPrintLn(\"updateAllPackageData()\");\r\n\r\n\t\tforeach(packIndex, package in ::pack) {",
     b"\t\t::DebugPrintLn(\"updateAllPackageData()\");\r\n\r\n\t\tforeach(packIndex, package in ::lkActivePacks(\"load\")) {", 1,
     "DLC choice: load-time update of the packs on", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\tlocal packageList = array(::pack.len());\r\n\t\tlocal i=0;\r\n\t\tforeach(idx, package in ::pack) {",
     b"\t\tlocal lkActive = ::lkActivePacks(null);\r\n\t\tlocal packageList = array(lkActive.len());\r\n"
     b"\t\tlocal i=0;\r\n\t\tforeach(idx, package in lkActive) {", 1,
     "DLC choice: the save lists the packs on", "ProgramArchlordComp_en_us.nut.press"),
    (b"\tfunction createPackData()\r\n\t{\r\n\t\tforeach(packIndex, package in ::pack) {",
     b"\tfunction createPackData()\r\n\t{\r\n\t\tforeach(packIndex, package in ::lkActivePacks(null)) {", 1,
     "DLC choice: world data of the packs on", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t::game.inherit(inheritData.game);\r\n",
     b"\t\t::lkPacksFromSave(inheritSlotNum);\r\n\t\t::game.inherit(inheritData.game);\r\n", 1,
     "DLC choice: New Game+ keeps the cleared save's packs", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t\t\t\t::saveData.eraseCurrentSaveGame();\r\n\r\n\t\t\t\t\t_windowSaveData.close();\r\n\r\n"
     b"\t\t\t\t\t_step = STEP_GAME_START;",
     b"\t\t\t\t\t::saveData.eraseCurrentSaveGame();\r\n\r\n\t\t\t\t\t_windowSaveData.close();\r\n\r\n"
     b"\t\t\t\t\t_step = 700;", 1,
     "DLC choice: New Game on an empty slot asks first", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t\t\t\tsetGameStartMode( MODE_NEW_GAME, _windowSaveData.getCurrentIndex() );\r\n\r\n"
     b"\t\t\t\t\t_step = STEP_GAME_START;",
     b"\t\t\t\t\tsetGameStartMode( MODE_NEW_GAME, _windowSaveData.getCurrentIndex() );\r\n\r\n"
     b"\t\t\t\t\t_step = 700;", 1,
     "DLC choice: New Game over a save asks first", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t\tcase STEP_OVER_CONTINUE_ERROR:\r\n",
     b"\t\t\tcase 700:\r\n"
     b"\t\t\t\tif( !::lkHasDlc() ){\r\n\t\t\t\t\t_step = STEP_GAME_START;\r\n\t\t\t\t\tbreak;\r\n\t\t\t\t}\r\n"
     b"\t\t\t\t::lkDlcFill( _windowSystem, 100 );\r\n"
     b"\t\t\t\t_windowSystem.open();\r\n"
     b"\t\t\t\t_windowSystem.waitSelect();\r\n"
     b"\t\t\t\t_step++;\r\n\t\t\t\tbreak;\r\n"
     b"\t\t\tcase 701:\r\n"
     b"\t\t\t\tif( _windowSystem.isWait() ){\r\n\t\t\t\t\tbreak;\r\n\t\t\t\t}\r\n"
     b"\t\t\t\t::lkDlcDo <- ::lkDlcPick( _windowSystem );\r\n"
     b"\t\t\t\tif( ::lkDlcDo == 0 ){\r\n\t\t\t\t\t_windowSystem.waitSelect();\r\n\t\t\t\t\tbreak;\r\n\t\t\t\t}\r\n"
     b"\t\t\t\t_windowSystem.close();\r\n"
     b"\t\t\t\t_step = ( ::lkDlcDo == 1 ) ? STEP_GAME_START : STEP_NEW_GAME;\r\n"
     b"\t\t\t\tbreak;\r\n"
     b"\t\t\tcase STEP_OVER_CONTINUE_ERROR:\r\n", 1,
     "DLC choice: the New Game window", "ProgramArchlordComp_en_us.nut.press"),
    (b"\t\t_textBoxScore.clear();\r\n\t\t_textBoxLevel.clear();\r\n",
     b"\t\t::lkDlcStampTo( _textBoxDate, saveIndex );\r\n\t\t_textBoxScore.clear();\r\n\t\t_textBoxLevel.clear();\r\n", 1,
     "DLC choice: stamp on the save slots", "ProgramArchlordComp_en_us.nut.press"),
    (b"\tfunction updateLoadGame(save, index) {\r\n\t\tif ( \"world\" in save ) {\r\n",
     b"\tfunction updateLoadGame(save, index) {\r\n\t\tif ( \"world\" in save ) {\r\n\t\t\t::lkPacksFromSave(index);\r\n", 1,
     "DLC choice: a loaded save takes its packs", "ProgramSystemComp.nut.press"),
    # Up to 100 save slots (Liara; save_slots.nut). ::arch.game grows to 100 headers; ARCH.SAV keeps
    # slots 0-2 as before and LKSLOTS.SAV holds 3-99; the slot window lists slot numbers, newest save
    # first, a free slot on top for New Game and the end-of-game save, and scrolls past 3 rows.
    # Content 2 and the DLC copies alike.
    (b"class ArchSaveData\r\n",
     crlf("save_slots.nut") + b"class ArchSaveData\r\n", 1,
     "save slots: functions", "ProgramSystemComp"),
    (b"CSaveSquirrel(SYS_FILE_NAME, SAVE_SYS_BLOCK, ::arch)",
     b"::lkSaveArch(SYS_FILE_NAME, SAVE_SYS_BLOCK, ::arch)", 3,
     "save slots: ARCH.SAV + LKSLOTS.SAV", "ProgramSystemComp"),
    (b"\t\t\t::arch.pack1000 <- false;\r\n\t\t}\r\n\t}\r\n",
     b"\t\t\t::arch.pack1000 <- false;\r\n\t\t}\r\n\t\t::lkSlotsLoad();\r\n\t}\r\n", 1,
     "save slots: 100 headers after ARCH.SAV", "ProgramSystemComp"),
    (b"\t\twhile( i < SLOT_NUM ){\r\n\t\t\t_listControl.appendParam( i );\r\n\t\t\ti += 1;\r\n\t\t}\r\n",
     b"\t\t::lkSlotFill( _listControl, _mode );\r\n", 1,
     "save slots: the window lists slots newest first", "ProgramArchlordComp"),
    (b"function\tgetCurrentIndex()\r\n\t{\r\n\t\treturn _listControl.getCurrentIndex();",
     b"function\tgetCurrentIndex()\r\n\t{\r\n\t\treturn ::lkSlotOf( _listControl );", 1,
     "save slots: a row gives its slot number", "ProgramArchlordComp"),
    (b"\tfunction\tisExistSaveData()\r\n\t{\r\n",
     b"\tfunction\tisExistSaveData()\r\n\t{\r\n\t\treturn ::lkAnySave();\r\n", 1,
     "save slots: Load shows with a save in any slot", "ProgramArchlordComp"),
]


def patch_classes(text: bytes, label: str) -> bytes:
    for pattern, repl, expected, what, script in SIZED_RULES:
        if script not in label:
            continue
        hits = text.count(pattern)
        print(f"{hits:5d}  {what}")
        if hits != expected:
            sys.exit(f"{label}: expected {expected} matches of {pattern!r}")
        text = text.replace(pattern, repl)
    for start, end, name, expected, what, script in CLASS_RULES:
        if script not in label:
            continue
        hits = [m.start() for m in re.finditer(re.escape(start), text)]
        print(f"{len(hits):5d}  {what}")
        if len(hits) != expected:
            sys.exit(f"{label}: expected {expected} matches of {start!r}")
        repl = crlf(name)
        for at in reversed(hits):
            stop = text.index(end, at)
            text = text[:at] + repl + text[stop:]
    return text


def has_class_rule(text: bytes) -> bool:
    return any(rule[0] in text for rule in CLASS_RULES + SIZED_RULES)


def patch_dlc(src_dir: Path, out_dir: Path) -> None:
    """Patched copies of the DLC contents whose scripts hold the 60 Hz rules; the rest is not copied
    (the runtime falls back to lifeking-data/dlc for a content missing here)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.app"):
        old.unlink()
    for app in sorted(src_dir.glob("*.app")):
        data = app.read_bytes()
        if not u8pack.is_u8(data):
            continue
        replace = {}
        for path, blob in u8pack.files(data).items():
            if "/script/" not in path or not path.endswith((".nut", ".nut.press")):
                continue
            packed = blob[:1] == b"\x11"
            text = lz11.decompress(blob) if packed else blob
            if not any(rule[0] in text for rule in RULES) and not has_class_rule(text):
                continue
            print(f"dlc {app.name}{path}")
            text = bytearray(text)
            if any(rule[0] in text for rule in RULES):
                patch(text, f"{app.name}{path}")
            text = bytes(text)
            if has_class_rule(text):
                text = patch_classes(text, f"{app.name}{path}")
            replace[path] = lz11.compress(text) if packed else text
        if replace:
            (out_dir / app.name).write_bytes(u8pack.rebuild(data, replace))
            print(f"wrote {out_dir / app.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=HERE.parent / "lifeking-data")
    ap.add_argument("--out", type=Path, default=HERE.parent / "lifeking-mod60")
    args = ap.parse_args()
    src = args.data / "content" / "00000002.app"
    if not src.is_file():
        sys.exit(f"no data archive at {src}")
    data = bytearray(src.read_bytes())
    patch(data, src.name)
    replace = {}
    for path, blob in u8pack.files(bytes(data)).items():
        if "/script/" in path and path.endswith(".nut") and has_class_rule(blob):
            print(f"content 2 {path}")
            replace[path] = patch_classes(blob, path)
    if replace:
        data = bytearray(u8pack.rebuild(bytes(data), replace))
    out = args.out / "content" / "00000002.app"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"wrote {out}")
    stale = args.out / "files"
    if stale.is_dir():
        shutil.rmtree(stale)  # earlier versions patched the DVD copy, which the game never reads
    if (args.data / "dlc").is_dir():
        patch_dlc(args.data / "dlc", args.out / "dlc")
    elif (args.out / "dlc").is_dir():
        shutil.rmtree(args.out / "dlc")


if __name__ == "__main__":
    main()
