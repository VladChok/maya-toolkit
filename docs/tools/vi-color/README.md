# VI Color P01.2

Stable rollback baseline for Substance 3D Painter 11.1.1 on Windows, accepted with limits. Painter 12.1.2 is on HOLD pending a host test.

## Restore P01.2

Save your scene and close Painter. Back up the currently installed adapter and core. From this tagged revision copy vi_color.py to the user's Painter python/plugins and vi_color_core.py to python/modules. Compare their SHA-256 digests with manifest.json, then reopen Painter and select Edit → VI Color. Keep the existing %LOCALAPPDATA%/VI/Color/palette-v1.json for palette persistence.

The ZIP release contains the same two files. Update.ps1 supports the transition from P01.1 or the verified P01.2 preview. Its -Rollback switch specifically restores P01.1. Use the two source files above when restoring P01.2 from a future version.

## Host checks

Two independent starts of the installed module on a temporary MeetMat copy passed 9 and 10 smoke checks. All 16 swatches persisted across restart. The previous GUI matrix also covered focus, cursor placement, hotkey, Pin, history, external references and native 2D/3D picking.

The Screen picker reads displayed RGB. The separate Base Color picker reads the unlit composited single-tile channel (8 bit). Brush exchange requires the open native Base color editor in sRGB and was verified with an English UI. Live mixed-monitor DPI changes and custom OCIO/HDR configurations remain unverified.
