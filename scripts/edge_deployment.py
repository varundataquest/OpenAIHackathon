#!/usr/bin/env python3
"""
Edge Deployment Script for MCP Guardian with GPT-OSS
Demonstrates hardware integration capabilities for edge deployment
"""

import asyncio
import json
import time
import sys
import os
import platform
import psutil
import subprocess
from pathlib import Path

# Add the app directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend" / "app"))


def get_system_info():
    """Get comprehensive system information"""
    info = {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
        "memory": {
            "total": psutil.virtual_memory().total,
            "available": psutil.virtual_memory().available,
            "percent": psutil.virtual_memory().percent,
        },
        "cpu": {
            "count": psutil.cpu_count(),
            "percent": psutil.cpu_percent(interval=1),
            "freq": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None,
        },
        "disk": {
            "total": psutil.disk_usage('/').total,
            "free": psutil.disk_usage('/').free,
            "percent": psutil.disk_usage('/').percent,
        }
    }
    
    # Check for GPU
    try:
        import torch
        if torch.cuda.is_available():
            info["gpu"] = {
                "available": True,
                "count": torch.cuda.device_count(),
                "devices": []
            }
            for i in range(torch.cuda.device_count()):
                device = {
                    "name": torch.cuda.get_device_name(i),
                    "memory_total": torch.cuda.get_device_properties(i).total_memory,
                    "memory_allocated": torch.cuda.memory_allocated(i),
                    "memory_cached": torch.cuda.memory_reserved(i),
                }
                info["gpu"]["devices"].append(device)
        else:
            info["gpu"] = {"available": False}
    except ImportError:
        info["gpu"] = {"available": False, "error": "PyTorch not installed"}
    
    return info


def check_edge_compatibility():
    """Check if system is suitable for edge deployment"""
    print("🔍 Edge Deployment Compatibility Check")
    print("=" * 40)
    
    info = get_system_info()
    
    # Display system information
    print(f"🖥️ System: {info['platform']['system']} {info['platform']['release']}")
    print(f"💾 RAM: {info['memory']['total'] / (1024**3):.1f} GB")
    print(f"🖥️ CPU: {info['cpu']['count']} cores")
    
    if info['gpu']['available']:
        print(f"🎮 GPU: {info['gpu']['count']} device(s)")
        for i, device in enumerate(info['gpu']['devices']):
            print(f"   Device {i}: {device['name']}")
            print(f"   VRAM: {device['memory_total'] / (1024**3):.1f} GB")
    else:
        print("🎮 GPU: Not available")
    
    print()
    
    # Compatibility assessment
    compatibility = {
        "gpt_oss_20b": False,
        "gpt_oss_120b": False,
        "edge_optimized": False,
        "recommendations": []
    }
    
    # Check GPT-OSS-20b compatibility
    ram_gb = info['memory']['total'] / (1024**3)
    if ram_gb >= 16:
        compatibility["gpt_oss_20b"] = True
        print("✅ GPT-OSS-20b: Compatible (16GB+ RAM)")
    else:
        print("❌ GPT-OSS-20b: Not compatible (requires 16GB+ RAM)")
        compatibility["recommendations"].append("Add more RAM for GPT-OSS-20b")
    
    # Check GPT-OSS-120b compatibility
    if ram_gb >= 64:
        compatibility["gpt_oss_120b"] = True
        print("✅ GPT-OSS-120b: Compatible (64GB+ RAM)")
    else:
        print("❌ GPT-OSS-120b: Not compatible (requires 64GB+ RAM)")
        compatibility["recommendations"].append("Add more RAM for GPT-OSS-120b")
    
    # Check edge optimization
    if info['platform']['system'] in ['Linux'] and ram_gb >= 8:
        compatibility["edge_optimized"] = True
        print("✅ Edge Optimized: Compatible")
    else:
        print("⚠️ Edge Optimized: Limited compatibility")
        compatibility["recommendations"].append("Consider Linux for better edge optimization")
    
    # GPU recommendations
    if info['gpu']['available']:
        total_vram = sum(device['memory_total'] for device in info['gpu']['devices']) / (1024**3)
        if total_vram >= 4:
            print("✅ GPU: Sufficient VRAM for acceleration")
        else:
            print("⚠️ GPU: Limited VRAM, may need CPU fallback")
            compatibility["recommendations"].append("Consider GPU with more VRAM")
    else:
        print("⚠️ GPU: No GPU available, will use CPU")
        compatibility["recommendations"].append("Consider adding GPU for better performance")
    
    print()
    return compatibility


def generate_edge_config():
    """Generate optimized configuration for edge deployment"""
    print("⚙️ Generating Edge-Optimized Configuration")
    print("=" * 40)
    
    info = get_system_info()
    ram_gb = info['memory']['total'] / (1024**3)
    cpu_count = info['cpu']['count']
    
    # Determine optimal model
    if ram_gb >= 64:
        model = "gpt-oss-120b"
        max_length = 4096
    elif ram_gb >= 16:
        model = "gpt-oss-20b"
        max_length = 2048
    else:
        model = "gpt-oss-20b"
        max_length = 1024
    
    # Generate configuration
    config = {
        "gpt_oss": {
            "model": model,
            "use_local": True,
            "device": "auto",
            "max_length": max_length,
            "temperature": 0.0,
            "batch_size": min(4, cpu_count),
        },
        "performance": {
            "max_concurrency": min(4, cpu_count),
            "rate_limit_per_host": 1,
            "cache_size": 1000,
            "batch_processing": True,
        },
        "edge_optimization": {
            "quantization": ram_gb < 32,
            "low_memory_mode": ram_gb < 16,
            "cpu_optimization": not info['gpu']['available'],
            "disk_cache": True,
        }
    }
    
    print(f"📋 Recommended Configuration:")
    print(f"   Model: {config['gpt_oss']['model']}")
    print(f"   Max Length: {config['gpt_oss']['max_length']}")
    print(f"   Batch Size: {config['gpt_oss']['batch_size']}")
    print(f"   Max Concurrency: {config['performance']['max_concurrency']}")
    print(f"   Quantization: {config['edge_optimization']['quantization']}")
    print(f"   Low Memory Mode: {config['edge_optimization']['low_memory_mode']}")
    print()
    
    # Save configuration
    config_path = Path(__file__).parent.parent / "backend" / "edge_config.json"
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=2)
    
    print(f"💾 Configuration saved to: {config_path}")
    print()
    
    return config


def create_dockerfile_edge():
    """Create Dockerfile optimized for edge deployment"""
    print("🐳 Creating Edge-Optimized Dockerfile")
    print("=" * 40)
    
    dockerfile_content = """# Edge-Optimized Dockerfile for MCP Guardian with GPT-OSS
FROM python:3.9-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    build-essential \\
    curl \\
    git \\
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements
COPY backend/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/ ./backend/
COPY scripts/ ./scripts/

# Set environment variables for edge deployment
ENV GPT_OSS_USE_LOCAL=true
ENV GPT_OSS_DEVICE=auto
ENV CRAWL_MAX_CONCURRENCY=2
ENV CRAWL_RATE_LIMIT_PER_HOST=1

# Create non-root user
RUN useradd -m -u 1000 mcpguardian
USER mcpguardian

# Expose ports
EXPOSE 3000 8015 8016

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \\
    CMD curl -f http://localhost:8015/health || exit 1

# Start command
CMD ["python", "backend/mcp_server.py", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8016"]
"""
    
    dockerfile_path = Path(__file__).parent.parent / "Dockerfile.edge"
    with open(dockerfile_path, 'w') as f:
        f.write(dockerfile_content)
    
    print(f"✅ Edge Dockerfile created: {dockerfile_path}")
    print()
    
    return dockerfile_path


def create_docker_compose_edge():
    """Create docker-compose configuration for edge deployment"""
    print("🐳 Creating Edge Docker Compose Configuration")
    print("=" * 40)
    
    compose_content = """version: '3.8'

services:
  mcp-guardian-edge:
    build:
      context: .
      dockerfile: Dockerfile.edge
    ports:
      - "3000:3000"  # Web UI
      - "8015:8015"  # REST API
      - "8016:8016"  # MCP Server
    environment:
      - GPT_OSS_USE_LOCAL=true
      - GPT_OSS_MODEL=gpt-oss-20b
      - GPT_OSS_DEVICE=auto
      - CRAWL_MAX_CONCURRENCY=2
      - CRAWL_RATE_LIMIT_PER_HOST=1
      - ADMIN_ACCESS_TOKEN=edge-deployment-token
    volumes:
      - ./models:/app/models  # Mount for model persistence
      - ./data:/app/data      # Mount for data persistence
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8015/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s
    deploy:
      resources:
        limits:
          memory: 8G
        reservations:
          memory: 4G
"""
    
    compose_path = Path(__file__).parent.parent / "docker-compose.edge.yml"
    with open(compose_path, 'w') as f:
        f.write(compose_content)
    
    print(f"✅ Edge Docker Compose created: {compose_path}")
    print()
    
    return compose_path


def create_edge_startup_script():
    """Create startup script for edge deployment"""
    print("🚀 Creating Edge Startup Script")
    print("=" * 40)
    
    script_content = """#!/bin/bash

# Edge Deployment Startup Script for MCP Guardian with GPT-OSS
# Optimized for resource-constrained environments

set -e

echo "🛡️ MCP Guardian: Edge Deployment"
echo "================================"
echo ""

# Check system resources
echo "🔍 Checking system resources..."
TOTAL_RAM=$(free -m | awk 'NR==2{printf "%.0f", $2}')
echo "   Total RAM: ${TOTAL_RAM} MB"

if [ "$TOTAL_RAM" -lt 8000 ]; then
    echo "⚠️ Warning: Less than 8GB RAM detected"
    echo "   Edge deployment may have limited performance"
fi

# Check for GPU
if command -v nvidia-smi &> /dev/null; then
    echo "✅ NVIDIA GPU detected"
    GPU_MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)
    echo "   GPU Memory: ${GPU_MEM} MB"
else
    echo "⚠️ No GPU detected, using CPU"
fi

echo ""

# Set edge-optimized environment variables
export GPT_OSS_USE_LOCAL=true
export GPT_OSS_MODEL=gpt-oss-20b
export GPT_OSS_DEVICE=auto
export CRAWL_MAX_CONCURRENCY=2
export CRAWL_RATE_LIMIT_PER_HOST=1
export ADMIN_ACCESS_TOKEN=edge-deployment-token

# Create necessary directories
mkdir -p models data logs

# Start the system
echo "🚀 Starting MCP Guardian in edge mode..."
echo "   Web UI: http://localhost:3000"
echo "   MCP Server: http://localhost:8016/mcp"
echo "   REST API: http://localhost:8015"
echo ""

# Start with reduced resource usage
python backend/mcp_server.py --transport streamable-http --host 0.0.0.0 --port 8016 &
MCP_PID=$!

python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8015 --workers 1 &
API_PID=$!

cd ui && npm run dev -- -p 3000 &
UI_PID=$!

echo "✅ Services started"
echo "   MCP Server PID: $MCP_PID"
echo "   API Server PID: $API_PID"
echo "   UI Server PID: $UI_PID"
echo ""

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 10

# Health check
echo "🏥 Performing health check..."
if curl -f http://localhost:8015/health > /dev/null 2>&1; then
    echo "✅ API server is healthy"
else
    echo "❌ API server health check failed"
fi

if curl -f http://localhost:3000 > /dev/null 2>&1; then
    echo "✅ Web UI is healthy"
else
    echo "❌ Web UI health check failed"
fi

echo ""
echo "🎉 Edge deployment ready!"
echo "   Access the system at http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop all services"

# Wait for interrupt
trap 'echo "🛑 Stopping services..."; kill $MCP_PID $API_PID $UI_PID; exit 0' INT
wait
"""
    
    script_path = Path(__file__).parent / "start_edge_deployment.sh"
    with open(script_path, 'w') as f:
        f.write(script_content)
    
    # Make executable
    os.chmod(script_path, 0o755)
    
    print(f"✅ Edge startup script created: {script_path}")
    print()
    
    return script_path


def main():
    """Main edge deployment setup function"""
    print("🛡️ MCP Guardian: Edge Deployment Setup")
    print("OpenAI Open Model Hackathon - Hardware Integration")
    print("=" * 60)
    print()
    
    # Check compatibility
    compatibility = check_edge_compatibility()
    
    # Generate configuration
    config = generate_edge_config()
    
    # Create deployment files
    dockerfile_path = create_dockerfile_edge()
    compose_path = create_docker_compose_edge()
    startup_script = create_edge_startup_script()
    
    # Summary
    print("📊 Edge Deployment Summary")
    print("=" * 30)
    print(f"✅ GPT-OSS-20b Compatible: {compatibility['gpt_oss_20b']}")
    print(f"✅ GPT-OSS-120b Compatible: {compatibility['gpt_oss_120b']}")
    print(f"✅ Edge Optimized: {compatibility['edge_optimized']}")
    print()
    
    if compatibility['recommendations']:
        print("💡 Recommendations:")
        for rec in compatibility['recommendations']:
            print(f"   - {rec}")
        print()
    
    print("📁 Created Files:")
    print(f"   - {dockerfile_path}")
    print(f"   - {compose_path}")
    print(f"   - {startup_script}")
    print()
    
    print("🚀 Deployment Options:")
    print("   1. Docker Compose: docker-compose -f docker-compose.edge.yml up")
    print("   2. Direct Script: ./scripts/start_edge_deployment.sh")
    print("   3. Manual: Follow HACKATHON_README.md")
    print()
    
    print("🎯 Edge Features:")
    print("   - Optimized for resource-constrained environments")
    print("   - Reduced memory footprint")
    print("   - CPU-optimized inference")
    print("   - Docker containerization")
    print("   - Health monitoring")
    print()
    
    print("Ready for edge deployment! 🚀")


if __name__ == "__main__":
    main()
