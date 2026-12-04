//Maya ASCII 2026 scene
requires maya "2026";
currentUnit -l centimeter -a degree -t film;
createNode lambert -n "qaCloth";
setAttr ".c" -type "float3" 0.22 0.46 0.70;
createNode shadingEngine -n "qaClothSG";
setAttr ".ihi" 0;
connectAttr "qaCloth.oc" "qaClothSG.ss";
connectAttr "qaClothSG.pa" ":renderPartition.st" -na;
createNode transform -n "Slope";
setAttr ".r" -type "double3" 24 12 -31;
setAttr ".t" -type "double3" 1 2 -1;
createNode mesh -n "SlopeShape" -p "Slope";
setAttr -s 4 ".vt[0:3]" -type "float3" -4 0 -4 4 0 -4 -4 0 4 4 0 4;
setAttr -s 4 ".ed[0:3]" 0 2 0 2 3 0 3 1 0 1 0 0;
setAttr ".uvst[0].uvsn" -type "string" "map1";
setAttr -s 4 ".uvst[0].uvsp[0:3]" -type "float2" 0.128571429 0.1 0.0714285714 0.18 0.0142857143 0.1 0.0714285714 0.02;
setAttr -s 1 ".fc[0:0]" -type "polyFaces" f 4 0 1 2 3 mu 0 4 0 1 2 3;
connectAttr "SlopeShape.iog" "qaClothSG.dsm" -na;
