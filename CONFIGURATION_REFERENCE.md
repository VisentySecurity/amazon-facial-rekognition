# Configuration Reference

## Quick Settings Guide

This document provides a quick reference for all tunable parameters in the person tracking + AWS Rekognition system.

## Critical Settings (Cost Control)

### Maximum AWS Calls Per Track
**Location**: `face_processor.py`
```python
self.max_aws_calls_per_track = 1
```
- **Purpose**: Enforce strict limit on AWS calls per person track
- **Recommendation**: Keep at 1 for minimal cost
- **Impact**: Each person triggers at most 1 AWS call per appearance

### Grace Period (Track Buffer)
**Location**: `face_processor.py`
```python
track_buffer = 300  # frames
```
- **Purpose**: Keep tracks alive during brief occlusions
- **Value**: 300 frames = 10 seconds at 30fps
- **Recommendation**: 300-600 frames (10-20 seconds)
- **Impact**: Prevents re-entry AWS calls for brief absences

### Global Rate Limit
**Location**: `face_processor.py`
```python
self.min_aws_interval = 0.5  # seconds
```
- **Purpose**: Minimum time between any AWS calls
- **Recommendation**: 0.5-1.0 seconds
- **Impact**: Prevents burst of calls when multiple people enter

## Face Quality Settings

### Quality Threshold for AWS Calls
**Location**: `face_processor.py`
```python
self.face_quality_threshold = 0.65
```
- **Range**: 0.0 - 1.0
- **Purpose**: Only send high-quality faces to AWS
- **Recommendation**: 0.6-0.7
- **Impact**: Higher = fewer calls but better results

### Stability Requirement
**Location**: `face_processor.py`
```python
self.frames_for_stability = 15  # frames
```
- **Purpose**: Face must be good for N consecutive frames
- **Value**: 15 frames = 0.5 seconds at 30fps
- **Recommendation**: 10-30 frames (0.33-1.0 seconds)
- **Impact**: Higher = more stable but slower to identify

### Face Detection Parameters
**Location**: `face_processor.py`
```python
minSize = (60, 60)      # pixels
minNeighbors = 4        # Haar cascade strictness
scaleFactor = 1.05      # detection sensitivity
```
- **minSize**: Minimum face size in pixels
  - Recommendation: 60-80 pixels
  - Larger = better quality but may miss distant faces
- **minNeighbors**: Detection confidence (1-8)
  - Higher = fewer false positives, stricter
  - Recommendation: 3-5
- **scaleFactor**: Multi-scale detection (1.01-1.5)
  - Lower = more thorough but slower
  - Recommendation: 1.05-1.1

## AWS Rekognition Settings

### Match Threshold
**Location**: `rekognition_service.py`
```python
FaceMatchThreshold = 95.0  # percent
```
- **Range**: 0-100%
- **Purpose**: Minimum similarity to match existing person
- **Recommendation**: 90-98%
- **Impact**: 
  - Higher = fewer false matches but more duplicates
  - Lower = more matches but risk of false positives

### Match Validation (Double Check)
**Location**: `face_processor.py`
```python
if confidence >= 95.0:
```
- **Purpose**: Additional validation after AWS returns match
- **Recommendation**: Same as FaceMatchThreshold
- **Impact**: Rejects low-confidence matches as new people

## Face Quality Assessment Weights

**Location**: `face_processor.py` → `_assess_face_quality()`
```python
brightness_score * 0.25   # 25% weight
sharpness_score * 0.5     # 50% weight
size_score * 0.25         # 25% weight
```

### Brightness
- **Optimal Range**: 0.4 - 0.6 (normalized)
- **Purpose**: Reject over/underexposed faces
- **Weight**: 25%

### Sharpness (Laplacian Variance)
- **Threshold**: 600.0
- **Purpose**: Reject blurry faces
- **Weight**: 50% (most important!)

### Size
- **Threshold**: 100×100 pixels
- **Purpose**: Prefer larger faces
- **Weight**: 25%

## Tracking Parameters

### ByteTrack Settings
**Location**: `face_processor.py`
```python
frame_rate = 30
track_thresh = 0.3
high_thresh = 0.5
match_thresh = 0.5
track_buffer = 300
```

- **frame_rate**: Expected video FPS
- **track_thresh**: Low confidence threshold (0.3 = keep low-confidence detections)
- **high_thresh**: High confidence threshold (0.5 = definite detection)
- **match_thresh**: IoU threshold for matching (0.5 = 50% overlap)
- **track_buffer**: Frames to keep lost tracks (grace period)

## YOLO Person Detection

**Location**: `face_processor.py` → `_detect_persons_yolo()`
```python
conf = 0.3  # confidence threshold
```
- **Range**: 0.0 - 1.0
- **Purpose**: Minimum confidence for person detection
- **Recommendation**: 0.25-0.4
- **Impact**: Lower = detect more people but more false positives

## Tuning Scenarios

### Scenario: Too Many AWS Calls
**Symptoms**: High API costs, many calls per person

**Solutions**:
1. Increase `face_quality_threshold` (0.65 → 0.70)
2. Increase `frames_for_stability` (15 → 30)
3. Increase `minSize` for face detection (60 → 80)
4. Decrease `min_aws_interval` to slow down global rate

### Scenario: Missing Identifications
**Symptoms**: People not getting identified, staying as "Tracking..."

**Solutions**:
1. Decrease `face_quality_threshold` (0.65 → 0.60)
2. Decrease `frames_for_stability` (15 → 10)
3. Decrease `minNeighbors` for face detection (4 → 3)
4. Decrease `minSize` for face detection (60 → 50)

### Scenario: Duplicate People
**Symptoms**: Same person gets multiple IDs

**Solutions**:
1. Decrease `match_threshold` (95% → 90%)
2. Increase `track_buffer` (300 → 600 frames)
3. Verify grace period is working (check logs)

### Scenario: False Matches
**Symptoms**: Different people getting same ID

**Solutions**:
1. Increase `match_threshold` (95% → 98%)
2. Increase face quality requirements
3. Check face crops are good quality

## Performance Tuning

### For Low-End Hardware
- Increase frame skip rate
- Decrease YOLO confidence (process less)
- Increase `min_aws_interval` (1.0s)
- Decrease YOLO inference frequency

### For High-Volume Environments
- Add queue for AWS calls
- Implement worker pool
- Add device-level rate limiting
- Consider batch processing

## Cost Estimation

### AWS Rekognition Pricing (as of 2024)
- SearchFacesByImage: $0.001/image
- IndexFaces: $0.001/face
- Storage: Minimal (just Face IDs)

### Example Calculations

**Small Store (50 unique customers/day)**
- First visits: 50 × ($0.001 + $0.001) = $0.10
- Return visits: 20 × $0.001 = $0.02
- **Daily cost: ~$0.12**
- **Monthly cost: ~$3.60**

**Medium Store (200 unique customers/day)**
- First visits: 200 × $0.002 = $0.40
- Return visits: 100 × $0.001 = $0.10
- **Daily cost: ~$0.50**
- **Monthly cost: ~$15**

**Large Venue (1000 unique people/day)**
- First visits: 1000 × $0.002 = $2.00
- Return visits: 500 × $0.001 = $0.50
- **Daily cost: ~$2.50**
- **Monthly cost: ~$75**

## Monitoring & Alerts

### Key Metrics to Track
1. **aws_calls_per_track**: Should never exceed 1
2. **average_quality_score**: Should be ~0.65+
3. **match_rate**: ~30-60% (depends on return visitors)
4. **avg_time_to_identify**: Should be 0.5-2 seconds
5. **grace_period_saves**: Tracks reused within 10s

### Alert Thresholds
- aws_calls_per_track > 1: **CRITICAL** - gate failure
- average_quality_score < 0.5: **WARNING** - poor lighting
- match_rate < 10%: **WARNING** - threshold too high
- avg_time_to_identify > 5s: **WARNING** - performance issue

## Summary Table

| Parameter | Location | Default | Range | Impact |
|-----------|----------|---------|-------|--------|
| max_aws_calls_per_track | face_processor.py | 1 | 1-3 | Cost |
| track_buffer | face_processor.py | 300 | 150-900 | Re-entry calls |
| face_quality_threshold | face_processor.py | 0.65 | 0.5-0.8 | Call volume |
| frames_for_stability | face_processor.py | 15 | 5-60 | Call timing |
| min_aws_interval | face_processor.py | 0.5 | 0.2-2.0 | Burst control |
| FaceMatchThreshold | rekognition_service.py | 95.0 | 80-99 | Duplicates |
| minSize | face_processor.py | 60×60 | 40-100 | Detection rate |
| minNeighbors | face_processor.py | 4 | 2-6 | False positives |

## Quick Start Recommendations

**For Production (Cost-Optimized)**:
```python
max_aws_calls_per_track = 1
track_buffer = 300
face_quality_threshold = 0.65
frames_for_stability = 15
min_aws_interval = 0.5
FaceMatchThreshold = 95.0
```

**For Development (More Lenient)**:
```python
max_aws_calls_per_track = 1
track_buffer = 150
face_quality_threshold = 0.60
frames_for_stability = 10
min_aws_interval = 0.3
FaceMatchThreshold = 90.0
```

**For Testing (Most Aggressive)**:
```python
max_aws_calls_per_track = 1
track_buffer = 60
face_quality_threshold = 0.55
frames_for_stability = 5
min_aws_interval = 0.2
FaceMatchThreshold = 85.0
```

