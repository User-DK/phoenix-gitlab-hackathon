"""
PHOENIX Phase 5: Code Writer
Generates resilience fixes using templates and Claude guidance.
"""
import os
import logging
from typing import List, Dict, Any

logger = logging.getLogger("phoenix.phases.code_writer")

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.tools.fix_writer import FixWriterTool
from agent.tools.test_writer import TestWriterTool


class CodeWriter:
    """Phase 5: Generate fixes and tests from remediation plan."""
    
    def __init__(self):
        self.fix_writer = FixWriterTool()
        self.test_writer = TestWriterTool()
    
    def generate_all_fixes(self, plans: List[Dict], context: dict = None) -> Dict[str, Any]:
        """Generate code fixes and tests for all remediation plans."""
        logger.info(f"Phase 5: Generating {len(plans)} fixes")
        
        result = {
            "fixes": [],
            "tests": [],
            "new_requirements": [],
            "changes_summary": []
        }
        
        for plan in plans:
            fix = self.fix_writer.generate_fix(
                fix_type=plan.get("fix_type", "timeout"),
                framework=plan.get("framework", "python-fastapi"),
                target_function=plan.get("function", "unknown"),
                file_path=plan.get("file", ""),
                parameters=plan.get("parameters", {}),
            )
            
            result["fixes"].append({
                "finding_id": plan.get("id"),
                "file": plan.get("file"),
                "fix_type": plan.get("fix_type"),
                "imports": fix["imports"],
                "code": fix["code"],
            })
            result["new_requirements"].extend(fix.get("requirements", []))
            result["changes_summary"].append({
                "file": plan.get("file", ""),
                "type": f"Add {plan.get('fix_type', 'resilience pattern')}",
                "lines": f"+{len(fix['code'].splitlines())} / -4"
            })
            
            # Generate test
            test_content = self.test_writer.generate_test(
                service_name=plan.get("file", "service"),
                scenario_name=plan.get("scenario", "chaos"),
                fix_type=plan.get("fix_type", "resilience"),
                expected_behavior=plan.get("recommendation", "handles failure"),
                parameters=plan.get("parameters", {})
            )
            result["tests"].append({
                "finding_id": plan.get("id"),
                "file": f"tests/chaos/test_{plan.get('id', 'unknown').lower()}_resilience.py",
                "content": test_content,
            })
        
        # Add test file to changes summary
        for test in result["tests"]:
            result["changes_summary"].append({
                "file": test["file"],
                "type": "New chaos regression tests",
                "lines": f"+{len(test['content'].splitlines())} / 0"
            })
        
        # Deduplicate requirements
        result["new_requirements"] = list(set(result["new_requirements"]))
        if result["new_requirements"]:
            result["changes_summary"].append({
                "file": "requirements.txt",
                "type": "Add resilience dependencies",
                "lines": f"+{len(result['new_requirements'])} / 0"
            })
        
        logger.info(f"Generated {len(result['fixes'])} fixes, {len(result['tests'])} tests")
        return result
