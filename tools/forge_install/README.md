# Maya 2026.3 artist launcher on a QA profile copy

Use a trusted Windows controller Python 3.11+ with NumPy and Pillow, the extracted RC02, the release's independent `RC02_Manifest.json` digest and an operator-reviewed host JSON and digest. The host must point to the release's `mesh-scout` directory, a dedicated local jobs root, signed-off Maya/Blender executables and a separate compatible Pillow directory for mayapy. Use short absolute paths on local NTFS. All commands run in a terminal under the owner's account.

```powershell
$kit = 'C:/QA/RC02/maya-toolkit/tools/forge_install/qa_install.py'
& $Python -I -B $kit detect
& $Python -I -B $kit clone --source 'C:/Users/ARTIST/Documents/maya' --qa 'C:/QA/profile-copy'
& $Python -I -B $kit lock --toolkit 'C:/QA/RC02/maya-toolkit' --rc-pin $ReleaseManifestSHA --config 'C:/QA/host.json' --config-pin $HostSHA --out 'C:/QA/runtime.lock.json'
# Record copy_sha256 and lock_sha256 from the preceding commands.
& $Python -I -B $kit install --qa 'C:/QA/profile-copy' --copy-pin $CopySHA --lock 'C:/QA/runtime.lock.json' --lock-pin $LockSHA
& $Python -I -B 'C:/QA/profile-copy/profile/2026/Forge_Artist_RC/start.py' diagnose $SourceGLB --source-sha256 $SourceSHA
& $Python -I -B $kit uninstall --qa 'C:/QA/profile-copy' --copy-pin $CopySHA --lock 'C:/QA/runtime.lock.json' --lock-pin $LockSHA
```

`clone` copies the Maya 2026 profile and the shared preferences, scripts, plug-ins and modules twice into a newly reserved QA directory. The backup and test profile use separate regular files. Other Maya versions and the `projects` directory are outside the backup scope. A collision, junction, symlink, changed source or overlap with a live profile aborts the operation. Keep the copy manifest and pins local; its inventory includes personal filenames.

`install` verifies the release, source trees and dependencies and probes the actual Maya API, Python, NumPy and Pillow with a fresh standalone child before installing a single opt-in launcher. The copied custom `Maya.env`, startup scripts, plug-ins and shelves are preserved as data. The child uses a separate empty `MAYA_APP_DIR`, opt-out settings, isolated Python, a private workspace and disabled autosave. This procedure exercises headless FORGE. It does not certify loading arbitrary third-party plug-ins or the production GUI.

`start.py` dispatches the existing artist command and injects the reviewed host config and digest. The launcher accepts the existing repair approval flag; the actual job and plan must pass Toolkit policy. No approval digest is generated for the operator. `uninstall` checks the owned file and original copy baseline and removes the launcher atomically from the profile. It retains the separate backup and audit records. If another file was added to the install directory or a user preference changed, inspect the mismatch before removal. Uninstall can use a trusted copy of `qa_install.py` and the original lock if the release itself is offline. FORGE job rollback is a separate artist command.
