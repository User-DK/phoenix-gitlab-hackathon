"""
PHOENIX Tool: Service Topology
Extracts service dependency graph from Docker Compose / K8s manifests.

GitLab Duo Tool Registration:
  Name: service_topology
  Description: Extracts service dependency graph
  Implementation: Parses docker-compose, k8s manifests, service mesh config
"""
import os
import re
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

logger = logging.getLogger("phoenix.tools.service_topology")

# Try to import yaml, fall back to basic parsing
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False
    logger.warning("PyYAML not installed — using basic YAML parsing")


@dataclass
class ServiceNode:
    """A service in the topology graph."""
    name: str
    ports: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    environment: Dict[str, str] = field(default_factory=dict)
    image: str = ""
    health_endpoint: str = "/health"


@dataclass
class ServiceTopology:
    """Complete service dependency graph."""
    services: Dict[str, ServiceNode] = field(default_factory=dict)
    
    @property
    def dependency_graph(self) -> Dict[str, List[str]]:
        """Return adjacency list of service dependencies."""
        return {name: node.dependencies for name, node in self.services.items()}
    
    def get_upstream_services(self, service_name: str) -> List[str]:
        """Get services that depend on the given service."""
        return [
            name for name, node in self.services.items()
            if service_name in node.dependencies
        ]
    
    def get_blast_radius(self, failing_service: str) -> List[str]:
        """Get all services affected if the given service fails (transitive)."""
        affected = set()
        to_check = [failing_service]
        
        while to_check:
            current = to_check.pop()
            upstreams = self.get_upstream_services(current)
            for upstream in upstreams:
                if upstream not in affected:
                    affected.add(upstream)
                    to_check.append(upstream)
        
        return list(affected)


class ServiceTopologyTool:
    """
    Extracts service topology from infrastructure config files.
    
    Supports:
    - Docker Compose files (docker-compose.yml)
    - Environment variable parsing (to detect service URLs)
    """
    
    def extract_topology(self, project_root: str) -> ServiceTopology:
        """
        Extract service topology from the project.
        
        Looks for docker-compose.yml, docker-compose.yaml, or 
        docker-compose.*.yml files.
        """
        topology = ServiceTopology()
        
        # Find docker-compose files
        compose_files = self._find_compose_files(project_root)
        
        for compose_file in compose_files:
            logger.info(f"Parsing topology from: {compose_file}")
            self._parse_compose_file(compose_file, topology)
        
        # Enrich with environment variable analysis
        self._analyze_env_dependencies(topology)
        
        logger.info(f"Topology extracted: {len(topology.services)} services")
        for name, node in topology.services.items():
            logger.info(f"  {name} -> depends on: {node.dependencies}")
        
        return topology
    
    def _find_compose_files(self, root: str) -> List[str]:
        """Find Docker Compose files in the project."""
        files = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in {'.git', 'node_modules', '__pycache__'}]
            for f in filenames:
                if f.startswith('docker-compose') and f.endswith(('.yml', '.yaml')):
                    files.append(os.path.join(dirpath, f))
        return files
    
    def _parse_compose_file(self, filepath: str, topology: ServiceTopology):
        """Parse a docker-compose file to extract services and dependencies."""
        try:
            with open(filepath, 'r') as f:
                content = f.read()
            
            if HAS_YAML:
                data = yaml.safe_load(content)
            else:
                data = self._basic_yaml_parse(content)
            
            if not data or 'services' not in data:
                return
            
            for service_name, service_config in data.get('services', {}).items():
                if not isinstance(service_config, dict):
                    continue
                
                node = ServiceNode(name=service_name)
                
                # Extract ports
                ports = service_config.get('ports', [])
                node.ports = [str(p) for p in ports]
                
                # Extract image
                node.image = service_config.get('image', '')
                
                # Extract explicit dependencies
                depends_on = service_config.get('depends_on', [])
                if isinstance(depends_on, list):
                    node.dependencies = depends_on
                elif isinstance(depends_on, dict):
                    node.dependencies = list(depends_on.keys())
                
                # Extract environment variables
                env = service_config.get('environment', [])
                if isinstance(env, list):
                    for item in env:
                        if '=' in str(item):
                            key, value = str(item).split('=', 1)
                            node.environment[key.strip()] = value.strip()
                elif isinstance(env, dict):
                    node.environment = {str(k): str(v) for k, v in env.items()}
                
                # Extract health endpoint from healthcheck
                healthcheck = service_config.get('healthcheck', {})
                if healthcheck and 'test' in healthcheck:
                    test = healthcheck['test']
                    if isinstance(test, list):
                        test = ' '.join(test)
                    # Try to extract endpoint from curl command
                    match = re.search(r'http://[^/]+(/\S+)', str(test))
                    if match:
                        node.health_endpoint = match.group(1)
                
                topology.services[service_name] = node
        
        except Exception as e:
            logger.error(f"Error parsing {filepath}: {e}")
    
    def _analyze_env_dependencies(self, topology: ServiceTopology):
        """Analyze environment variables to detect service-to-service dependencies."""
        service_names = set(topology.services.keys())
        
        for service_name, node in topology.services.items():
            for env_key, env_value in node.environment.items():
                # Look for service URLs in environment variables
                if '_URL' in env_key or '_HOST' in env_key or '_ENDPOINT' in env_key:
                    for other_service in service_names:
                        if other_service != service_name and other_service in env_value:
                            if other_service not in node.dependencies:
                                node.dependencies.append(other_service)
                                logger.info(
                                    f"Detected dependency: {service_name} -> {other_service} "
                                    f"(via env {env_key})"
                                )
    
    def _basic_yaml_parse(self, content: str) -> dict:
        """Basic YAML parsing fallback when PyYAML is not available."""
        # This is a simplified parser for docker-compose files
        result = {'services': {}}
        current_service = None
        indent_level = 0
        
        for line in content.split('\n'):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            
            leading_spaces = len(line) - len(line.lstrip())
            
            if stripped == 'services:':
                indent_level = 1
                continue
            
            if indent_level >= 1 and leading_spaces == 2 and stripped.endswith(':'):
                current_service = stripped[:-1].strip()
                result['services'][current_service] = {}
                continue
        
        return result
