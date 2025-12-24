# Quick Start Guide - Low-Call Person Tracking

## What's New?

This system now implements **minimal AWS Rekognition usage** by calling AWS **only once per person per track**. Key features:

- ✅ **1 AWS call per track lifetime** (massive cost savings)
- ✅ **10-second grace period** (handles brief occlusions)
- ✅ **Quality gating** (only sends good faces to AWS)
- ✅ **Idempotency** (prevents duplicate enrollments)
- ✅ **Best-of-track buffering** (sends highest quality face)

## Running the System

### 1. Start the Server

```bash
cd /Users/matthewwulff/Desktop/amazon-facial-rekognition
source venv/bin/activate
python app.py
```

The server will start on `http://localhost:5001`

### 2. Access the Web Interface

Open your browser to: `http://localhost:5001`

### 3. Connect Camera

- **Webcam**: Will auto-connect to webcam index 0
- **RTSP**: Configure in the web interface or in `config.py`

## What to Expect

### First Person Enters Frame

```
Frame 1-14: 👤 Track 1: Not identified, no_face
Frame 15-29: 👤 Track 1: Not identified, face_detected=True
Frame 30-44: ✅ Face found: 80x80 at (120,45), quality=0.68
              📊 Track 1: Accumulating good frames (15 consecutive)
Frame 45: 🔍 Track 1: Calling AWS (stable for 15 frames, quality=0.72)
          🆕 Track 1: Enrolling new person...
          ✅ Track 1: Enrolled as Person 1 (key: abc123_1)
Frame 46+: Person 1 (green box) - NO MORE AWS CALLS for this track
```

**AWS Calls Made**: 2 (1 SearchFacesByImage + 1 IndexFaces)

### Person Turns Away (Face Not Visible)

```
Frame 100: Person 1 (green box) - face turned away
Frame 101: Person 1 (green box) - face turned away
Frame 102: Person 1 (green box) - face turned away
...
```

**AWS Calls Made**: 0 (identity persists without face!)

### Person Temporarily Leaves (Grace Period)

```
Frame 200: Person 1 visible
Frame 201: Person 1 leaves frame
Frame 202-500: Track 1 in grace period (10 seconds)
Frame 350: Person 1 re-enters frame
Frame 351: Person 1 (same Track 1!) - NO AWS CALL
```

**AWS Calls Made**: 0 (grace period prevented new track!)

### Person Fully Leaves and Returns

```
Frame 600: Person leaves frame
Frame 900: Grace period expires (10s)
Frame 950: Person re-enters → NEW Track 2
Frame 965: 🔍 Track 2: Calling AWS (stable for 15 frames)
           ✅ Track 2: Recognized as Person 1 (confidence: 97.5%)
Frame 966+: Person 1 (green box) - NO MORE AWS CALLS
```

**AWS Calls Made**: 1 (SearchFacesByImage only, match found!)

## Log Messages Reference

### Normal Operation

```
🔑 Session ID: abc12345
✅ YOLO loaded for person detection
✅ Haar Cascade loaded
🎬 Camera loop started
```

### Face Detection

```
✅ Face found: 85x85 at (150,60), quality=0.73
⚠️  No face in person region (640, 480, 3)
```

### AWS Call Decision

```
📊 Track 3: Accumulating good frames (12 consecutive)
🔍 Track 3: Calling AWS (stable for 15 frames, quality=0.68)
```

### Recognition Results

```
✅ Track 3: Recognized as Person 1 (confidence: 96.2%)
🆕 Track 5: Enrolling new person...
✅ Track 5: Enrolled as Person 5 (key: abc123_5)
```

### Idempotency

```
🔄 Track 7: Using existing enrollment Person 3 (idempotency)
```

### Track Cleanup

```
🧹 Cleaning up expired track 2 (grace period: 10s)
```

### Errors

```
⚠️  Track 4: Match found but confidence too low (92.3% < 95%), enrolling as new person...
❌ Track 6: AWS error: ThrottlingException
❌ Track 8: Invalid face region
```

## Verifying It's Working

### Check 1: Single AWS Call Per Track

Look for this pattern in logs:
```
🔍 AWS Call #1 for track 5...
✅ Track 5: Enrolled as Person 5
```

You should NEVER see:
```
🔍 AWS Call #2 for track 5...  ❌ SHOULD NOT HAPPEN!
```

### Check 2: Grace Period Working

Person leaves and returns within 10s:
```
Frame 100: Track 1 visible
Frame 200: Track 1 lost (grace period starts)
Frame 350: Track 1 visible (same track!)
```

No new AWS call = grace period worked! ✅

### Check 3: Quality Gating

Poor quality faces are rejected:
```
⚠️  No face in person region
👤 Track 2: Not identified, no_face
```

Only good faces trigger AWS:
```
✅ Face found: 82x82, quality=0.71
🔍 Track 2: Calling AWS (stable for 15 frames, quality=0.71)
```

### Check 4: Idempotency

If you restart the server within a session:
```
🔄 Track 1: Using existing enrollment Person 1 (idempotency)
```

## Monitoring Costs

### Check AWS Rekognition Usage

1. Go to AWS Console → Rekognition
2. Click on your collection: `face-recognition-collection`
3. Check "Faces indexed" count

### Check Local Stats

Open browser console (F12) and check:
```javascript
fetch('/api/stats')
  .then(r => r.json())
  .then(d => console.log(d))
```

Expected output:
```json
{
  "calls": {
    "search_faces": 5,
    "index_faces": 3,
    "total": 8
  },
  "session_duration_seconds": 120,
  "calls_per_minute": 4.0
}
```

## Troubleshooting

### Problem: No identifications happening

**Symptoms**: Everyone stays as "Tracking..." forever

**Possible Causes**:
1. **Faces not detected**: Check lighting, face angles
2. **Quality too low**: Faces detected but quality < 0.65
3. **Not stable enough**: Faces moving too much

**Solutions**:
```python
# Temporarily lower thresholds for testing
self.face_quality_threshold = 0.55  # was 0.65
self.frames_for_stability = 10      # was 15
```

### Problem: Too many AWS calls

**Symptoms**: Seeing multiple "AWS Call #1" for same person

**Possible Causes**:
1. **Grace period too short**: Tracks expiring too quickly
2. **Poor tracking**: YOLO/ByteTrack losing people

**Solutions**:
```python
# Increase grace period
track_buffer = 600  # 20 seconds instead of 10
```

### Problem: Same person getting multiple IDs

**Symptoms**: Person leaves and returns, gets new ID

**Cause**: Grace period expired, new track created, AWS didn't match

**Solutions**:
1. Increase grace period (600 frames = 20s)
2. Lower match threshold (90% instead of 95%)
3. Ensure good face quality for initial enrollment

### Problem: Different people getting same ID

**Symptoms**: False matches

**Cause**: Match threshold too low

**Solutions**:
```python
# In rekognition_service.py
FaceMatchThreshold = 98.0  # was 95.0

# In face_processor.py
if confidence >= 98.0:  # was 95.0
```

## Testing Scenarios

### Test 1: Basic Identification (Expected: 2 AWS calls)

1. Stand in front of camera
2. Face camera directly for 1 second
3. Wait for "Person 1" label (green box)
4. Turn around, walk away

**Expected Logs**:
```
🔍 AWS Call #1 for track 1...
🆕 Track 1: Enrolling new person...
✅ Track 1: Enrolled as Person 1
```

### Test 2: Brief Occlusion (Expected: 0 AWS calls)

1. Continue from Test 1
2. Step out of frame for 5 seconds
3. Step back into frame
4. Should see "Person 1" immediately (after face visible)

**Expected Logs**:
```
Track 1 in grace period
Track 1 recovered
Person 1 (no AWS call)
```

### Test 3: Full Re-entry (Expected: 1 AWS call)

1. Continue from Test 2
2. Leave frame for 15 seconds (> grace period)
3. Return and face camera
4. Should see "Person 1" after AWS match

**Expected Logs**:
```
🧹 Cleaning up expired track 1
🔍 AWS Call #1 for track 2...
✅ Track 2: Recognized as Person 1 (confidence: 96.5%)
```

## Cost Tracking Example

### Scenario: Office with 10 employees

**Day 1** (First visit each):
- 10 people × 2 calls (search + index) = 20 calls
- Cost: 20 × $0.001 = **$0.02**

**Day 2-30** (Average 3 re-entries per person per day):
- 10 people × 3 re-entries × 1 call (search only) = 30 calls/day
- Cost: 30 × $0.001 = **$0.03/day**
- Monthly: **$0.03 × 30 = $0.90**

**Total Month 1**: $0.02 + $0.90 = **$0.92**

Compare to **per-frame scanning** (30fps, 8 hours/day):
- 30fps × 60s × 60m × 8h × 30d = 259,200,000 frames
- Even at 1% sampling: 2,592,000 calls
- Cost: $2,592 🤯

**Savings: 99.9%** 🎉

## Advanced Configuration

For detailed tuning, see:
- `CONFIGURATION_REFERENCE.md` - All parameters
- `TRACKING_ARCHITECTURE.md` - System design

## Getting Help

### Check Logs

```bash
tail -f server.log
```

### Enable Debug Mode

```python
# In app.py
app.run(host='0.0.0.0', port=5001, debug=True)
```

### Check Database

```bash
sqlite3 face_database.db
> SELECT * FROM enrollment_requests;
> SELECT * FROM faces;
> .quit
```

## Summary

You now have a production-ready system that:
- ✅ Minimizes AWS costs (1 call per track)
- ✅ Handles occlusions gracefully (10s grace period)
- ✅ Prevents duplicates (idempotency)
- ✅ Ensures quality (strict gating)
- ✅ Scales efficiently (quality-first approach)

**Enjoy your cost-optimized facial recognition system!** 🚀

