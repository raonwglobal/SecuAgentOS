from runtime.agent.audit import AuditLog
from runtime.agent.autonomy import AutonomyLevel, AutonomyPolicy
from runtime.agent.intelligence import ActionProposal, IntelligenceLoop, LoopStage

def test_intelligence_loop_can_use_persistent_audit_sink(tmp_path):
    log = AuditLog(tmp_path / "agent-audit.jsonl")
    loop = IntelligenceLoop(
        policy=AutonomyPolicy(AutonomyLevel.LOW_RISK_AUTOMATION),
        observe=lambda subject: {"subject": subject},
        analyze=lambda observation: observation,
        plan=lambda analysis: ActionProposal("alert.create", analysis["subject"]),
        execute=lambda proposal: {"created": proposal.target},
        verify=lambda proposal, output: output.get("created") == proposal.target,
        audit=log.append,
    )
    result = loop.run("test-host")
    assert result.stage is LoopStage.COMPLETE and result.verified
    assert log.verify() != "0" * 64
    lines = (tmp_path / "agent-audit.jsonl").read_text().splitlines()
    assert [__import__("json").loads(line)["stage"] for line in lines] == ["AUTHORIZE", "VERIFY"]
