# Portable Clean P04 · indexed BaseColor PNG

The portable exporter can verify and copy a single-frame, 8-bit indexed BaseColor PNG from the trusted Clean job. It validates the palette and every referenced index as well as the existing pixel budget, chunk checksums, IEND and file digest. The copied PNG retains its original bytes. The RGB/RGBA defaults for the mirror texture editor and the P02 native contract are unchanged.

The observed case was the Khronos Duck asset (© 2006 Sony). A new Mesh Scout QA job delivered 4,212 triangles. In an independent Maya 2026.3 process the relocated portable scene retained its per-face BaseColor, geometry, UV, normals, material graph and normalized DAG. Source-to-Clean comparison matched every oriented triangle, with maximum position delta 0.00002689 cm and minimum corner normal dot 0.99999960. MAYA-028 produced 31 sealed diagnostic images. This profile omits the original camera and normalizes the source transforms.

Reproduce the portable package checks using the P03 consumer with its original operator-provided seal SHA and fresh QA profile. Running the Duck producer requires the separate reviewed Mesh Scout candidate for normal readback. No shared registry update, bridge deployment or extra shader support is part of this change.

Run `python -m unittest discover -s tests -p "test_*.py" -v`. The P04 run passed 122 unit tests, 19 existing safety probes, eight relocated-package substitution checks and the P02 refusal cases. See the paired Mesh Scout P04 report for the exact GLB and converter hashes, the four external assets still on HOLD and the PRESERVE/REPAIR scope.
