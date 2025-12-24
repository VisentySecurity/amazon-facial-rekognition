#!/bin/bash

echo "🔧 AWS Rekognition Setup Helper"
echo "================================"
echo ""

# Check if AWS CLI is installed
if command -v aws &> /dev/null; then
    echo "✅ AWS CLI found"
    echo ""
    echo "Would you like to configure AWS credentials using AWS CLI? (y/n)"
    read -r response
    if [[ "$response" =~ ^[Yy]$ ]]; then
        aws configure
    fi
else
    echo "⚠️  AWS CLI not found. You can install it with:"
    echo "   brew install awscli"
    echo ""
fi

echo ""
echo "📝 Setting up environment variables..."
echo ""
echo "Please enter your AWS credentials:"
echo ""

read -p "AWS Access Key ID: " access_key
read -p "AWS Secret Access Key: " secret_key
read -p "AWS Region (default: us-east-1): " region

region=${region:-us-east-1}

echo ""
echo "📝 Creating .env file..."

cat > .env << EOF
# AWS Configuration
export AWS_ACCESS_KEY_ID=$access_key
export AWS_SECRET_ACCESS_KEY=$secret_key
export AWS_REGION=$region

# RTSP Camera Configuration
# Uncomment and set your RTSP URL:
# export RTSP_URL=rtsp://username:password@ip_address:port/stream
EOF

echo "✅ Created .env file"
echo ""
echo "📝 To use these credentials, run:"
echo "   source .env"
echo ""
echo "Or add them to your shell profile (~/.zshrc or ~/.bash_profile)"
echo ""


