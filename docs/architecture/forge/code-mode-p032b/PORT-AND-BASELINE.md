# P03.2b · Disposable Maya 2026.3

The test uses licensed Maya 26.3.0.3310 (API 20260300), in a private copy of the runtime. The executable and licensing libraries in the copy retain their vendor bytes. No part of this runtime is redistributed. The source package includes only the QA harness and the transformations for two command-port settings in that copy.

## Port ownership and startup

Four historical P03.2a netstat observations associate the loopback listener on 50007 with the owned Maya PID. The pinned executable contains both Autodesk default-port option names and the startup command. SharedUI.dll invokes the vendor CommandPort module. For a named Windows port, that module calls ServerRegistryMMap.registerServer, whose allocator starts at 50007 and can choose a higher number. The original P03.2a monitor only checked four known numbers. There is no historical per-call stack for the two early preflight incidents.

The first P03.2b GUI failed before fixture creation because the previous QA call to the MEL command wrapper with listPorts=True entered the open path. The disposable deny-only implementation returned its sentinel. The harness now calls the original vendor listCommandPorts function directly and retains PID-wide TCP listener observation. This identifies an additional possible cause of the two P03.2a smoke incidents. The startup preference, script-wrapper behaviour and native socket ownership are distinct observations.

Each fresh launch verifies vendor pins, an OFF compiled-default input in the private startup MEL, the unconditional return in the private Python open function, absence of competing bytecode, and a Python audit hook loaded before GUI bootstrap. The hook rejects bind by default. A native P04 wire run can grant a single bind to the actual P04 server socket on loopback port zero. The assigned port is recorded before listen. The monitor refuses other owned listeners, including alternate Windows allocation ports. No command-port client is used. Bootstrap queries the actual imported module, hook, loaded plugin/module names and the native port registry. The profile, project and temp directory are fresh per run. Normal Autodesk licensing remains in use. Monitor sampling cannot exclude an arbitrary transient native socket between samples, and the Python hook does not control non-Python networking.

The process worker waits for a GO message before starting Maya. Its entire tree enters the existing P04 kill-on-close Job Object first. Eight processes and 8 GiB are allowed. The controller closes its own job and checks the original Maya PIDs and their listeners. Licensed runtime binaries and generated fixture/profile files are excluded from reviewer archives.

Autodesk recommends turning off the default port in the Applications preferences. The present experiment adds a guard in its disposable copy because its earlier preference-only runs were inconsistent. [Autodesk advisory](https://www.autodesk.com/trust/security-advisories/adsk-sa-2025-0008)

## Captured baseline differences

In ui-rich-3, events first recorded the appearance of four solver nodes (hikSolver, ikRPsolver, ikSCsolver and ikSplineSolver), their attributes and IK connections. The next change added shader and texture attributes such as aiOverride and aiAutoTx. Four original callback reads ran. Then ikSystem.handleGroupsListDirtyFlag changed from true to false and ikSystem.handleGroupsListSortedFlag changed from false to true. The pending read failed validation. The exact field of the original P03.2a incident cannot be reconstructed from its single snapshot.

The fixture admission now waits for those IK flags to reach their observed ready state plus at least three equal complete snapshots on distinct original timer ticks spanning three seconds. Pre-dispatch and post-read checks still compare the entire original oracle. There is no field exclusion, grace period during dispatch or automatic rebaseline. This settling rule is specific to this synthetic fixture.

The UI fixture includes mesh points/topology/normals, UVs, shader assignments, texture pins, animation and tangents, references/edits, node identities/connections, scalar plug values, selection, time, units and dirty state. The new run covers a typed string-array attribute on an already loaded vendor IK plug-in node. Opaque plugin internals, transient changes between samples and arbitrary third-party scenes remain outside this oracle.
