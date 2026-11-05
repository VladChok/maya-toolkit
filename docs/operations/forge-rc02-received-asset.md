# Inspect a Mesh Scout upload with the external FORGE RC02 launcher

Use this route for an authorized static GLB that the paired Mesh Scout receiver has preserved locally. The operator chooses the receiver root, Maya host configuration, candidate revision and approval policy. Page content supplies asset bytes only.

## Receive and inspect

1. Start the existing paired receiver in an approved QA environment. In Mesh Scout select the actual downloadable GLB and the Maya target. Record the completed job UUID, the SHA-256 of the receiver's receipt and the independent source SHA-256. Keep the entire receiver job in its original directory.
2. Start the external launcher using the controller and QA profile created by the [installer procedure](../../tools/forge_install/README.md). Supply the trusted receiver root, its UUID and both pins. For an inspection with no pivot correction select `keep`. Add `--preserve` only for an asset supported by that policy.

```powershell
& $Controller -I -B $Launcher inspect-received $ImportsRoot $ReceiverUUID --receipt-sha256 $ReceiptSHA --source-sha256 $SourceSHA --pivot-strategy keep
```

3. Record the **new FORGE job ID**. Review import status, issue list, suggested actions and the contact sheet. An FBX fidelity warning from the first receiver remains in its receipt. FORGE checks the pinned original GLB independently.
4. For `READY_TO_EXPORT`, export and copy the entire delivery to its final location. Obtain the manifest pin from the trusted producer record independently of the new copy. Reopen the delivery before handing the review scene to the artist.

```powershell
& $Controller -I -B $Launcher export $ForgeJob
& $Controller -I -B $Launcher verify $MovedDelivery --manifest-sha256 $DeliverySHA
& $Controller -I -B $Launcher open-copy $MovedDelivery --manifest-sha256 $DeliverySHA
```

Keep the texture directory at its verified location. After moving the package, run both checks again to obtain a new review scene. For `AWAITING_APPROVAL`, give the owner the exact job, operation and digest. Execute a repair only after approval for that job. On `HOLD`, preserve the diagnostic reason. Job rollback uses `rollback $ForgeJob`. Launcher removal uses the original copy and runtime lock pins.

## P12 verification boundary

The tested integration commit was `97c1770a46f659db17b545872b1072d490d6a5e1`. Google Chrome ran the installed Mesh Scout extension in a disposable profile. The regular Maya transfer completed through an independently paired QA instance of the installed receiver. A closed loopback test fixture routed the extension's fixed destination to that instance. The working receiver remained on its own port. FORGE then inspected, exported and reopened the original static calibration asset. The received asset required zero repair operations. An incorrect receipt pin produced `HOLD_RECEIPT_DIGEST`.

This covers the explicitly selected GLB, installed extension cohort and QA host used in that run. WebGL reconstruction, a later browser branch and production-profile installation require their own checks. An artist's visual decision, approval of a repair plan, merge authorization and permission to use a working Maya profile are four separate records.
