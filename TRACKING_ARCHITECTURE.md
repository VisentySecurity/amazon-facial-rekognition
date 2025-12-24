# Person Tracking + AWS Rekognition Architecture

## Overview
This system implements a low-cost, edge-first person tracking pipeline with AWS Rekognition facial recognition. The key design principle is **minimizing AWS API calls** by only calling Rekognition **once per person per track lifetime**.

## Core Design Principles

### 1. **One AWS Call Per Track Lifetime**
- Each tracked person (`trackId`) triggers **at most 1 AWS Rekognition call**
- Once identified, the identity persists throughout the track
- No rescans while the person remains in frame
- Re-entry creates a new track → 1 new AWS call (if face becomes visible)

### 2. **Grace Period for Brief Occlusions**
- Tracks remain alive for **10 seconds** (300 frames at 30fps) even if temporarily lost
- Prevents brief occlusions from creating new tracks
- Significantly reduces unnecessary AWS calls

### 3. **Idempotency for Cloud Operations**
- Each enrollment gets a unique idempotency key: `{session_id}_{track_id}`
- Prevents duplicate enrollments from retries
- Database tracks all enrollment requests

### 4. **Quality-First Gating**
- Face must be high quality (score ≥ 0.65) for **15 consecutive frames** (~0.5s)
- Best face from the buffer is sent to AWS
- Strict quality checks minimize wasted API calls

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          EDGE (Real-time)                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  Video Frame                                                      │
│      ↓                                                            │
│  YOLO Person Detector (yolov8n)                                  │
│      ↓                                                            │
│  ByteTrack Multi-Object Tracker                                  │
│      ↓                                                            │
│  ┌──────────────────────────────────────┐                        │
│  │  Per-Track State Machine             │                        │
│  │  ┌──────────────────────────────────┐│                        │
│  │  │ tracking_unknown                 ││                        │
│  │  │        ↓                         ││                        │
│  │  │ Face Detection (Haar Cascade)   ││                        │
│  │  │        ↓                         ││                        │
│  │  │ Face Quality Scorer              ││                        │
│  │  │        ↓                         ││                        │
│  │  │ Stability Check (15 frames)     ││                        │
│  │  │        ↓                         ││                        │
│  │  │ Gating Decision                 ││                        │
│  │  │   • aws_calls_made < 1          ││                        │
│  │  │   • last_call_frame != current  ││                        │
│  │  │   • quality ≥ 0.65              ││                        │
│  │  │   • stable for 15 frames        ││                        │
│  │  │        ↓ (if all pass)          ││                        │
│  │  │ aws_pending                     ││                        │
│  │  │        ↓                         ││                        │
│  │  │ AWS Rekognition Call            ││                        │
│  │  │        ↓                         ││                        │
│  │  │ known / enrolled                ││                        │
│  │  └──────────────────────────────────┘│                        │
│  └──────────────────────────────────────┘                        │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
                              ↓
                    AWS Rekognition API
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                        CLOUD (AWS)                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  SearchFacesByImage (Rekognition Collection)                     │
│      ↓                               ↓                            │
│   Match Found                    No Match                        │
│   (≥95% similarity)              (or <95%)                       │
│      ↓                               ↓                            │
│   Return personId            IndexFaces (enroll new)             │
│                                      ↓                            │
│                              Create personId                      │
│                                      ↓                            │
│                          Record with idempotency key             │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
                              ↓
                    Identity persists in track
```

## Per-Track State Machine

### States
- `tracking_unknown`: Person detected, no face or quality not sufficient
- `aws_pending`: AWS call in progress
- `known`: Matched to existing person in collection
- `enrolled`: New person enrolled in collection

### Transitions
```
tracking_unknown → aws_pending
  Conditions:
    ✓ aws_calls_made < 1
    ✓ last_aws_call_frame_id != current_frame_id
    ✓ face_quality ≥ 0.65
    ✓ consecutive_good_frames ≥ 15
    ✓ global_rate_limit satisfied

aws_pending → known
  Condition: AWS returned match (≥95% similarity)

aws_pending → enrolled
  Condition: AWS enrolled new person (no match)
```

## Gating Conditions (ALL must be true for AWS call)

| Condition | Purpose | Value |
|-----------|---------|-------|
| `aws_calls_made < max` | Enforce 1-call-per-track limit | max = 1 |
| `last_call_frame != current_frame` | Per-frame dedupe | Frame ID check |
| `quality ≥ threshold` | Only call AWS with good faces | 0.65 |
| `consecutive_good_frames ≥ N` | Stability check | 15 frames (~0.5s) |
| `global_rate_limit` | Prevent burst of calls | 0.5s between calls |
| `state == tracking_unknown` | Only call once per track | State check |

## Face Quality Assessment

Quality score (0-1) is computed from:
- **Sharpness (50%)**: Laplacian variance (blur detection)
- **Brightness (25%)**: Optimal range 0.4-0.6
- **Size (25%)**: Larger faces score higher

### Quality Thresholds
- **0.55**: Minimum for face detection (`is_good`)
- **0.65**: Required for AWS call (per-track gate)

## Cost Optimization Features

### Edge-Side
1. **Per-track call limit**: Max 1 call per `trackId`
2. **Quality gating**: Only send high-quality faces
3. **Stability requirement**: 15 consecutive good frames
4. **Best-of-track buffering**: Send best face from buffer
5. **Grace period**: 10-second track buffer reduces re-entries

### Cloud-Side
1. **Idempotency keys**: Prevent duplicate enrollments
2. **Match threshold**: 95% similarity (balanced)
3. **Quality filter**: AWS auto-filters low-quality faces

### Global Rate Limiting
- Minimum 0.5s between any AWS calls
- Prevents spikes when multiple people enter simultaneously

## Database Schema

### `faces` table
```sql
face_id TEXT UNIQUE NOT NULL  -- AWS Rekognition Face ID
name TEXT NOT NULL             -- Person's name
created_at TIMESTAMP
updated_at TIMESTAMP
```

### `enrollment_requests` table (Idempotency)
```sql
idempotency_key TEXT UNIQUE NOT NULL  -- {session_id}_{track_id}
face_id TEXT NOT NULL                  -- AWS Face ID
track_id INTEGER NOT NULL              -- Local track ID
session_id TEXT NOT NULL               -- Session UUID
status TEXT NOT NULL                   -- 'completed'
created_at TIMESTAMP
```

### `recognition_log` table
```sql
face_id TEXT NOT NULL
recognized_at TIMESTAMP
confidence REAL
```

## Configuration Parameters

### Tracking
```python
track_buffer = 300 frames  # 10-second grace period
frame_rate = 30 fps
```

### Face Quality
```python
face_quality_threshold = 0.65
frames_for_stability = 15
minSize = (60, 60) pixels
minNeighbors = 4  # Haar cascade strictness
```

### AWS Calls
```python
max_aws_calls_per_track = 1
min_aws_interval = 0.5 seconds
match_threshold = 95.0%  # Rekognition similarity
```

## Example Scenarios

### Scenario 1: Person Walks By (Face Visible)
1. YOLO detects person → ByteTrack assigns `trackId=1`
2. Haar detects face, quality builds up over 15 frames
3. Quality crosses 0.65 for 15 consecutive frames
4. **AWS Call #1**: SearchFacesByImage
5. No match → IndexFaces → enrolled as "Person 1"
6. Identity persists as person moves through frame
7. Track ends after 10s out of frame

**Total AWS Calls: 2** (1 search + 1 index)

### Scenario 2: Person Re-enters (Same Session)
1. Person leaves frame, track times out after 10s
2. Person re-enters → new `trackId=2`
3. Face becomes visible again after 15 stable frames
4. **AWS Call #2**: SearchFacesByImage
5. Match found (95%+ similarity) → "Person 1"
6. No indexing needed

**Total AWS Calls: 1** (1 search only)

### Scenario 3: Brief Occlusion (Grace Period)
1. Person walking → `trackId=1` → identified
2. Person turns away / passes behind object (2 seconds)
3. **Track stays alive** (10s grace period)
4. Person reappears → same `trackId=1`
5. Identity already known → **no AWS call**

**Total AWS Calls: 0** (avoided by grace period)

## Performance Characteristics

### Latency
- Face detection: ~10ms per frame (Haar cascade)
- YOLO person detection: ~30ms per frame
- AWS Rekognition: ~200-500ms per call
- Total identification time: ~1-2 seconds from entry

### Cost (AWS Rekognition Pricing)
- **Detection**: Not used (using local Haar cascade)
- **SearchFacesByImage**: $0.001 per image
- **IndexFaces**: $0.001 per face

**Example: 100 unique people in a day**
- First visit: 100 × ($0.001 search + $0.001 index) = $0.20
- Re-visits: ~50 × $0.001 search = $0.05
- **Total: ~$0.25/day** for 100 unique people

## Tuning Recommendations

### To Reduce AWS Calls Further
- Increase `frames_for_stability` (15 → 30)
- Increase `face_quality_threshold` (0.65 → 0.70)
- Increase `track_buffer` (300 → 600 frames = 20s)

### To Improve Accuracy
- Increase `match_threshold` (95% → 98%)
- Add face pose estimation (yaw/pitch/roll checks)
- Implement local re-ID for re-entries (body features)

### To Handle High Volume
- Add per-device token bucket rate limiting
- Implement queueing for AWS calls
- Add async result handling with callbacks

## Monitoring & Logging

### Key Metrics
- `aws_calls_per_track`: Should always be ≤ 1
- `tracks_with_aws_call / total_tracks`: Percentage that got clear face
- `match_rate`: Percentage of searches that found a match
- `average_quality_score`: Track face quality distribution
- `grace_period_saves`: Tracks that didn't create new ID due to grace period

### Log Messages
- `🔍 AWS Call #1 for track {id}...`: AWS call initiated
- `✅ Track {id}: Recognized as {name} (confidence: {x}%)`: Match found
- `🆕 Track {id}: Enrolling new person...`: New enrollment
- `🔄 Track {id}: Using existing enrollment (idempotency)`: Retry detected
- `🧹 Cleaning up expired track {id} (grace period: 10s)`: Track removed

## Conclusion

This architecture achieves the goal of **minimal AWS Rekognition usage** while maintaining robust person tracking and identification. The key innovations are:

1. **Strict per-track limits** (1 call max)
2. **Grace periods** to handle occlusions
3. **Quality-first gating** to avoid wasted calls
4. **Idempotency** to prevent duplicates

The system is production-ready and cost-optimized for real-world deployment.

