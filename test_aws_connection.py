#!/usr/bin/env python3
"""
Test script to verify AWS Rekognition connection and credentials
"""
import boto3
import os
import sys
from config import AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, REKOGNITION_COLLECTION_ID

def test_aws_connection():
    """Test AWS Rekognition connection"""
    print("🔍 Testing AWS Rekognition Connection...")
    print("="*50)
    
    # Check credentials
    print(f"📍 AWS Region: {AWS_REGION}")
    print(f"📦 Collection ID: {REKOGNITION_COLLECTION_ID}")
    
    if AWS_ACCESS_KEY_ID:
        print(f"🔑 Access Key ID: {AWS_ACCESS_KEY_ID[:10]}...")
    else:
        print("🔑 Access Key ID: Using default credential chain")
    
    print()
    
    # Create Rekognition client
    try:
        if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
            rekognition = boto3.client(
                'rekognition',
                region_name=AWS_REGION,
                aws_access_key_id=AWS_ACCESS_KEY_ID,
                aws_secret_access_key=AWS_SECRET_ACCESS_KEY
            )
        else:
            rekognition = boto3.client(
                'rekognition',
                region_name=AWS_REGION
            )
        
        print("✅ Rekognition client created successfully")
        
        # Test list_collections
        print("\n📋 Testing list_collections()...")
        response = rekognition.list_collections()
        collections = response.get('CollectionIds', [])
        print(f"✅ Found {len(collections)} collection(s)")
        
        if collections:
            print("   Collections:")
            for col in collections:
                print(f"   - {col}")
        
        # Check if our collection exists
        if REKOGNITION_COLLECTION_ID in collections:
            print(f"\n✅ Collection '{REKOGNITION_COLLECTION_ID}' already exists")
        else:
            print(f"\n📦 Creating collection '{REKOGNITION_COLLECTION_ID}'...")
            try:
                rekognition.create_collection(CollectionId=REKOGNITION_COLLECTION_ID)
                print(f"✅ Collection '{REKOGNITION_COLLECTION_ID}' created successfully")
            except Exception as e:
                print(f"❌ Error creating collection: {e}")
                return False
        
        print("\n" + "="*50)
        print("✅ AWS Rekognition connection test PASSED!")
        print("="*50)
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("\n" + "="*50)
        print("❌ AWS Rekognition connection test FAILED!")
        print("="*50)
        print("\n💡 Troubleshooting:")
        print("1. Check your AWS credentials:")
        print("   - Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY environment variables")
        print("   - Or configure ~/.aws/credentials file")
        print("   - Or use 'aws configure' command")
        print("\n2. Verify AWS Rekognition permissions:")
        print("   - Your IAM user/role needs Rekognition access")
        print("   - Required permissions: rekognition:* or at minimum:")
        print("     - rekognition:CreateCollection")
        print("     - rekognition:ListCollections")
        print("     - rekognition:DetectFaces")
        print("     - rekognition:IndexFaces")
        print("     - rekognition:SearchFacesByImage")
        print("\n3. Check AWS region:")
        print(f"   - Current region: {AWS_REGION}")
        print("   - Ensure Rekognition is available in this region")
        return False

if __name__ == '__main__':
    success = test_aws_connection()
    sys.exit(0 if success else 1)


