"""
PHOENIX Phase 1: Context Assembler
Gathers deployment context before chaos testing.
"""
import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger("phoenix.phases.context_assembler")

# Try yaml import
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.tools.resilience_scan import ResilienceScanTool
from agent.tools.service_topology import ServiceTopologyTool


@dataclass
class ContextMap:
    """Complete context for PHOENIX analysis."""
    service_topology: Dict[str, list] = field(default_factory=dict)
    changed_files: list = field(default_factory=list)
    existing_patterns: Dict[str, Any] = field(default_factory=dict)
    vulnerabilities: list = field(default_factory=list)
    frameworks: Dict[str, str] = field(default_factory=dict)
    thresholds: Dict[str, Any] = field(default_factory=dict)
    phoenix_config: Dict[str, Any] = field(default_factory=dict)


class ContextAssembler:
    """Phase 1: Build context map before chaos testing."""
    
    def __init__(self, project_root: str):
        self.project_root = project_root
        self.scan_tool = ResilienceScanTool()
        self.topology_tool = ServiceTopologyTool()
    
    def assemble(self) -> ContextMap:
        """Assemble full context map."""
        ctx = ContextMap()
        
        logger.info("Phase 1: Assembling context...")
        
        # 1. Load PHOENIX config
        ctx.phoenix_config = self._load_config()
        ctx.thresholds = ctx.phoenix_config.get("thresholds", {
            "max_acceptable_error_rate": 0.20,
            "recovery_window_seconds": 30,
            "timeout_budget_ms": 8000
        })
        
        # 2. Extract service topology
        topology = self.topology_tool.extract_topology(self.project_root)
        ctx.service_topology = topology.dependency_graph
        
        # 3. Scan for existing resilience patterns
        scan = self.scan_tool.scan_directory(self.project_root)
        ctx.existing_patterns = {
            p.file_path: {"type": p.pattern_type, "line": p.line_number, "details": p.details}
            for p in scan.patterns_found
        }
        ctx.vulnerabilities = scan.vulnerabilities
        ctx.frameworks = scan.frameworks_detected
        
        logger.info(f"Context assembled: {len(ctx.service_topology)} services, "
                     f"{len(ctx.vulnerabilities)} vulnerabilities found")
        
        return ctx
    
    def _load_config(self) -> dict:
        """Load .gitlab-phoenix.yml configuration."""
        config_path = os.path.join(self.project_root, '.gitlab-phoenix.yml')
        
        if not os.path.exists(config_path):
            logger.warning("No .gitlab-phoenix.yml found, using defaults")
            return {}
        
        try:
            with open(config_path, 'r') as f:
                if HAS_YAML:
                    data = yaml.safe_load(f)
                    return data.get("phoenix", {})
                else:
                    return {}
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            return {}
