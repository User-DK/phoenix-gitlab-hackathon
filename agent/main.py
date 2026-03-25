"""
PHOENIX Agent — Main Orchestrator
Entry point for the self-healing infrastructure agent.
Wires all 7 phases together into a complete pipeline.

Usage:
  python -m agent.main --project-root /path/to/project [--demo]
  
The --demo flag uses simulated chaos results for demos without Docker.
"""
import os
import sys
import json
import logging
import argparse
from datetime import datetime

# Setup path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.phases.context_assembler import ContextAssembler
from agent.phases.chaos_runner import ChaosRunner
from agent.phases.claude_reasoner import ClaudeReasoner
from agent.phases.code_writer import CodeWriter
from agent.phases.validator import Validator
from agent.phases.mr_creator import MRCreatorPhase

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("phoenix")


def run_phoenix(project_root: str, demo_mode: bool = False):
    """Run the full PHOENIX pipeline."""
    
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   🦅 PHOENIX — Self-Healing Infrastructure Agent             ║
║                                                              ║
║   Break → Observe → Understand → Fix → Prove                ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    start_time = datetime.now()
    logger.info(f"PHOENIX starting — project: {project_root}")
    logger.info(f"Mode: {'DEMO (simulated chaos)' if demo_mode else 'LIVE (Docker + Toxiproxy)'}")
    
    # ═══════════════════════════════════════════════════════════
    # Phase 1: Context Assembly
    # ═══════════════════════════════════════════════════════════
    print("\n━━━ Phase 1: Context Assembly ━━━")
    assembler = ContextAssembler(project_root)
    context = assembler.assemble()
    
    print(f"  ✓ Service topology: {len(context.service_topology)} services")
    print(f"  ✓ Frameworks detected: {context.frameworks}")
    print(f"  ✓ Existing patterns: {len(context.existing_patterns)}")
    print(f"  ✓ Vulnerabilities found: {len(context.vulnerabilities)}")
    
    # ═══════════════════════════════════════════════════════════
    # Phase 2: Chaos Injection
    # ═══════════════════════════════════════════════════════════
    print("\n━━━ Phase 2: Chaos Injection ━━━")
    
    if demo_mode:
        runner = ChaosRunner()
        signatures = runner.generate_simulated_signatures()
        print(f"  ✓ Simulated {len(signatures)} chaos scenarios")
    else:
        runner = ChaosRunner()
        signatures = runner.run_scenarios(context.phoenix_config)
        print(f"  ✓ Ran {len(signatures)} live chaos scenarios")
    
    for sig in signatures:
        print(f"  → {sig.service}: {sig.failure_mode} "
              f"(error rate: {sig.error_rate_peak})")
    
    # ═══════════════════════════════════════════════════════════
    # Phase 3-4: Claude Reasoning
    # ═══════════════════════════════════════════════════════════
    print("\n━━━ Phase 3-4: AI Analysis ━━━")
    reasoner = ClaudeReasoner()
    
    # Step A: Failure interpretation
    findings = reasoner.interpret_failures(signatures)
    print(f"  ✓ Step A: {len(findings)} root causes identified")
    
    # Step B: Remediation planning
    plans = reasoner.plan_remediation(findings, {"framework": "python-fastapi"})
    print(f"  ✓ Step B: {len(plans)} remediation plans created")
    
    for plan in plans:
        print(f"  → [{plan['severity'].upper()}] {plan['title']}")
        print(f"    Fix: {plan['fix_type']} in {plan['file']}")
    
    # ═══════════════════════════════════════════════════════════
    # Phase 5: Code Generation
    # ═══════════════════════════════════════════════════════════
    print("\n━━━ Phase 5: Code Generation ━━━")
    writer = CodeWriter()
    fixes = writer.generate_all_fixes(plans)
    
    print(f"  ✓ Generated {len(fixes['fixes'])} code fixes")
    print(f"  ✓ Generated {len(fixes['tests'])} chaos regression tests")
    print(f"  ✓ New dependencies: {fixes['new_requirements']}")
    
    # ═══════════════════════════════════════════════════════════
    # Phase 6: Validation
    # ═══════════════════════════════════════════════════════════
    print("\n━━━ Phase 6: Validation ━━━")
    validator = Validator(context.thresholds)
    validation_results = validator.validate_fixes(plans, fixes)
    
    passed = sum(1 for v in validation_results if v["passed"])
    print(f"  ✓ Validation: {passed}/{len(validation_results)} fixes passed")
    for v in validation_results:
        status = "✅" if v["passed"] else "⚠️"
        print(f"  {status} {v['scenario']}: {v['before']} → {v['after']}")
    
    # ═══════════════════════════════════════════════════════════
    # Phase 7: MR Creation
    # ═══════════════════════════════════════════════════════════
    print("\n━━━ Phase 7: MR Creation ━━━")
    mr_phase = MRCreatorPhase(config=context.phoenix_config)
    mr_data = mr_phase.create_mr(
        findings=findings,
        plans=plans,
        fixes=fixes,
        validation_results=validation_results
    )
    
    print(f"  ✓ MR Title: {mr_data['title']}")
    print(f"  ✓ Branch: {mr_data['source_branch']}")
    print(f"  ✓ Labels: {mr_data['labels']}")
    
    # ═══════════════════════════════════════════════════════════
    # Output
    # ═══════════════════════════════════════════════════════════
    elapsed = (datetime.now() - start_time).total_seconds()
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║  🦅 PHOENIX Run Complete                                     ║
║                                                              ║
║  Duration: {elapsed:.1f}s                                           ║
║  Findings: {len(findings)}                                              ║
║  Fixes: {len(fixes['fixes'])} generated, {passed}/{len(validation_results)} validated                       ║
║  Tests: {len(fixes['tests'])} chaos regression tests                     ║
║  MR: Ready for review                                        ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Write MR description to file for review
    output_dir = os.path.join(project_root, "output")
    os.makedirs(output_dir, exist_ok=True)
    
    mr_file = os.path.join(output_dir, "phoenix_mr_description.md")
    with open(mr_file, 'w', encoding='utf-8') as f:
        f.write(mr_data['description'])
    print(f"  📄 MR description written to: {mr_file}")
    
    # Write fixes
    for fix in fixes['fixes']:
        fix_file = os.path.join(output_dir, f"fix_{fix['finding_id']}.py")
        with open(fix_file, 'w', encoding='utf-8') as f:
            f.write(f"# {fix['imports']}\n\n{fix['code']}")
        print(f"  📄 Fix written to: {fix_file}")
    
    # Write tests
    for test in fixes['tests']:
        test_dir = os.path.join(output_dir, "tests", "chaos")
        os.makedirs(test_dir, exist_ok=True)
        test_file = os.path.join(test_dir, os.path.basename(test['file']))
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write(test['content'])
        print(f"  📄 Test written to: {test_file}")
    
    return mr_data


def main():
    parser = argparse.ArgumentParser(description="PHOENIX Self-Healing Infrastructure Agent")
    parser.add_argument("--project-root", type=str, default=".",
                       help="Root directory of the project to analyze")
    parser.add_argument("--demo", action="store_true",
                       help="Run in demo mode with simulated chaos results")
    args = parser.parse_args()
    
    project_root = os.path.abspath(args.project_root)
    run_phoenix(project_root, demo_mode=args.demo)


if __name__ == "__main__":
    main()
