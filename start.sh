#!/bin/bash

echo "🚀 Starting Amazon Facial Recognition Server"
echo "=============================================="
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "⚠️  Virtual environment not found. Running setup..."
    ./setup.sh
fi

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source venv/bin/activate

# Load .env file if it exists
if [ -f .env ]; then
    echo "📝 Loading environment variables from .env..."
    source .env
fi

# Test AWS connection first
echo ""
echo "🔍 Testing AWS Rekognition connection..."
python test_aws_connection.py

if [ $? -ne 0 ]; then
    echo ""
    echo "❌ AWS connection test failed!"
    echo ""
    echo "Please set up your AWS credentials:"
    echo "1. Run: ./setup_aws.sh"
    echo "2. Or set environment variables:"
    echo "   export AWS_ACCESS_KEY_ID=your_key"
    echo "   export AWS_SECRET_ACCESS_KEY=your_secret"
    echo "   export AWS_REGION=us-east-1"
    echo ""
    read -p "Continue anyway? (y/n): " continue_anyway
    if [[ ! "$continue_anyway" =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo ""
echo "🎬 Starting Flask server..."
echo ""

# Start the application
python app.py


