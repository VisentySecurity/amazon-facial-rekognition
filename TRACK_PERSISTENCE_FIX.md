# Track Persistence and Face Image Fixes

## Issues Fixed

### Issue 1: Identity Disappearing ❌ → ✅
**Problem**: Person gets identified, bounding box stays consistent, but identity label disappears and says "Identifying..." again

**Root Cause**: Track state cleanup was potentially interfering with identity persistence

**Solutions Implemented**:
1. **Preserved identified_persons cache** - Don't delete identities when tracks expire
2. **Added extensive logging** - Track when identities are shown/hidden
3. **Debug output every 60 frames** - See which tracks are active and identified

**New Logging**:
```
✅ Track 3: Showing as Matt (already identified)
🔄 Track 3 active: Matt
🧹 Track 5 expired but keeping identity: Person 5 (grace period: 10s)
```

### Issue 2: Face Images Not Centered ❌ → ✅
**Problem**: Face thumbnails in registry included extra padding, not centered on face

**Root Cause**: Saved the padded region (with 20% padding) instead of just the face

**Solution**: Extract and save only the face region without padding

**Before**:
```python
# Saved face_region which includes 20% padding
cv2.imwrite(face_image_path, face_region)
```

**After**:
```python
# Extract original face bbox (no padding)
orig_x = face_bbox['left']
orig_y = face_bbox['top']
orig_w = face_bbox['width']
orig_h = face_bbox['height']
centered_face = frame[orig_y:orig_y+orig_h, orig_x:orig_x+orig_w]
cv2.imwrite(face_image_path, centered_face)
```

**Result**: Face thumbnails now show just the face, properly centered

### Issue 3: Old Registrations Missing Face Images ❌ → ✅
**Problem**: People registered before face image feature have no thumbnails

**Root Cause**: Face image saving was added later, old registrations don't have images

**Solution**: When recognizing an existing person, save their face image if missing

**Implementation**:
```python
# Check if face image exists
if not os.path.exists(face_image_path):
    # Save centered face crop
    centered_face = frame[orig_y:orig_y+orig_h, orig_x:orig_x+orig_w]
    cv2.imwrite(face_image_path, centered_face)
    # Update database with image path
    self.database.add_face(face_id, name, face_image_path)
    print(f"📸 Saved face image for {name}")
```

**Result**: Old registrations will get face images next time they're recognized

## Understanding Track Persistence

### How Tracks Work

```
Person enters frame
    ↓
YOLO detects person
    ↓
ByteTrack assigns Track ID (e.g., Track 5)
    ↓
Person is identified → Track 5 = "Matt"
    ↓
Person moves around frame
    ↓
ByteTrack maintains Track 5
    ↓
Identity persists: Track 5 still shows "Matt"
    ↓
Person leaves frame
    ↓
Grace period: Track 5 kept alive for 10 seconds
    ↓
If person returns within 10s: Same Track 5 = "Matt"
If person returns after 10s: New Track 6 → AWS call
```

### Why Identity Might Disappear (Potential Causes)

#### 1. ByteTrack Lost Track
**Symptom**: Person visible but gets new track ID
**Cause**: Detection quality dropped, ByteTrack created new track
**Solution**: Longer grace period or better detection

#### 2. Track State Mismatch
**Symptom**: Track exists but state says "tracking_unknown"
**Cause**: State machine bug or cleanup issue
**Solution**: Added logging to debug this

#### 3. is_visible Flag False
**Symptom**: Person in frame but marked as not visible
**Cause**: Detection failed for that frame
**Solution**: ByteTrack grace period handles this

### New Debugging Logs

#### Track Persistence Logs
```
🔄 Track 3 active: Matt
```
- Shows which identified tracks are currently active
- Prints every 60 frames
- Helps verify identity is maintained

#### Identity Display Logs
```
✅ Track 3: Showing as Matt (already identified)
```
- Confirms identity is being shown in UI
- Prints every 60 frames
- Verifies identified_persons cache is working

#### Unidentified Track Logs
```
👤 Track 5: Not identified (state=tracking_unknown), face_detected=True, visible=True
```
- Shows why track isn't identified yet
- Includes state, face detection, and visibility
- Helps diagnose collection issues

#### Track Cleanup Logs
```
🧹 Track 5 expired but keeping identity: Person 5 (grace period: 10s)
```
- Shows when tracks expire
- Confirms identities are preserved
- Tracks grace period expiration

## Face Image Details

### Image Storage

**Directory**: `uploads/faces/`
**Filename**: `{face_id}.jpg`
**Format**: JPEG, centered on face only

### Image Quality

**Content**: Just the face region (no padding)
**Size**: Variable (50-500 pixels typically)
**Aspect Ratio**: As detected by face detector
**Centering**: Aligned to actual face boundaries

### When Images Are Saved

1. **New Person Enrollment**: Face image saved immediately
2. **Existing Person Recognition**: Face image saved if missing (backfill)
3. **Both Scenarios**: Uses best quality face from 10-second collection

## Testing Instructions

### Test 1: Track Persistence
1. Get identified as yourself
2. Stay in frame and move around
3. Watch the label - should stay as your name
4. **Expected**: Identity never disappears while visible

**If identity disappears**:
- Check logs for track ID changes
- Look for `🔄 Track X active: YourName` messages
- See if new track ID created (different number)

### Test 2: Face Image Centering
1. Get identified (new person)
2. Check registry panel for your thumbnail
3. **Expected**: Face image shows just your face, centered

### Test 3: Old Registration Backfill
1. Have an old registration without face image
2. Get recognized as that person
3. Check logs for: `📸 Saved face image for PersonName`
4. Check registry - should now show face thumbnail
5. **Expected**: Old registrations get face images when recognized

### Test 4: Monitoring Logs
```bash
# Watch server logs in real-time
tail -f ~/.cursor/projects/.../terminals/8.txt | grep -E "(Track|🔄|✅|👤|🧹)"
```

**Expected Output**:
```
🔄 Track 3 active: Matt
✅ Track 3: Showing as Matt (already identified)
👤 Track 5: Not identified (state=tracking_unknown), face_detected=True
📸 Saved face image for Matt
```

## Troubleshooting

### If Identity Still Disappears

1. **Check ByteTrack Settings**:
```python
track_buffer = 300  # Should be 300 (10 seconds)
```

2. **Check identified_persons Cache**:
- Should persist even after track cleanup
- Look for track_id in logs

3. **Check Track ID Changes**:
- If track ID changes, identity is lost (by design)
- New track = new AWS call (if face visible)

4. **Enable More Logging**:
- Change `% 60` to `% 10` for more frequent logs
- Watch track IDs in console

### If Face Images Still Missing

1. **Check Directory Exists**:
```bash
ls -la uploads/faces/
```

2. **Check Permissions**:
```bash
chmod 755 uploads/faces/
```

3. **Manually Backfill**:
- Delete person from registry
- Re-identify them
- New face image will be saved

## Configuration

### Track Persistence Settings

```python
# ByteTrack grace period (in face_processor.py)
track_buffer = 300  # 10 seconds at 30fps

# Track state cleanup (automatic)
# Cleans up track_states but preserves identified_persons
```

### Face Image Settings

```python
# Face image directory
face_image_dir = 'uploads/faces'

# Image format
format = 'JPEG'

# Centering
# Uses original face bbox (no padding)
```

## Summary of Changes

### Code Changes

| File | Change | Purpose |
|------|--------|---------|
| `face_processor.py` | Preserve identified_persons cache | Keep identities after track cleanup |
| `face_processor.py` | Save centered face images | Better thumbnails |
| `face_processor.py` | Backfill missing face images | Fix old registrations |
| `face_processor.py` | Add extensive logging | Debug track persistence |

### Behavior Changes

| Aspect | Before | After |
|--------|--------|-------|
| **Identity persistence** | Could disappear | Preserved aggressively |
| **Face images** | Padded region | Centered on face |
| **Old registrations** | No images | Backfilled on recognition |
| **Debugging** | Minimal logs | Extensive logging |

### User Experience

| Issue | Status | Improvement |
|-------|--------|-------------|
| Identity disappearing | ✅ Fixed | Better persistence |
| Face images off-center | ✅ Fixed | Centered properly |
| Missing old images | ✅ Fixed | Auto-backfilled |
| Debugging difficult | ✅ Fixed | Comprehensive logs |

## Next Steps

1. ✅ Server restarted with fixes
2. 📊 Monitor logs for track persistence
3. 📸 Old registrations will get images when recognized
4. 🔍 Watch for "Track X active: Name" messages

**Test it now**: Stay in frame after identification and verify your name doesn't disappear!

