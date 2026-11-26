"""Small records shared by offline tests."""

HASH = "a" * 64
NOW = "2026-11-26T12:00:00Z"

def record(kind, **fields):
    return {
        "kind": kind, "schemaVersion": "0.1.0", "id": kind + "-test",
        "projectId": "pilot", "changeId": "change-1", **fields,
    }

def reference(kind):
    return {"kind": kind, "id": kind + "-test", "sha256": HASH}

def records():
    command = {
        "id": "unit", "executableSha256": HASH, "argv": ["python", "-m", "unittest"],
        "cwd": ".", "envKeys": [], "timeoutMs": 1000,
    }
    check = {"id": "check1", "criterionId": "C1", "commandIds": ["unit"], "expectedResult": "OK"}
    snapshot = reference("ProjectSnapshot")
    scope = {"operations": ["run-check"], "targets": ["unit"]}
    file = {"path": "src/worker.py", "sha256": HASH}
    policy = {"floor": "Fast", "requiredSensorIds": ["S-PLAN"],
              "authorizedIssuerIds": ["owner"], "commandCatalog": [command]}
    return [
        record("Requirement", statement="Record the result.", criteria=[{"id": "C1", "expected": "Result"}]),
        record("Plan", requirements=reference("RequirementSet"), baseline=snapshot, writePaths=["src/worker.py"],
               tasks=[{"id": "T1", "phaseIndex": 1, "description": "Record it", "dependsOn": [],
                       "criteria": ["C1"], "commandIds": ["unit"]}], checks=[check]),
        record("Authorization", phase="execution", decision="granted", issuerId="owner", requestId="request-1",
               epoch=1, issuedAt=NOW, expiresAt="2026-11-26T13:00:00Z", scope=scope, bindings=[snapshot]),
        record("Evidence", type="sensor", attemptId="attempt-1", producerId="collector", startedAt=NOW,
               finishedAt=NOW, inputs=[snapshot], report={"sensorId": "S-PLAN", "expectedIds": ["C1"],
                       "evaluatedIds": ["C1"], "findings": [], "verdict": "PASS"}),
        record("RiskAssessment", epoch=1, checkpoint="planning", policy=reference("Policy"), inputs=[snapshot],
               signals=[{"ruleId": "scope", "outcome": "clear", "floor": "Fast", "observedIn": [snapshot]}],
               level="Fast", blocking=False),
        record("StateTransition", eventId="init-1", sequence=1, previousSha256=None, epoch=1, event="INIT",
               to="DRAFT", actorId="control", at=NOW, refs=[], **{"from": None}),
        record("RequirementSet", requirements=[reference("Requirement")]),
        record("ProjectSnapshot", repositoryId="repo", baseCommit="b"*40, headCommit="b"*40,
               inventoryPolicySha256=HASH, entries=[{**file, "mode": "100644"}]),
        record("Policy", **policy, corePolicySha256=HASH, projectPolicySha256=HASH,
               rules=[{"id": "scope", "evaluatorId": "scope-eval", "configSha256": HASH, "floor": "Fast",
                       "required": True, "phases": ["execution"]}]),
        record("ScopedPolicy", **policy, phase="execution", scope=scope, ruleDigests=[HASH]),
        record("DecisionSet", entries=[]),
        record("GuidanceBundle", sourceRevision="draft", components=[file]),
        record("SensorBundle", sourceRevision="draft", files=[file],
               sensors=[{"id": "S-PLAN", "entryPath": file["path"], "configSha256": HASH}]),
        record("Toolchain", platform="windows-powershell", isolationBackend="hyper-v", guestImageSha256=HASH,
               runnerSha256=HASH, isolationProfileSha256=HASH,
               binaries=[{"id": "python", "sha256": HASH}], environment=[]),
        record("CommandLog", attemptId="attempt-1", stdout={"bytes": 0, "complete": True, "sha256": HASH},
               stderr=None),
        record("CheckSet", plan=reference("Plan"), checks=[check]),
        record("EvidenceSet", snapshot=snapshot, checkSet=reference("CheckSet"),
               checks=[{"checkId": "check1", "evidence": [reference("Evidence")]}],
               sensorEvidence=[reference("Evidence")]),
        record("ReleaseManifest", action="export-local", destinationId="test", destinationBindingSha256=HASH,
               expectedDestinationSha256=None, artifactSha256=HASH, snapshot=snapshot,
               evidenceSet=reference("EvidenceSet")),
    ]
