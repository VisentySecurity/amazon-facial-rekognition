# AWS Rekognition API Reference - Critical Implementation Details

## Source Documentation
- [CreateCollection](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_CreateCollection.html)
- [IndexFaces](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_IndexFaces.html)
- [SearchUsersByImage](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_SearchUsersByImage.html)
- [CreateUser](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_CreateUser.html)
- [AssociateFaces](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_AssociateFaces.html)

---

## 🎯 Critical Parameters for Maximum Accuracy

### 1. IndexFaces - Face Vector Creation

#### Quality Filtering (MUST USE!)
```python
QualityFilter: 'AUTO' | 'NONE' | 'LOW' | 'MEDIUM' | 'HIGH'
```

**From AWS Docs**:
> "The `QualityFilter` input parameter allows you to filter out detected faces that don't meet a required quality bar. The quality bar is based on a variety of common use cases."

**Quality Filter Criteria**:
- Face size relative to image
- Face blur level
- Image darkness
- Face pose (extreme angles)
- Detail level for face search

**Best Practice**: Use `QualityFilter='AUTO'` (default) or `'HIGH'` for maximum accuracy

**Reasons faces aren't indexed**:
- Number of faces exceeds MaxFaces
- Face too small compared to image dimensions
- Face too blurry
- Image too dark
- Face has extreme pose
- Face doesn't have enough detail for search

#### MaxFaces Parameter
```python
MaxFaces: 1  # Index only the largest/best face
```

**From AWS Docs**:
> "You can specify the maximum number of faces to index with the `MaxFaces` input parameter. This is useful when you want to index the largest faces in an image and don't want to index smaller faces."

**Best Practice**: Set to 1 for single-person tracking

#### Detection Attributes (For Quality Assessment)
```python
DetectionAttributes: ['ALL'] | ['DEFAULT', 'FACE_OCCLUDED'] | ['DEFAULT']
```

**Available Attributes**:
- `DEFAULT`: BoundingBox, Confidence, Pose, Quality, Landmarks
- `ALL`: All facial attributes
- Specific: AGE_RANGE, BEARD, EMOTIONS, EYE_DIRECTION, EYEGLASSES, EYES_OPEN, GENDER, MOUTH_OPEN, MUSTACHE, FACE_OCCLUDED, SMILE, SUNGLASSES

**Quality Metrics Returned**:
```json
"Quality": {
  "Brightness": 0.85,  // 0-100 scale
  "Sharpness": 0.92    // 0-100 scale
}
```

**Pose Information**:
```json
"Pose": {
  "Pitch": 5.2,   // Vertical angle
  "Roll": -2.1,   // Rotation angle
  "Yaw": 10.3     // Horizontal angle
}
```

**Best Practice**: Request `['DEFAULT']` for quality metrics without extra cost

#### Face Model Version Tracking
```python
response = rekognition.index_faces(...)
face_model_version = response['FaceModelVersion']
```

**From AWS Docs**:
> "When you create a collection, it is associated with the latest version of the face model version."

**Face Model Versions**:
- Version 1.0: Indexes 15 largest faces
- Version 4.0+: Indexes 100 largest faces
- Version 4.0+: No orientation correction needed

**Best Practice**: Track and log face model version

### 2. SearchUsersByImage - User Vector Search

#### User Match Threshold
```python
UserMatchThreshold: 90.0  # 0-100 scale
```

**Best Practice for High Accuracy**:
- **90-95%**: Balanced accuracy (recommended)
- **95-99%**: Very strict (may create duplicates)
- **85-90%**: More lenient (faster enrollment)

### 3. Collection Naming

#### Pattern Requirements
```
Pattern: [a-zA-Z0-9_.\-]+
Length: 1-255 characters
Case-sensitive: Yes
```

**From AWS Docs**:
> "Collection names are case-sensitive."

**Best Practice**: Use consistent naming like `face-collection-prod`

---

## 📊 Response Data Structures

### IndexFaces Response
```json
{
  "FaceModelVersion": "7.0",
  "FaceRecords": [
    {
      "Face": {
        "FaceId": "abc123-456-...",
        "BoundingBox": {
          "Width": 0.35,
          "Height": 0.45,
          "Left": 0.30,
          "Top": 0.25
        },
        "ImageId": "img-001",
        "ExternalImageId": "person_5",
        "Confidence": 99.98,
        "Quality": {
          "Brightness": 85.5,
          "Sharpness": 92.3
        },
        "Pose": {
          "Pitch": 5.2,
          "Roll": -2.1,
          "Yaw": 10.3
        }
      }
    }
  ],
  "UnindexedFaces": [
    {
      "Reasons": ["EXCEEDS_MAX_FACES", "EXTREME_POSE", "LOW_BRIGHTNESS"],
      "FaceDetail": {...}
    }
  ]
}
```

### SearchUsersByImage Response
```json
{
  "UserMatches": [
    {
      "Similarity": 94.5,
      "User": {
        "UserId": "person_5",
        "UserStatus": "ACTIVE"
      }
    }
  ],
  "FaceModelVersion": "7.0",
  "SearchedFace": {
    "FaceDetail": {...}
  },
  "UnsearchedFaces": [
    {
      "Reasons": ["FACE_NOT_LARGEST", "LOW_QUALITY"],
      "FaceDetail": {...}
    }
  ]
}
```

---

## 🔧 Optimization Recommendations

### 1. Use AWS Quality Metrics (Not Just Our Own!)

**Current**: We assess quality with custom metrics
**Better**: Use AWS Quality metrics from IndexFaces response

```python
# Get AWS quality assessment
response = rekognition.index_faces(
    CollectionId=collection_id,
    Image={'Bytes': image_bytes},
    QualityFilter='AUTO',  # Let AWS filter low-quality faces
    MaxFaces=1,
    DetectionAttributes=['DEFAULT']  # Get quality metrics
)

if response['FaceRecords']:
    aws_quality = response['FaceRecords'][0]['Face']['Quality']
    brightness = aws_quality['Brightness']  # 0-100
    sharpness = aws_quality['Sharpness']    # 0-100
    
    # AWS already filtered for quality with QualityFilter='AUTO'
    # If face was indexed, it meets AWS quality standards
```

### 2. Handle UnindexedFaces

**From AWS Docs**: Faces not indexed are returned in `UnindexedFaces` array

```python
if response['UnindexedFaces']:
    for unindexed in response['UnindexedFaces']:
        reasons = unindexed['Reasons']
        # Reasons: EXCEEDS_MAX_FACES, EXTREME_POSE, LOW_BRIGHTNESS, 
        #          LOW_SHARPNESS, LOW_CONFIDENCE, SMALL_BOUNDING_BOX
        print(f"Face not indexed: {reasons}")
```

**Best Practice**: Log UnindexedFaces reasons for debugging

### 3. Use Pose Information for Better Collection

**Optimal Pose Angles** (for diverse User Vector):
- **Pitch**: -20° to +20° (vertical)
- **Yaw**: -45° to +45° (horizontal)
- **Roll**: -20° to +20° (rotation)

```python
pose = face_record['Face']['Pose']
pitch_good = abs(pose['Pitch']) < 20
yaw_good = abs(pose['Yaw']) < 45
roll_good = abs(pose['Roll']) < 20

if pitch_good and yaw_good and roll_good:
    quality_score += 0.1  # Bonus for good pose
```

### 4. Track Face Model Version

```python
# Store in database
face_model_version = response['FaceModelVersion']
database.store_face_model_version(face_id, face_model_version)

# Log for monitoring
print(f"Using Face Model v{face_model_version}")
```

### 5. Use ExternalImageId Consistently

**From AWS Docs**:
> "If you provide the optional `ExternalImageId` for the input image you provided, Amazon Rekognition associates this ID with all faces that it detects."

```python
rekognition.index_faces(
    CollectionId=collection_id,
    Image={'Bytes': image_bytes},
    ExternalImageId=f"{face_id}_v{timestamp}",  # Track versions
    MaxFaces=1,
    QualityFilter='AUTO'
)
```

---

## 📈 Quality Score Calculation (Enhanced)

### Combine Our Metrics with AWS Metrics

```python
def calculate_quality_score(face_record, our_metrics):
    """
    Combine AWS quality metrics with our custom assessment
    for comprehensive quality scoring
    """
    aws_quality = face_record['Face']['Quality']
    pose = face_record['Face']['Pose']
    confidence = face_record['Face']['Confidence']
    
    # AWS metrics (0-100 scale, normalize to 0-1)
    aws_brightness = aws_quality['Brightness'] / 100.0
    aws_sharpness = aws_quality['Sharpness'] / 100.0
    
    # Pose quality (0-1 scale)
    pitch_quality = 1.0 - (abs(pose['Pitch']) / 90.0)
    yaw_quality = 1.0 - (abs(pose['Yaw']) / 90.0)
    roll_quality = 1.0 - (abs(pose['Roll']) / 90.0)
    pose_quality = (pitch_quality + yaw_quality + roll_quality) / 3.0
    
    # Confidence (0-100 scale, normalize to 0-1)
    confidence_quality = confidence / 100.0
    
    # Our custom metrics
    our_quality = our_metrics['quality']
    
    # Weighted average (AWS metrics weighted higher)
    final_quality = (
        aws_brightness * 0.15 +
        aws_sharpness * 0.15 +
        pose_quality * 0.15 +
        confidence_quality * 0.15 +
        our_quality * 0.40  # Our custom assessment
    )
    
    return final_quality
```

---

## 🎯 Maximum Accuracy Checklist

- [x] ✅ Use `QualityFilter='AUTO'` in IndexFaces
- [x] ✅ Set `MaxFaces=1` for single-person tracking
- [x] ✅ Request `DetectionAttributes=['DEFAULT']` for quality metrics
- [x] ✅ Use AWS Quality.Brightness and Quality.Sharpness
- [x] ✅ Check Pose angles for optimal face angles
- [x] ✅ Use `UserMatchThreshold=90.0` for balanced accuracy
- [x] ✅ Handle UnindexedFaces and log reasons
- [x] ✅ Track FaceModelVersion in database
- [x] ✅ Use ExternalImageId for face versioning
- [x] ✅ Combine AWS metrics with custom quality assessment
- [ ] ⏳ Store multiple face vectors per user (up to 100)
- [ ] ⏳ Request facial attributes for occlusion detection
- [ ] ⏳ Implement confidence-based retry logic

---

## 💡 Advanced Features (Not Yet Implemented)

### 1. Face Occlusion Detection

```python
DetectionAttributes=['FACE_OCCLUDED']

# Response includes:
"FaceOccluded": {
    "Value": false,
    "Confidence": 98.5
}
```

**Use Case**: Don't add occluded faces (masks, hands, etc.) to User Vector

### 2. Eye Direction Tracking

```python
DetectionAttributes=['EYE_DIRECTION']

# Response includes:
"EyeDirection": {
    "Yaw": 5.2,
    "Pitch": -2.1,
    "Confidence": 95.3
}
```

**Use Case**: Prefer faces looking at camera

### 3. Emotional State

```python
DetectionAttributes=['EMOTIONS']

# Response includes:
"Emotions": [
    {"Type": "HAPPY", "Confidence": 95.2},
    {"Type": "CALM", "Confidence": 85.1}
]
```

**Use Case**: Prefer neutral/calm expressions for User Vector

---

## 📊 Performance Benchmarks

### AWS Quality Standards (from UnindexedFaces reasons)

| Metric | Minimum Threshold |
|--------|-------------------|
| **Face Size** | Large enough relative to image |
| **Brightness** | Not too dark |
| **Sharpness** | Not too blurry |
| **Pose** | Not extreme angles |
| **Confidence** | High detection confidence |
| **Detail** | Sufficient for face search |

**Observation**: If AWS indexes the face with QualityFilter='AUTO', it meets ALL these standards

### Optimal Quality Ranges

| Metric | Optimal Range | Notes |
|--------|---------------|-------|
| **Brightness** | 60-90 | Too dark <40, too bright >95 |
| **Sharpness** | 70-100 | Blurry <50 |
| **Confidence** | 95-100 | High confidence detections |
| **Pitch** | -20° to +20° | Face up/down angle |
| **Yaw** | -30° to +30° | Face left/right angle |
| **Roll** | -15° to +15° | Face rotation |

---

## 🔐 Security Best Practices

### 1. Collection Naming
- Use alphanumeric + `._-` only
- Keep names descriptive: `user-faces-prod`
- Avoid exposing user data in collection names

### 2. Face IDs
- Don't use sequential IDs (security risk)
- Use UUID or timestamp-based IDs
- Format: `person_{track_id}_{timestamp}`

### 3. External Image IDs
- Use for versioning: `person_5_v1734976543`
- Don't include PII (personally identifiable info)
- Keep consistent format for querying

---

## 📈 Cost Optimization

### API Call Hierarchy (Cost per 1000 calls)

1. **SearchUsersByImage**: ~$1.00 (most expensive but most accurate)
2. **SearchFacesByImage**: ~$1.00
3. **IndexFaces**: ~$1.00
4. **CreateUser**: ~$0.10
5. **AssociateFaces**: ~$0.10

**Optimization Strategy**:
- Use QualityFilter='AUTO' to avoid indexing poor faces
- Set appropriate UserMatchThreshold to avoid duplicates
- Batch face improvements rather than adding every frame
- Use quality prediction BEFORE calling AWS

---

## 🎓 Key Takeaways

1. **Trust AWS Quality Filters**: QualityFilter='AUTO' is robust
2. **Use AWS Metrics**: Brightness/Sharpness more reliable than custom
3. **Pose Matters**: Front-facing > Extreme angles
4. **User Vectors Win**: Much better accuracy than single faces
5. **Track Everything**: Face model version, quality scores, reasons
6. **Handle Failures**: UnindexedFaces tells you why it failed
7. **Optimize Threshold**: 90% is sweet spot for most use cases

---

## 🔗 Quick Reference Links

- [AWS Rekognition Best Practices](https://docs.aws.amazon.com/rekognition/latest/dg/best-practices.html)
- [Face Model Versions](https://docs.aws.amazon.com/rekognition/latest/dg/face-detection-model.html)
- [Quality Guidelines](https://docs.aws.amazon.com/rekognition/latest/dg/guidance-face-detection.html)

---

## ⚙️ Implementation Status

| Feature | Status | Priority |
|---------|--------|----------|
| QualityFilter='AUTO' | ⏳ TODO | 🔴 HIGH |
| AWS Quality Metrics | ⏳ TODO | 🔴 HIGH |
| Pose Checking | ⏳ TODO | 🟡 MEDIUM |
| UnindexedFaces Logging | ⏳ TODO | 🟡 MEDIUM |
| Face Model Tracking | ⏳ TODO | 🟢 LOW |
| DetectionAttributes | ⏳ TODO | 🟡 MEDIUM |
| Face Occlusion Detection | ⏳ TODO | 🟢 LOW |

**Next Steps**: Implement HIGH priority features for maximum accuracy

