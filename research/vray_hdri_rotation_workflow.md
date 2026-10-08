# V-Ray for Maya — HDRI rotation workflow (historical note)

**Classification:** historical workflow note from project discussions; not recovered Maya script and not retested in the current environment.

## Scene graph recipe
1. Create/use a `VRayLightDome` and the appropriate `VRayPlaceEnvTex` placement node.
2. On `VRayPlaceEnvTex`, enable **Use transform**.
3. Connect the dome light's `worldMatrix` output to the placement node's `transform` input (use appropriate array element as exposed by Maya).
4. Rotate the Dome Light about **Y** to rotate the HDRI.
5. Confirm behavior in V-Ray IPR/render for the installed version before automating.

## Caveats
The node and plug labels here are from an earlier user-confirmed workflow, not a fresh programmatic inspection. V-Ray versions and node setups differ; use Hypershade / Node Editor to validate precise plug names before any script implementation.

## Status
`WORKFLOW_NOTE`; **not a verified current script**. No scene file or automatic command implementation imported.
