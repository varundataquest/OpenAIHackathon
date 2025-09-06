#!/bin/bash

# GPT-OSS Setup Script for OpenAI Open Model Hackathon
# This script sets up MCP Guardian with GPT-OSS model support

set -e

echo "🛡️ MCP Guardian: GPT-OSS Setup"
echo "================================"
echo ""

# Check if we're in the right directory
if [ ! -f "backend/requirements.txt" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    exit 1
fi

# Check Python version
echo "🐍 Checking Python version..."
python_version=$(python3 --version 2>&1 | cut -d' ' -f2 | cut -d'.' -f1,2)
required_version="3.8"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Error: Python 3.8+ required, found $python_version"
    exit 1
fi
echo "✅ Python $python_version detected"

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source .venv/bin/activate

# Upgrade pip
echo "⬆️ Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo "📚 Installing Python dependencies..."
cd backend
pip install -r requirements.txt

# Check for CUDA availability
echo "🎮 Checking GPU availability..."
if command -v nvidia-smi &> /dev/null; then
    echo "✅ NVIDIA GPU detected"
    echo "   GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader,nounits | head -1)"
    echo "   VRAM: $(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1) MB"
else
    echo "⚠️ No NVIDIA GPU detected, will use CPU"
fi

# Check available memory
echo "💾 Checking system memory..."
total_mem=$(free -m | awk 'NR==2{printf "%.0f", $2}')
echo "   Total RAM: ${total_mem} MB"

if [ "$total_mem" -lt 16000 ]; then
    echo "⚠️ Warning: Less than 16GB RAM detected. GPT-OSS-20b may not work optimally."
    echo "   Consider using GPT-OSS-20b with quantization or a smaller model."
fi

# Setup environment file
echo "⚙️ Setting up environment configuration..."
if [ ! -f ".env" ]; then
    if [ -f "gpt-oss.env.example" ]; then
        cp gpt-oss.env.example .env
        echo "✅ Created .env from gpt-oss.env.example"
        echo "   Please edit .env with your configuration"
    else
        echo "❌ Error: gpt-oss.env.example not found"
        exit 1
    fi
else
    echo "✅ .env file already exists"
fi

# Download GPT-OSS model (optional)
echo ""
echo "🤖 GPT-OSS Model Setup"
echo "======================"
echo ""
echo "Choose your GPT-OSS model setup:"
echo "1) Download gpt-oss-20b (16GB RAM, 4GB VRAM recommended)"
echo "2) Download gpt-oss-120b (64GB RAM, 16GB VRAM recommended)"
echo "3) Use API endpoint (no local download)"
echo "4) Skip model setup (configure later)"
echo ""

read -p "Enter your choice (1-4): " model_choice

case $model_choice in
    1)
        echo "📥 Downloading gpt-oss-20b..."
        echo "   This may take a while depending on your internet connection"
        python -c "
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

print('Downloading tokenizer...')
tokenizer = AutoTokenizer.from_pretrained('openai/gpt-oss-20b')
print('Downloading model...')
model = AutoModelForCausalLM.from_pretrained(
    'openai/gpt-oss-20b',
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
    device_map='auto' if torch.cuda.is_available() else 'cpu'
)
print('✅ gpt-oss-20b downloaded successfully!')
"
        ;;
    2)
        echo "📥 Downloading gpt-oss-120b..."
        echo "   This is a large model and may take significant time"
        echo "   Make sure you have at least 64GB RAM and 16GB VRAM"
        read -p "Continue? (y/N): " confirm
        if [[ $confirm == [yY] ]]; then
            python -c "
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

print('Downloading tokenizer...')
tokenizer = AutoTokenizer.from_pretrained('openai/gpt-oss-120b')
print('Downloading model...')
model = AutoModelForCausalLM.from_pretrained(
    'openai/gpt-oss-120b',
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
    device_map='auto' if torch.cuda.is_available() else 'cpu'
)
print('✅ gpt-oss-120b downloaded successfully!')
"
        else
            echo "⏭️ Skipping gpt-oss-120b download"
        fi
        ;;
    3)
        echo "🌐 API endpoint mode selected"
        echo "   Make sure to configure GPT_OSS_API_BASE in your .env file"
        ;;
    4)
        echo "⏭️ Skipping model setup"
        ;;
    *)
        echo "❌ Invalid choice, skipping model setup"
        ;;
esac

# Test GPT-OSS client
echo ""
echo "🧪 Testing GPT-OSS client..."
python -c "
import os
import sys
sys.path.insert(0, 'app')

try:
    from app.llm.gpt_oss import get_optional_gpt_oss_client
    client = get_optional_gpt_oss_client()
    if client:
        print('✅ GPT-OSS client initialized successfully')
        print(f'   Model: {client.model_name}')
        print(f'   Local: {client.use_local}')
        print(f'   Device: {client.device}')
    else:
        print('⚠️ GPT-OSS client not available')
        print('   Check your .env configuration')
except Exception as e:
    print(f'❌ Error testing GPT-OSS client: {e}')
"

# Setup database (if needed)
echo ""
echo "🗄️ Database Setup"
echo "=================="
echo ""
echo "Do you need to set up the database?"
echo "1) Yes, I need to create a new Supabase project"
echo "2) Yes, I have a Supabase project and need to run migrations"
echo "3) No, my database is already set up"
echo ""

read -p "Enter your choice (1-3): " db_choice

case $db_choice in
    1)
        echo "📋 To set up a new Supabase project:"
        echo "   1. Go to https://supabase.com"
        echo "   2. Create a new project"
        echo "   3. Get your project URL and service role key"
        echo "   4. Update your .env file with SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY"
        echo "   5. Run the database migrations:"
        echo "      python -c \"from app.db.supabase_client import get_supabase_client; print('Database connected')\""
        ;;
    2)
        echo "🔄 Running database migrations..."
        python -c "
from app.db.supabase_client import get_supabase_client
try:
    client = get_supabase_client()
    print('✅ Database connection successful')
except Exception as e:
    print(f'❌ Database connection failed: {e}')
    print('   Please check your SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY')
"
        ;;
    3)
        echo "✅ Database setup skipped"
        ;;
    *)
        echo "❌ Invalid choice, skipping database setup"
        ;;
esac

# Final setup instructions
echo ""
echo "🎉 Setup Complete!"
echo "=================="
echo ""
echo "Next steps:"
echo "1. Edit backend/.env with your configuration"
echo "2. Start the system:"
echo "   ./scripts/overall_startup.sh"
echo ""
echo "Access points:"
echo "   🌐 Web UI: http://localhost:3000"
echo "   🤖 MCP Server: http://localhost:8016/mcp"
echo "   🔧 REST API: http://localhost:8015"
echo ""
echo "GPT-OSS Features:"
echo "   🔍 analyze_with_gpt_oss - Analyze servers with GPT-OSS"
echo "   📊 get_gpt_oss_model_info - Get model information"
echo "   🔄 batch_analyze_with_gpt_oss - Batch analysis"
echo ""
echo "For more information, see HACKATHON_README.md"
echo ""
echo "Happy hacking! 🚀"
