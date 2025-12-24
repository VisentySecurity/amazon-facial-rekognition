# Amazon Rekognition API Rate Limits & How We Handle Them

## 📊 API Rate Limits

Amazon Rekognition has strict rate limits to prevent API abuse:

### Face Detection API (`DetectFaces`)
- **Limit:** 5 TPS (Transactions Per Second)
- **What it means:** Maximum 5 face detection calls per second
- **At 30 FPS:** We can only process ~1 out of every 6 frames

### Face Recognition API (`SearchFacesByImage`)
- **Limit:** 20 TPS (Transactions Per Second)
- **What it means:** Maximum 20 face recognition calls per second
- **At 30 FPS:** We can process ~2 out of every 3 frames

## 🛡️ How We Prevent API Overload

### 1. Frame Skipping
- **Detection:** Process every 6th frame (~5 FPS)
- **Recognition:** Process every 2nd frame (~15 FPS)
- **Video Display:** Still shows all frames at 30 FPS (no API calls needed)

### 2. Time-Based Throttling
- **Minimum interval between detection calls:** 0.2 seconds (ensures ≤5 TPS)
- **Minimum interval between recognition calls:** 0.05 seconds (ensures ≤20 TPS)
- Even if frame skipping allows it, we wait for the minimum interval

### 3. Caching
- When we skip API calls, we use the last detected/recognized faces
- Faces are drawn on every frame, even when API wasn't called
- This provides smooth video display while respecting limits

### 4. Error Handling
- If we hit a `ThrottlingException`, we:
  - Wait before retrying (exponential backoff)
  - Log the error
  - Continue processing without crashing

## 💰 Cost Considerations

### Pricing (as of 2024)
- **Face Detection:** $1.00 per 1,000 images
- **Face Recognition (Search):** $1.00 per 1,000 images searched

### With Our Rate Limiting
- **Detection:** ~5 calls/second = ~432,000 calls/day = ~$432/day (if running 24/7)
- **Recognition:** ~15 calls/second = ~1,296,000 calls/day = ~$1,296/day (if running 24/7)

**Recommendation:** For production, consider:
- Processing only when motion is detected
- Processing at intervals (e.g., every 2-5 seconds)
- Using local face detection first, then API for recognition only

## 🔧 Configuration

You can adjust rate limiting in `config.py`:

```python
FRAMES_TO_SKIP_BEFORE_DETECTION = 6  # Higher = fewer API calls
FRAMES_TO_SKIP_BEFORE_RECOGNITION = 2  # Higher = fewer API calls
```

**Current Settings:**
- Detection: Every 6th frame (~5 FPS) = **~5 TPS** ✅ Within limit
- Recognition: Every 2nd frame (~15 FPS) = **~15 TPS** ✅ Within limit

## 📈 Monitoring

The system logs:
- When rate limits are hit
- API call frequency
- Errors and retries

Check logs with:
```bash
tail -f server.log | grep -E "(Rate limit|Throttling|Error)"
```

## ✅ Summary

- ✅ We stay **well within** API limits (5 TPS detection, 15 TPS recognition)
- ✅ Video displays smoothly at 30 FPS
- ✅ Face detection/recognition happens at safe intervals
- ✅ Automatic retry with backoff if limits are exceeded
- ✅ Cost-effective by skipping unnecessary frames

The system is designed to be safe, efficient, and cost-conscious while providing real-time face recognition!


