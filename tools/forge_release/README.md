# Internal RC02 assembly for Windows QA

Use this recipe after review of all nominated Git revisions. The two runtime repositories keep their own history. The Blender, Maya and controller dependencies remain local prerequisites. The archive ships Python sources, contracts, tests and usage notes plus a deterministic project-owned example. It contains no user profile, personal source asset or executable installer.

`Build_Lock.json` accompanies each candidate. It names five exact 40-character commit IDs in `sources`: Toolkit `core`, sibling `artist`, `installer` and `release` PRs, and `scout`. The common ancestor for the P10 Toolkit branches is the published P09 SHA. The lock additionally records external producer revisions and the quick-start text. The release coordinator supplies its SHA-256 separately from the ZIP. Review all supplied repositories, including Git configuration, before using them. Run with trusted Git and Python 3.11+ and a private local NTFS QA directory.

```powershell
& $Python -I -B $Builder --lock $BuildLock --lock-sha256 $LockSHA --core $ToolkitRepo --artist $ArtistRepo --installer $InstallRepo --release $ReleaseRepo --scout $MeshScoutRepo --output $NewZip
& $Python -I -B $Extractor $NewZip $NewQaDirectory --archive-sha256 $ZipSHA --manifest-sha256 $ManifestSHA
```

To reproduce an existing candidate, extract its build lock only after verifying the archive using the independently received archive and manifest hashes. Use the same pinned Git objects in fresh clones. Compare the bytes of both ZIPs. The archive uses canonical JSON, sorted members, stable timestamps and uncompressed ZIP entries. The builder only runs the calibration-fixture generator after independently checking the reviewed script digest, then checks its known output hash.

Run `simulate.py --lock LOCK --core CORE --artist ARTIST --installer INSTALLER --release RELEASE --out NEW_REPORT` with trusted Python `-B` to apply the three side patches in six orders in temporary bare Git indexes. It checks the entire final tree (path, mode and Git blob ID), including files outside the narrower distributable. It creates no commit, merge or branch in the source repositories. Tests run with `python -B -m unittest discover -s tools/forge_release -p "test_*.py" -v`.

Unexpected changes outside the three dedicated directories, conflicts, non-file Git objects, case collisions, changed manifests, changed members and occupied destinations stop the operation. The independent recipient verifier checks names and content before publication. Actual installation, profile safety, source/scene reopening and source-specific visual reviews are separate QA tasks.
