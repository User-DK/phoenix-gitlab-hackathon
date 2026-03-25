"""
PHOENIX Tool: Resilience Scan
Scans codebase for existing resilience patterns using AST parsing.

GitLab Duo Tool Registration:
  Name: resilience_scan
  Description: Reads codebase for existing resilience patterns
  Implementation: AST parsing + regex across source files
"""
import ast
import os
import re
import logging
from typing import List, Dict, Any
from dataclasses import dataclass, field

logger = logging.getLogger("phoenix.tools.resilience_scan")


@dataclass
class ResiliencePattern:
    """A detected resilience pattern in the codebase."""
    pattern_type: str  # "timeout", "retry", "circuit_breaker", "bulkhead", "fallback"
    file_path: str
    line_number: int
    details: str
    framework: str = ""


@dataclass  
class ScanResult:
    """Results from scanning a codebase for resilience patterns."""
    patterns_found: List[ResiliencePattern] = field(default_factory=list)
    files_scanned: int = 0
    vulnerabilities: List[Dict[str, Any]] = field(default_factory=list)
    frameworks_detected: Dict[str, str] = field(default_factory=dict)


# Patterns to look for in Python code
PYTHON_PATTERNS = {
    "timeout": [
        r"timeout\s*=",
        r"httpx\.Timeout",
        r"aiohttp\.ClientTimeout",
        r"requests\.get\(.+timeout",
        r"connect_timeout",
        r"read_timeout",
    ],
    "retry": [
        r"@retry",
        r"from tenacity import",
        r"from retrying import",
        r"retry_on_exception",
        r"stop_after_attempt",
        r"wait_exponential",
        r"backoff\.on_exception",
    ],
    "circuit_breaker": [
        r"@circuit",
        r"from circuitbreaker import",
        r"CircuitBreaker",
        r"circuit_breaker",
        r"from pybreaker import",
    ],
    "bulkhead": [
        r"Semaphore",
        r"BoundedSemaphore",
        r"ThreadPoolExecutor\(.+max_workers",
        r"connection_pool_size",
    ],
    "fallback": [
        r"except\s+.*:\s*\n\s+.*return.*default",
        r"fallback",
        r"graceful_degradation",
    ]
}

# Patterns for Node.js
NODE_PATTERNS = {
    "timeout": [
        r"timeout:\s*\d+",
        r"AbortController",
        r"setTimeout",
        r"\.timeout\(",
    ],
    "retry": [
        r"retry",
        r"p-retry",
        r"async-retry",
        r"got\.retry",
        r"axios-retry",
    ],
    "circuit_breaker": [
        r"opossum",
        r"CircuitBreaker",
        r"brakes",
        r"cockatiel",
    ]
}

# Framework detection patterns
FRAMEWORK_PATTERNS = {
    "python-fastapi": [r"from fastapi import", r"FastAPI\("],
    "python-flask": [r"from flask import", r"Flask\(__name__\)"],
    "python-django": [r"from django", r"DJANGO_SETTINGS_MODULE"],
    "python-aiohttp": [r"from aiohttp import", r"aiohttp\.web"],
    "node-express": [r"require\(['\"]express['\"]\)", r"from ['\"]express['\"]"],
    "node-fastify": [r"require\(['\"]fastify['\"]\)", r"from ['\"]fastify['\"]"],
}


class ResilienceScanTool:
    """
    Scans a codebase for existing resilience patterns.
    
    Uses AST parsing for Python files and regex for all languages.
    Identifies: timeouts, retries, circuit breakers, bulkheads, fallbacks.
    Also detects the framework to inform code generation.
    """
    
    def scan_directory(self, directory: str, extensions: List[str] = None) -> ScanResult:
        """
        Scan a directory for resilience patterns.
        
        Args:
            directory: Root directory to scan
            extensions: File extensions to scan (default: ['.py', '.js', '.ts'])
            
        Returns:
            ScanResult with found patterns and vulnerabilities
        """
        if extensions is None:
            extensions = ['.py', '.js', '.ts', '.java']
        
        result = ScanResult()
        
        for root, dirs, files in os.walk(directory):
            # Skip common non-source directories
            dirs[:] = [d for d in dirs if d not in {
                'node_modules', '__pycache__', '.git', 'venv', '.venv',
                'dist', 'build', '.tox', '.mypy_cache'
            }]
            
            for filename in files:
                ext = os.path.splitext(filename)[1]
                if ext not in extensions:
                    continue
                
                filepath = os.path.join(root, filename)
                result.files_scanned += 1
                
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    # Detect framework
                    self._detect_framework(filepath, content, result)
                    
                    # Scan for resilience patterns
                    if ext == '.py':
                        self._scan_python_file(filepath, content, result)
                    elif ext in ('.js', '.ts'):
                        self._scan_node_file(filepath, content, result)
                    
                    # Scan for vulnerabilities (missing patterns)
                    self._find_vulnerabilities(filepath, content, ext, result)
                    
                except Exception as e:
                    logger.warning(f"Error scanning {filepath}: {e}")
        
        logger.info(
            f"Scan complete: {result.files_scanned} files, "
            f"{len(result.patterns_found)} patterns found, "
            f"{len(result.vulnerabilities)} vulnerabilities detected"
        )
        
        return result
    
    def _detect_framework(self, filepath: str, content: str, result: ScanResult):
        """Detect the framework used in a file."""
        for framework, patterns in FRAMEWORK_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, content):
                    service_name = os.path.basename(os.path.dirname(filepath))
                    result.frameworks_detected[service_name] = framework
                    return
    
    def _scan_python_file(self, filepath: str, content: str, result: ScanResult):
        """Scan a Python file for resilience patterns using regex + AST."""
        for pattern_type, regexes in PYTHON_PATTERNS.items():
            for regex in regexes:
                for match in re.finditer(regex, content):
                    line_num = content[:match.start()].count('\n') + 1
                    result.patterns_found.append(ResiliencePattern(
                        pattern_type=pattern_type,
                        file_path=filepath,
                        line_number=line_num,
                        details=match.group(0).strip(),
                        framework="python"
                    ))
        
        # AST analysis for deeper inspection
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                # Check for bare HTTP client calls without timeout
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Attribute):
                        method = node.func.attr
                        if method in ('get', 'post', 'put', 'delete', 'patch'):
                            has_timeout = any(
                                kw.arg == 'timeout' for kw in node.keywords
                            )
                            if not has_timeout:
                                result.vulnerabilities.append({
                                    "type": "missing_timeout",
                                    "file": filepath,
                                    "line": node.lineno,
                                    "description": f"HTTP {method}() call without timeout parameter",
                                    "severity": "high"
                                })
        except SyntaxError:
            pass  # Skip files that can't be parsed
    
    def _scan_node_file(self, filepath: str, content: str, result: ScanResult):
        """Scan a Node.js file for resilience patterns."""
        for pattern_type, regexes in NODE_PATTERNS.items():
            for regex in regexes:
                for match in re.finditer(regex, content):
                    line_num = content[:match.start()].count('\n') + 1
                    result.patterns_found.append(ResiliencePattern(
                        pattern_type=pattern_type,
                        file_path=filepath,
                        line_number=line_num,
                        details=match.group(0).strip(),
                        framework="node"
                    ))
    
    def _find_vulnerabilities(self, filepath: str, content: str, ext: str, result: ScanResult):
        """Find missing resilience patterns (vulnerabilities)."""
        # Check for HTTP client usage without any resilience patterns
        http_patterns = {
            '.py': [
                (r'httpx\.AsyncClient\(\)', "AsyncClient with no timeout configuration"),
                (r'httpx\.Client\(\)', "Client with no timeout configuration"),
                (r'requests\.Session\(\)', "Session with no timeout configuration"),
                (r'aiohttp\.ClientSession\(\)', "ClientSession with no timeout configuration"),
            ],
            '.js': [
                (r'axios\.create\(\{\}\)', "Axios instance with no timeout"),
                (r'fetch\(', "fetch() call — check for timeout/retry"),
            ]
        }
        
        for pattern, desc in http_patterns.get(ext, []):
            for match in re.finditer(pattern, content):
                line_num = content[:match.start()].count('\n') + 1
                result.vulnerabilities.append({
                    "type": "missing_resilience_config",
                    "file": filepath,
                    "line": line_num,
                    "description": desc,
                    "severity": "high"
                })
        
        # Check for exception handling that re-raises without fallback
        if ext == '.py':
            for match in re.finditer(r'except\s+Exception.*:\s*\n\s+.*raise\s+HTTPException', content):
                line_num = content[:match.start()].count('\n') + 1
                result.vulnerabilities.append({
                    "type": "missing_graceful_degradation",
                    "file": filepath,
                    "line": line_num,
                    "description": "Exception handler raises HTTP error without fallback/retry",
                    "severity": "medium"
                })
