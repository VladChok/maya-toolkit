//Maya ASCII 2026 scene
//Name: forge-write-staging.ma
//Last modified: Tue, Dec 15, 2026 02:57:01 AM
//Codeset: 1251
requires maya "2026";
currentUnit -l centimeter -a degree -t film;
fileInfo "application" "maya";
fileInfo "product" "Maya 2026";
fileInfo "version" "2026";
fileInfo "cutIdentifier" "202510291147-60ec9eda33";
fileInfo "osv" "Windows 10 Pro v2009 (Build: 19045)";
fileInfo "UUID" "920A0545-4AA0-6B74-DC2A-EFB7529FD9CE";
fileInfo "exportedFrom" "D:/Agents/codex/forge-recovery-58-r03/modeling-extension-native/bevel-source.ma";
createNode transform -s -n "persp";
	rename -uid "5760F433-4A52-0DA5-DA94-04A4C4EEB999";
	setAttr ".v" no;
	setAttr ".t" -type "double3" 28 21 28 ;
	setAttr ".r" -type "double3" -27.938352729602379 44.999999999999972 -5.172681101354183e-14 ;
createNode camera -s -n "perspShape" -p "persp";
	rename -uid "878AEF8B-4A2B-3BDF-5396-D3B6493F4878";
	setAttr -k off ".v" no;
	setAttr ".fl" 34.999999999999993;
	setAttr ".coi" 44.82186966202994;
	setAttr ".imn" -type "string" "persp";
	setAttr ".den" -type "string" "persp_depth";
	setAttr ".man" -type "string" "persp_mask";
	setAttr ".hc" -type "string" "viewSet -p %camera";
createNode transform -s -n "top";
	rename -uid "BB15E5BB-4947-907E-E107-A3AA17E88B0B";
	setAttr ".v" no;
	setAttr ".t" -type "double3" 0 1000.1 0 ;
	setAttr ".r" -type "double3" -90 0 0 ;
createNode camera -s -n "topShape" -p "top";
	rename -uid "2537CF1D-4CB7-7117-2423-E9B2D2555FD2";
	setAttr -k off ".v" no;
	setAttr ".rnd" no;
	setAttr ".coi" 1000.1;
	setAttr ".ow" 30;
	setAttr ".imn" -type "string" "top";
	setAttr ".den" -type "string" "top_depth";
	setAttr ".man" -type "string" "top_mask";
	setAttr ".hc" -type "string" "viewSet -t %camera";
	setAttr ".o" yes;
createNode transform -s -n "front";
	rename -uid "46D9D6E7-42F9-6F17-D2BE-2385B19A2A95";
	setAttr ".v" no;
	setAttr ".t" -type "double3" 0 0 1000.1 ;
createNode camera -s -n "frontShape" -p "front";
	rename -uid "01496D77-40B9-9203-E1B5-BD85E7866B1B";
	setAttr -k off ".v" no;
	setAttr ".rnd" no;
	setAttr ".coi" 1000.1;
	setAttr ".ow" 30;
	setAttr ".imn" -type "string" "front";
	setAttr ".den" -type "string" "front_depth";
	setAttr ".man" -type "string" "front_mask";
	setAttr ".hc" -type "string" "viewSet -f %camera";
	setAttr ".o" yes;
createNode transform -s -n "side";
	rename -uid "31DB1E9B-4516-F2FC-E469-C8AC98E715B5";
	setAttr ".v" no;
	setAttr ".t" -type "double3" 1000.1 0 0 ;
	setAttr ".r" -type "double3" 0 90 0 ;
createNode camera -s -n "sideShape" -p "side";
	rename -uid "5ACF3520-4559-90F3-AC9C-52A5341F4381";
	setAttr -k off ".v" no;
	setAttr ".rnd" no;
	setAttr ".coi" 1000.1;
	setAttr ".ow" 30;
	setAttr ".imn" -type "string" "side";
	setAttr ".den" -type "string" "side_depth";
	setAttr ".man" -type "string" "side_mask";
	setAttr ".hc" -type "string" "viewSet -s %camera";
	setAttr ".o" yes;
createNode transform -n "Forge_BevelPrototype";
	rename -uid "F108F174-46A6-4EF8-5846-018571689EC6";
	setAttr ".t" -type "double3" 3 0 2 ;
createNode mesh -n "Forge_BevelPrototypeShape" -p "Forge_BevelPrototype";
	rename -uid "F58C9A6A-4481-E89F-4478-AC8347669389";
	setAttr -k off ".v";
	setAttr ".vir" yes;
	setAttr ".vif" yes;
	setAttr -s 6 ".gtag";
	setAttr ".gtag[0].gtagnm" -type "string" "back";
	setAttr ".gtag[0].gtagcmp" -type "componentList" 1 "f[2]";
	setAttr ".gtag[1].gtagnm" -type "string" "bottom";
	setAttr ".gtag[1].gtagcmp" -type "componentList" 2 "f[3]" "f[5]";
	setAttr ".gtag[2].gtagnm" -type "string" "front";
	setAttr ".gtag[2].gtagcmp" -type "componentList" 2 "f[0]" "f[4]";
	setAttr ".gtag[3].gtagnm" -type "string" "left";
	setAttr ".gtag[3].gtagcmp" -type "componentList" 1 "f[6]";
	setAttr ".gtag[4].gtagnm" -type "string" "right";
	setAttr ".gtag[4].gtagcmp" -type "componentList" 1 "f[7]";
	setAttr ".gtag[5].gtagnm" -type "string" "top";
	setAttr ".gtag[5].gtagcmp" -type "componentList" 1 "f[1]";
	setAttr ".uvst[0].uvsn" -type "string" "map1";
	setAttr -s 36 ".uvst[0].uvsp[0:35]" -type "float2" 0.33000001 0.25 0.66333336
		 0.25 0.33000001 0.5 0.66333336 0.5 0.33000001 0.75 0.66333336 0.75 0.33000001 0.875
		 0.33000001 0.125 0.66333336 0.875 0.66333336 0.125 0.33000001 0.1249875 0.66333336
		 0.1249875 0.66333336 0.25 0.33000001 0.25 0.33000001 0.75 0.66333336 0.75 0.66333336
		 0.87501252 0.33000001 0.87501252 0.33000001 0.1249875 0.66333336 0.1249875 0.33000001
		 0.87501252 0.66333336 0.87501252 0.33000001 0.25 0 0.25 0 0 0.16501653 0 0.33000001
		 0.1249875 0.83164984 0 1 0 1 0.25 0.66333336 0.25 0.66333336 0.1249875 0.33000001
		 0 0.33000001 1 0.66333336 1 0.66333336 0;
	setAttr ".cuvs" -type "string" "map1";
	setAttr ".dcc" -type "string" "Diffuse";
	setAttr ".covm[0]"  0 1 1;
	setAttr ".cdvm[0]"  0 1 1;
	setAttr -s 12 ".vt[0:11]"  -0.5 0.5 0.5 0.5 0.5 0.5 -0.5 0.5 -0.5 0.5 0.5 -0.5
		 -0.5 -0.5 -0.5 0.5 -0.5 -0.5 -0.5 -0.5 4.9999999e-05 -0.5 -0.35356805 0.35356805
		 -0.5 -4.9999999e-05 0.5 0.5 -0.5 4.9999999e-05 0.5 -4.9999999e-05 0.5 0.5 -0.35356805 0.35356805;
	setAttr -s 18 ".ed[0:17]"  0 1 0 2 3 0 4 5 0 0 2 0 1 3 0 2 4 0 3 5 0
		 4 6 0 5 9 0 8 0 0 10 1 0 8 10 0 9 6 0 8 7 0 7 11 0 11 10 0 7 6 0 9 11 0;
	setAttr -s 8 -ch 36 ".fc[0:7]" -type "polyFaces" 
		f 4 11 10 -1 -10
		mu 0 4 18 31 30 13
		f 4 0 4 -2 -4
		mu 0 4 13 30 3 2
		f 4 1 6 -3 -6
		mu 0 4 2 3 15 4
		f 4 2 8 12 -8
		mu 0 4 4 15 21 17
		f 4 13 14 15 -12
		mu 0 4 18 32 35 31
		f 4 16 -13 17 -15
		mu 0 4 33 17 21 34
		f 6 3 5 7 -17 -14 9
		mu 0 6 13 23 24 25 32 18
		f 6 -9 -7 -5 -11 -16 -18
		mu 0 6 27 28 29 30 31 35;
	setAttr ".cd" -type "dataPolyComponent" Index_Data Edge 0 ;
	setAttr ".cvd" -type "dataPolyComponent" Index_Data Vertex 0 ;
	setAttr ".pd[0]" -type "dataPolyComponent" Index_Data UV 0 ;
	setAttr ".hfd" -type "dataPolyComponent" Index_Data Face 0 ;
	setAttr ".ndt" 0;
createNode lightLinker -s -n "lightLinker1";
	rename -uid "6C42E6B4-45E6-17F6-ACF7-23A55499E4A2";
	setAttr -s 3 ".lnk";
	setAttr -s 3 ".slnk";
createNode displayLayerManager -n "layerManager";
	rename -uid "8F816816-42FA-5187-00A7-12B0B06B27FA";
createNode displayLayer -n "defaultLayer";
	rename -uid "BA9ACCAD-433F-2257-3975-E8BE04794D93";
	setAttr ".ufem" -type "stringArray" 0  ;
createNode renderLayerManager -n "renderLayerManager";
	rename -uid "72B938F1-4E67-9FBA-CB50-11919C8C0629";
createNode renderLayer -n "defaultRenderLayer";
	rename -uid "6874F15C-454F-813E-6C32-3B9E4DE5FB6D";
	setAttr ".g" yes;
createNode shadingEngine -n "Prototype_SG";
	rename -uid "A003A19D-4E8E-EF99-0AA6-A289B55EB048";
	setAttr ".ihi" 0;
	setAttr ".ro" yes;
createNode materialInfo -n "materialInfo1";
	rename -uid "C4ADBCFC-439F-77E5-07A3-32BCD6EFF5C8";
createNode lambert -n "Prototype_mat";
	rename -uid "997BDF44-49D1-9F20-D253-87BF781AA43E";
createNode script -n "uiConfigurationScriptNode";
	rename -uid "6709ECDC-4D9A-A2CD-BEB1-87B069D97F7B";
	setAttr ".b" -type "string" "// Maya Mel UI Configuration File.\n// No UI generated in batch mode.\n";
	setAttr ".st" 3;
createNode script -n "sceneConfigurationScriptNode";
	rename -uid "854E4DF4-4926-CCC8-D4C9-B1A3775DC097";
	setAttr ".b" -type "string" "playbackOptions -min 1 -max 120 -ast 1 -aet 200 ";
	setAttr ".st" 6;
select -ne :time1;
	setAttr ".o" 1;
	setAttr ".unw" 1;
select -ne :hardwareRenderingGlobals;
	setAttr ".otfna" -type "stringArray" 22 "NURBS Curves" "NURBS Surfaces" "Polygons" "Subdiv Surface" "Particles" "Particle Instance" "Fluids" "Strokes" "Image Planes" "UI" "Lights" "Cameras" "Locators" "Joints" "IK Handles" "Deformers" "Motion Trails" "Components" "Hair Systems" "Follicles" "Misc. UI" "Ornaments"  ;
	setAttr ".otfva" -type "Int32Array" 22 0 1 1 1 1 1
		 1 1 1 0 0 0 0 0 0 0 0 0
		 0 0 0 0 ;
	setAttr ".fprt" yes;
	setAttr ".rtfm" 1;
select -ne :renderPartition;
	setAttr -s 3 ".st";
select -ne :renderGlobalsList1;
select -ne :defaultShaderList1;
	setAttr -s 7 ".s";
select -ne :postProcessList1;
	setAttr -s 2 ".p";
select -ne :defaultRenderingList1;
select -ne :standardSurface1;
	setAttr ".bc" -type "float3" 0.40000001 0.40000001 0.40000001 ;
	setAttr ".sr" 0.5;
select -ne :openPBR_shader1;
	setAttr ".bc" -type "float3" 0.40000001 0.40000001 0.40000001 ;
	setAttr ".sr" 0.5;
select -ne :initialShadingGroup;
	setAttr ".ro" yes;
select -ne :initialParticleSE;
	setAttr ".ro" yes;
select -ne :defaultRenderGlobals;
	addAttr -ci true -h true -sn "dss" -ln "defaultSurfaceShader" -dt "string";
	setAttr ".dss" -type "string" "openPBR_shader1";
select -ne :defaultResolution;
	setAttr ".pa" 1;
select -ne :defaultColorMgtGlobals;
	setAttr ".cfe" yes;
	setAttr ".cfp" -type "string" "<MAYA_RESOURCES>/OCIO-configs/Maya2022-default/config.ocio";
	setAttr ".vtn" -type "string" "ACES 1.0 SDR-video (sRGB)";
	setAttr ".vn" -type "string" "ACES 1.0 SDR-video";
	setAttr ".dn" -type "string" "sRGB";
	setAttr ".wsn" -type "string" "ACEScg";
	setAttr ".otn" -type "string" "ACES 1.0 SDR-video (sRGB)";
	setAttr ".potn" -type "string" "ACES 1.0 SDR-video (sRGB)";
select -ne :hardwareRenderGlobals;
	setAttr ".ctrs" 256;
	setAttr ".btrs" 512;
relationship "link" ":lightLinker1" ":initialShadingGroup.message" ":defaultLightSet.message";
relationship "link" ":lightLinker1" ":initialParticleSE.message" ":defaultLightSet.message";
relationship "link" ":lightLinker1" "Prototype_SG.message" ":defaultLightSet.message";
relationship "shadowLink" ":lightLinker1" ":initialShadingGroup.message" ":defaultLightSet.message";
relationship "shadowLink" ":lightLinker1" ":initialParticleSE.message" ":defaultLightSet.message";
relationship "shadowLink" ":lightLinker1" "Prototype_SG.message" ":defaultLightSet.message";
connectAttr "layerManager.dli[0]" "defaultLayer.id";
connectAttr "renderLayerManager.rlmi[0]" "defaultRenderLayer.rlid";
connectAttr "Prototype_mat.oc" "Prototype_SG.ss";
connectAttr "Forge_BevelPrototypeShape.iog" "Prototype_SG.dsm" -na;
connectAttr "Prototype_SG.msg" "materialInfo1.sg";
connectAttr "Prototype_SG.pa" ":renderPartition.st" -na;
connectAttr "Prototype_mat.msg" ":defaultShaderList1.s" -na;
connectAttr "defaultRenderLayer.msg" ":defaultRenderingList1.r" -na;
// End of forge-write-staging.ma
