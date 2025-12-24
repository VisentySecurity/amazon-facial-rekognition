# AWS Rekognition Setup Guide

## Step 1: Get AWS Credentials

### Option A: Create IAM User (Recommended)

1. **Log into AWS Console**: https://console.aws.amazon.com
2. **Go to IAM Service**: Search for "IAM" in the AWS console
3. **Create New User**:
   - Click "Users" → "Add users"
   - Username: `rekognition-user` (or any name)
   - Select "Access key - Programmatic access"
   - Click "Next"
4. **Set Permissions**:
   - Click "Attach policies directly"
   - Search for and select: **AmazonRekognitionFullAccess**
   - Click "Next" → "Create user"
5. **Save Credentials**:
   - **IMPORTANT**: Copy the Access Key ID and Secret Access Key
   - You won't be able to see the secret key again!

### Option B: Use Existing Credentials

If you already have AWS credentials with Rekognition access, you can use those.

## Step 2: Configure Credentials

### Method 1: Environment Variables (Recommended for testing)

```bash
export AWS_ACCESS_KEY_ID=your_access_key_id_here
export AWS_SECRET_ACCESS_KEY=your_secret_access_key_here
export AWS_REGION=us-east-1
```

### Method 2: Use Setup Script

```bash
cd ~/Desktop/amazon-facial-rekognition
./setup_aws.sh
```

This will create a `.env` file that you can source:
```bash
source .env
```

### Method 3: AWS CLI Configuration

```bash
aws configure
```

Enter your credentials when prompted. This saves them to `~/.aws/credentials`.

## Step 3: Test Connection

Run the test script to verify everything works:

```bash
cd ~/Desktop/amazon-facial-rekognition
source venv/bin/activate  # If using virtual environment
python test_aws_connection.py
```

You should see:
```
✅ AWS Rekognition connection test PASSED!
```

## Step 4: Set RTSP Camera URL

Edit `config.py` or set environment variable:

```bash
export RTSP_URL='rtsp://username:password@ip_address:port/stream'
```

Example:
```bash
export RTSP_URL='rtsp://admin:mypassword@192.168.1.100:554/stream1'
```

## Step 5: Start the Server

```bash
./start.sh
```

Or manually:
```bash
source venv/bin/activate
python app.py
```

## Troubleshooting

### "Access Denied" Error
- Verify your IAM user has `AmazonRekognitionFullAccess` policy
- Check that credentials are correct
- Ensure you're using the right AWS region

### "Collection already exists" Error
- This is normal - the collection was already created
- The app will use the existing collection

### "Invalid credentials" Error
- Double-check your Access Key ID and Secret Access Key
- Make sure there are no extra spaces when copying
- Verify credentials haven't been rotated/deleted

### Region Issues
- Amazon Rekognition is available in these regions:
  - us-east-1 (N. Virginia) ✅
  - us-east-2 (Ohio) ✅
  - us-west-2 (Oregon) ✅
  - eu-west-1 (Ireland) ✅
  - ap-southeast-2 (Sydney) ✅
  - And more...

## Cost Information

Amazon Rekognition pricing (as of 2024):
- **Face Detection**: $1.00 per 1,000 images
- **Face Search**: $1.00 per 1,000 images searched
- **Face Indexing**: $1.00 per 1,000 faces indexed

For a typical use case with continuous video:
- ~30 frames/second = ~2,592,000 frames/day
- At $1 per 1,000 images = ~$2,592/day (if processing every frame)

**Recommendation**: Process frames at intervals (e.g., every 1-2 seconds) to reduce costs.

## Security Best Practices

1. **Never commit credentials to git** - They're in `.gitignore`
2. **Use IAM roles** in production (instead of access keys)
3. **Rotate credentials** regularly
4. **Use least privilege** - Only grant necessary permissions
5. **Monitor usage** in AWS CloudWatch


