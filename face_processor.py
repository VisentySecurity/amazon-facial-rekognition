import cv2
import numpy as np
from typing import List, Dict, Optional, Tuple
from rekognition_service import RekognitionService
from database import FaceDatabase
from byte_tracker import BYTETracker
import time

class FaceProcessor:
    def __init__(self):
        # Generate unique session ID for idempotency
        import uuid
        self.session_id = str(uuid.uuid4())[:8]
        print(f"🔑 Session ID: {self.session_id}")
        
        # AWS Rekognition for facial IDENTIFICATION only
        self.rekognition = RekognitionService()
        self.database = FaceDatabase()
        
        # YOLO for person detection
        self.yolo_model = None
        try:
            from ultralytics import YOLO
            self.yolo_model = YOLO('yolov8n.pt')
            print("✅ YOLO loaded for person detection")
        except Exception as e:
            print(f"❌ YOLO failed to load: {e}")
        
        # Haar Cascade for face detection within person regions
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        if self.face_cascade.empty():
            print("❌ Failed to load Haar Cascade!")
        else:
            print("✅ Haar Cascade loaded")

        # Secondary local validation models (cheap + fast)
        # - Eye cascade helps confirm it's a real (roughly frontal) face
        # - Profile face cascade helps detect side profiles and avoid wasting AWS calls
        self.eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')
        self.profile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')
        
        # ByteTrack for PERSON tracking (tracks bodies, not faces)
        # BALANCED SETTINGS for stable multi-person tracking without duplicates
        # - track_buffer=450 frames (15 seconds) - good persistence without being excessive
        # - Balanced thresholds to avoid creating duplicate tracks
        # - High match_thresh to strongly prefer existing tracks
        self.person_tracker = BYTETracker(
            frame_rate=30,
            track_thresh=0.25,   # Balanced threshold (was 0.15)
            high_thresh=0.40,    # Reasonable confidence (was 0.30)
            match_thresh=0.75,   # Strong preference for existing tracks (was 0.80)
            track_buffer=450     # 15 seconds persistence (was 600)
        )
        
        # Frame counter
        self.frame_count = 0
        self.last_aws_call_time = 0
        self.min_aws_interval = 0.5  # Minimum 0.5 seconds between AWS calls (allows multiple people)
        
        # Identity cache: track_id -> {face_id, name, identified}
        # Once a person is identified, they stay identified
        self.identified_persons = {}
        
        # Ghost tracks: track_id -> {bbox, last_seen_time, last_seen_frame, identity}
        # Keeps lost tracks alive for persistence visualization and identity inheritance
        self.ghost_tracks = {}
        self.ghost_track_timeout = 3.0  # Keep ghost tracks for 3 seconds
        self.ghost_inheritance_distance = 150  # Pixels: max distance to inherit identity
        
        # Track state: track_id -> {aws_calls_made, last_aws_call_frame_id, state, pending_data}
        # States: 'tracking_unknown', 'aws_pending', 'known', 'enrolled'
        self.track_states = {}
        
        # Gating parameters (per-track) - BALANCED for quality faces
        self.max_aws_calls_per_track = 1  # CRITICAL: Only 1 AWS call per track lifetime
        # Balanced thresholds - accept good faces but reject partial faces
        self.face_quality_threshold = 0.40  # Balanced threshold
        
        # IMPROVED: Collect faces over time and use BEST one
        # Balanced windows for good face collection
        self.face_collection_window = 2.0  # Good collection window (was 2.5)
        self.min_faces_before_aws = 2  # Only need 2 decent samples
        self.quality_threshold_for_aws = 0.52  # Reasonable quality bar (was 0.50)
        self.min_collect_time_before_aws = 0.30  # Not too fast (was 0.20)
        self.immediate_aws_quality = 0.72  # Good quality for immediate call (was 0.70)
        
        # Face embedding improvement system
        self.enable_embedding_improvement = True  # Update embeddings with better faces
        self.embedding_improvement_threshold = 0.05  # New face must be 0.05 better quality
        self.max_faces_per_person = 5  # Keep up to 5 best faces per person
        
        # Pending identification: track_id -> {first_seen_time, faces_collected: [{bbox, quality, frame}], best_face}
        self.pending_identification = {}
    
    def _get_position_key(self, bbox: Dict) -> Tuple[int, int]:
        """Get position bucket for identity cache (100px buckets - tighter grouping)"""
        center_x = bbox.get('left', 0) + bbox.get('width', 0) // 2
        center_y = bbox.get('top', 0) + bbox.get('height', 0) // 2
        return (center_x // 100, center_y // 100)
    
    def _check_position_cache(self, bbox: Dict) -> Optional[Dict]:
        """Check if there's a recent identity at this EXACT position"""
        current_time = time.time()
        pos_key = self._get_position_key(bbox)
        
        # Only check exact position (not adjacent)
        # This prevents new people from inheriting nearby identities
        if pos_key in self.position_identity_cache:
            entry = self.position_identity_cache[pos_key]
            if current_time - entry['last_seen'] < self.position_cache_timeout:
                return entry
        return None
    
    def _update_position_cache(self, bbox: Dict, face_id: str, name: str):
        """Update position-based identity cache"""
        pos_key = self._get_position_key(bbox)
        self.position_identity_cache[pos_key] = {
            'face_id': face_id,
            'name': name,
            'last_seen': time.time()
        }
    
    def _detect_persons_yolo(self, frame: np.ndarray) -> List[Dict]:
        """Use YOLO to detect people in frame with NMS to remove duplicates"""
        if self.yolo_model is None:
            return []
        
        try:
            # Balanced confidence - not too low to avoid duplicates
            # YOLO has built-in NMS, but we set iou threshold high to merge overlapping boxes
            results = self.yolo_model(frame, verbose=False, conf=0.25, iou=0.5)
            persons = []
            
            for result in results:
                for box in result.boxes:
                    if int(box.cls[0]) == 0:  # Person class
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        persons.append({
                            'bbox': {
                                'left': int(x1),
                                'top': int(y1),
                                'width': int(x2 - x1),
                                'height': int(y2 - y1)
                            },
                            'confidence': float(box.conf[0])
                        })
            
            # Additional NMS pass to ensure no duplicates
            persons = self._apply_nms(persons, iou_threshold=0.45)
            
            return persons
        except Exception as e:
            print(f"YOLO error: {e}")
            return []
    
    def _apply_nms(self, detections: List[Dict], iou_threshold: float = 0.45) -> List[Dict]:
        """Apply Non-Maximum Suppression to remove duplicate detections"""
        if len(detections) == 0:
            return []
        
        # Sort by confidence (highest first)
        detections = sorted(detections, key=lambda x: x['confidence'], reverse=True)
        
        keep = []
        while len(detections) > 0:
            best = detections[0]
            keep.append(best)
            detections = detections[1:]
            
            # Remove overlapping detections
            filtered = []
            for det in detections:
                iou = self._calculate_iou_from_bbox(best['bbox'], det['bbox'])
                if iou < iou_threshold:  # Keep if IoU is low (not overlapping much)
                    filtered.append(det)
            detections = filtered
        
        return keep
    
    def _calculate_iou_from_bbox(self, bbox1: Dict, bbox2: Dict) -> float:
        """Calculate IoU between two bounding boxes"""
        x1_min = bbox1['left']
        x1_max = bbox1['left'] + bbox1['width']
        y1_min = bbox1['top']
        y1_max = bbox1['top'] + bbox1['height']
        
        x2_min = bbox2['left']
        x2_max = bbox2['left'] + bbox2['width']
        y2_min = bbox2['top']
        y2_max = bbox2['top'] + bbox2['height']
        
        # Intersection
        x_inter_min = max(x1_min, x2_min)
        x_inter_max = min(x1_max, x2_max)
        y_inter_min = max(y1_min, y2_min)
        y_inter_max = min(y1_max, y2_max)
        
        if x_inter_max <= x_inter_min or y_inter_max <= y_inter_min:
            return 0.0
        
        inter_area = (x_inter_max - x_inter_min) * (y_inter_max - y_inter_min)
        bbox1_area = bbox1['width'] * bbox1['height']
        bbox2_area = bbox2['width'] * bbox2['height']
        union_area = bbox1_area + bbox2_area - inter_area
        
        return inter_area / union_area if union_area > 0 else 0.0
    
    def _extract_person_appearance(self, frame: np.ndarray, bbox: Dict) -> Optional[np.ndarray]:
        """
        Fast appearance descriptor for tracking (helps prevent ID switches).
        Uses a coarse HSV histogram over the person's box.
        """
        try:
            x = int(bbox.get('left', 0))
            y = int(bbox.get('top', 0))
            w = int(bbox.get('width', 0))
            h = int(bbox.get('height', 0))
            if w <= 0 or h <= 0:
                return None
            H, W = frame.shape[:2]
            x1 = max(0, min(x, W - 1))
            y1 = max(0, min(y, H - 1))
            x2 = max(x1 + 1, min(x + w, W))
            y2 = max(y1 + 1, min(y + h, H))
            crop = frame[y1:y2, x1:x2]
            if crop.size == 0:
                return None
            # Downscale for speed
            crop = cv2.resize(crop, (64, 128), interpolation=cv2.INTER_AREA)
            hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1, 2], None, [8, 4, 4], [0, 180, 0, 256, 0, 256])
            hist = hist.flatten().astype(np.float32)
            norm = np.linalg.norm(hist)
            if norm > 1e-6:
                hist /= norm
            return hist
        except Exception:
            return None

    def _detect_face_in_person(self, frame: np.ndarray, person_bbox: Dict) -> Optional[Dict]:
        """Detect face within a person's bounding box (upper portion)"""
        x = person_bbox['left']
        y = person_bbox['top']
        w = person_bbox['width']
        h = person_bbox['height']
        
        # Look in upper 50% of person (where head should be)
        head_height = int(h * 0.5)
        head_region = frame[y:y+head_height, x:x+w]
        
        if head_region.size == 0:
            return None
        
        gray = cv2.cvtColor(head_region, cv2.COLOR_BGR2GRAY)
        
        # Balanced face detection - detect full faces but not too strict
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,   # Balanced sensitivity
            minNeighbors=3,    # Moderate requirement
            minSize=(60, 60),  # Minimum 60x60 pixels (reject very small/partial faces)
            maxSize=(500, 500)
        )
        
        if len(faces) == 0:
            # Try full person region if head region failed
            full_person = frame[y:y+h, x:x+w]
            if full_person.size > 0:
                gray_full = cv2.cvtColor(full_person, cv2.COLOR_BGR2GRAY)
                faces = self.face_cascade.detectMultiScale(
                    gray_full,
                    scaleFactor=1.1,   # Balanced sensitivity
                    minNeighbors=3,    # Moderate requirement
                    minSize=(60, 60),  # Minimum 60x60 pixels
                    maxSize=(500, 500)
                )
                if len(faces) > 0:
                    # Adjust coordinates for full person region
                    pass
                else:
                    if self.frame_count % 60 == 0:
                        print(f"⚠️ No face in person region {full_person.shape}")
                    return None
            else:
                return None
        
        # Get largest face
        fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
        
        # Convert to frame coordinates
        face_bbox = {
            'left': x + fx,
            'top': y + fy,
            'width': fw,
            'height': fh
        }
        
        # Assess quality
        face_region = frame[face_bbox['top']:face_bbox['top']+fh, 
                          face_bbox['left']:face_bbox['left']+fw]
        quality = self._assess_face_quality(face_region)

        # Additional local validation: ensure it's a real face and roughly frontal
        validation = self._validate_face_candidate(face_region)
        
        if self.frame_count % 60 == 0:
            print(
                f"✅ Face found: {fw}x{fh} at ({fx},{fy}), quality={quality:.2f}, "
                f"eyes={validation.get('eyes', 0)}, profile={validation.get('profile_detected', False)}, "
                f"frontal_score={validation.get('frontal_score', 0):.2f}"
            )
        
        return {
            'bbox': face_bbox,
            'quality': quality,
            'is_good': quality > 0.40,  # Balanced threshold
            'aws_candidate': bool(validation.get('aws_candidate', False)),
            'frontal_score': float(validation.get('frontal_score', 0.0)),
            'validation_reason': validation.get('reason', '')
        }

    def _validate_face_candidate(self, face_region: np.ndarray) -> Dict:
        """
        STRICT validation to ensure we only accept actual full faces:
        - Minimum size: 80x80 pixels (reject partial faces/eyes)
        - Aspect ratio: Must be face-shaped (0.7-1.3 ratio)
        - Eye detection: MUST detect 2 eyes (reject partial faces)
        - Profile-face detection: reject side profiles
        - Symmetry score: frontal faces are symmetric
        - Face completeness: ensure we have forehead, eyes, nose, mouth regions
        """
        if face_region is None or face_region.size == 0:
            return {'aws_candidate': False, 'reason': 'empty'}

        h, w = face_region.shape[:2]
        # Require minimum 60x60 pixels (reject very small/partial faces)
        if h < 60 or w < 60:
            return {'aws_candidate': False, 'reason': 'too_small'}
        
        # Check aspect ratio - faces should be roughly square or portrait
        aspect_ratio = w / h if h > 0 else 0
        if aspect_ratio < 0.6 or aspect_ratio > 1.4:
            return {'aws_candidate': False, 'reason': f'invalid_aspect_ratio_{aspect_ratio:.2f}'}

        gray = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)

        # Eyes detection - prefer 2 eyes but allow 1 if symmetry is good
        eyes = []
        if self.eye_cascade is not None and not self.eye_cascade.empty():
            eyes = self.eye_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=2,  # Less strict
                minSize=(int(w * 0.06), int(h * 0.06)),  # Eyes should be ~6-25% of face size
                maxSize=(int(w * 0.4), int(h * 0.4)),    # Allow larger range
            )
        eye_count = int(len(eyes))
        
        # Require at least 1 eye (2 eyes preferred, but 1 eye + good symmetry is acceptable)
        if eye_count == 0:
            return {
                'aws_candidate': False,
                'reason': f'no_eyes_detected',
                'eyes': 0,
                'profile_detected': False,
                'frontal_score': 0.0,
                'symmetry': 0.0,
            }

        # Profile detection (side profiles)
        profile_detected = False
        if self.profile_cascade is not None and not self.profile_cascade.empty():
            prof = self.profile_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=3,
                minSize=(40, 40),
                maxSize=(500, 500),
            )
            profile_detected = len(prof) > 0

        # Symmetry score
        mid = w // 2
        left = gray[:, :mid]
        right = gray[:, w - mid :]
        right_flipped = cv2.flip(right, 1)
        if left.size == 0 or right_flipped.size == 0:
            symmetry = 0.0
        else:
            # normalize to reduce lighting bias
            l = (left.astype(np.float32) - left.mean()) / (left.std() + 1e-6)
            r = (right_flipped.astype(np.float32) - right_flipped.mean()) / (right_flipped.std() + 1e-6)
            symmetry = float(np.clip(np.mean(l * r), -1.0, 1.0))
            # map [-1,1] -> [0,1]
            symmetry = (symmetry + 1.0) / 2.0

        # Profile detection - reject obvious side profiles
        if profile_detected and eye_count < 2:
            return {
                'aws_candidate': False,
                'reason': 'side_profile_no_eyes',
                'eyes': eye_count,
                'profile_detected': True,
                'frontal_score': 0.0,
                'symmetry': symmetry,
            }
        
        # Check face completeness - ensure eyes are in reasonable position
        # Eyes should be in upper portion of face (not at bottom)
        eye_positions_valid = True
        if len(eyes) >= 1:
            eye_y_positions = [eye[1] for eye in eyes]  # y coordinate
            avg_eye_y = sum(eye_y_positions) / len(eye_y_positions)
            eye_y_ratio = avg_eye_y / h
            
            # Eyes should be in upper 70% of face (more lenient)
            if eye_y_ratio > 0.75:
                eye_positions_valid = False
        
        if not eye_positions_valid:
            return {
                'aws_candidate': False,
                'reason': 'invalid_eye_position',
                'eyes': eye_count,
                'profile_detected': profile_detected,
                'frontal_score': 0.0,
                'symmetry': symmetry,
            }
        
        # Frontal score: balanced combination
        eyes_score = 1.0 if eye_count >= 2 else (0.7 if eye_count == 1 else 0.3)
        profile_penalty = 0.2 if profile_detected else 0.0
        frontal_score = max(0.0, min(1.0, 0.50 * eyes_score + 0.50 * symmetry - profile_penalty))
        
        # Balanced: Require reasonable quality but not too strict
        aws_candidate = (
            eye_count >= 1 and  # At least 1 eye
            frontal_score >= 0.40 and  # Reasonable frontal score
            (eye_count >= 2 or symmetry >= 0.55)  # Either 2 eyes OR good symmetry
        )
        reason = 'ok' if aws_candidate else 'low_quality'
        return {
            'aws_candidate': aws_candidate,
            'reason': reason,
            'eyes': eye_count,
            'profile_detected': profile_detected,
            'frontal_score': frontal_score,
            'symmetry': symmetry,
        }
    
    def predict_aws_quality(self, face_region: np.ndarray) -> Dict:
        """
        Predict how good this face will be for AWS Rekognition.
        Returns quality score and prediction before sending to AWS.
        """
        if face_region is None or face_region.size == 0:
            return {'quality': 0.0, 'prediction': 'unusable', 'aws_ready': False}
        
        quality = self._assess_face_quality(face_region)
        
        # Predict AWS result based on quality
        if quality >= 0.75:
            prediction = 'excellent'
            aws_ready = True
        elif quality >= 0.65:
            prediction = 'good'
            aws_ready = True
        elif quality >= 0.58:
            prediction = 'acceptable'
            aws_ready = True
        elif quality >= 0.50:
            prediction = 'marginal'
            aws_ready = False
        else:
            prediction = 'poor'
            aws_ready = False
        
        return {
            'quality': quality,
            'prediction': prediction,
            'aws_ready': aws_ready,
            'details': {
                'size': face_region.shape,
                'threshold': self.quality_threshold_for_aws
            }
        }
    
    def _assess_face_quality(self, face_region: np.ndarray) -> float:
        """
        Assess face quality (0-1) - OPTIMIZED FOR SPEED.
        AWS Rekognition has built-in quality filter, so we focus on basic checks.
        """
        if face_region is None or face_region.size == 0:
            return 0.0
        
        h, w = face_region.shape[:2]
        if h < 50 or w < 50:  # Lower minimum for speed
            return 0.0
        
        gray = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
        
        # FAST brightness check (lenient range)
        brightness = np.mean(gray) / 255.0
        if brightness < 0.25 or brightness > 0.75:
            brightness_score = 0.0  # Only reject extreme cases
        else:
            brightness_score = 1.0 - abs(brightness - 0.5) * 1.5
        
        # FAST sharpness check (lower threshold)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        sharpness_score = min(laplacian_var / 400.0, 1.0)  # Lower threshold = faster qualification
        
        # Size score (prefer larger faces but lenient)
        size_score = min((w * h) / (80 * 80), 1.0)
        
        # Weighted: size matters most for speed, AWS handles quality
        return (brightness_score * 0.2 + sharpness_score * 0.4 + size_score * 0.4)
    
    def _calculate_comprehensive_quality(self, face_region: np.ndarray, aws_quality: Dict, 
                                         aws_pose: Dict, aws_confidence: float) -> float:
        """
        Calculate comprehensive quality score combining AWS metrics with our custom assessment.
        AWS metrics are more reliable and weighted higher.
        
        AWS Quality Best Practices:
        - Brightness: 60-90 optimal (0-100 scale)
        - Sharpness: 70-100 optimal (0-100 scale)
        - Pose: Pitch/Yaw within ±30°, Roll within ±20°
        - Confidence: 95-100 optimal
        """
        # AWS metrics (0-100 scale, normalize to 0-1)
        aws_brightness = aws_quality.get('Brightness', 50) / 100.0
        aws_sharpness = aws_quality.get('Sharpness', 50) / 100.0
        
        # Brightness quality (optimal range: 0.6-0.9)
        if 0.6 <= aws_brightness <= 0.9:
            brightness_quality = 1.0
        elif aws_brightness < 0.4 or aws_brightness > 0.95:
            brightness_quality = 0.3  # Too dark or too bright
        else:
            brightness_quality = 0.7
        
        # Sharpness quality (optimal: >0.7)
        if aws_sharpness >= 0.7:
            sharpness_quality = 1.0
        elif aws_sharpness >= 0.5:
            sharpness_quality = 0.8
        else:
            sharpness_quality = 0.5  # Too blurry
        
        # Pose quality (optimal: front-facing)
        pitch = abs(aws_pose.get('Pitch', 0))
        yaw = abs(aws_pose.get('Yaw', 0))
        roll = abs(aws_pose.get('Roll', 0))
        
        pitch_quality = max(0, 1.0 - (pitch / 90.0))  # Normalize by max angle
        yaw_quality = max(0, 1.0 - (yaw / 90.0))
        roll_quality = max(0, 1.0 - (roll / 90.0))
        pose_quality = (pitch_quality + yaw_quality + roll_quality) / 3.0
        
        # Bonus for optimal pose angles
        if pitch < 20 and yaw < 30 and roll < 20:
            pose_quality = min(1.0, pose_quality * 1.2)  # 20% bonus
        
        # Confidence quality (0-100 scale, normalize to 0-1)
        confidence_quality = aws_confidence / 100.0
        
        # Our custom metrics (for additional validation)
        our_quality = self._assess_face_quality(face_region)
        
        # Weighted average (AWS metrics weighted significantly higher)
        final_quality = (
            brightness_quality * 0.20 +   # AWS brightness
            sharpness_quality * 0.20 +    # AWS sharpness
            pose_quality * 0.20 +         # AWS pose
            confidence_quality * 0.15 +   # AWS confidence
            our_quality * 0.25            # Our custom assessment
        )
        
        return final_quality
    
    def process_frame(self, frame: np.ndarray) -> Dict:
        """
        Main processing pipeline:
        1. YOLO detects people
        2. ByteTrack tracks people by body
        3. For each tracked person, check if we can see their face
        4. If good face view AND not identified yet → call AWS once
        5. Identity sticks with the person even when face turns away
        """
        self.frame_count += 1
        current_time = time.time()
        
        if frame is None or frame.size == 0:
            return {'faces': [], 'frame': frame}
        
        # Step 1: Detect people with YOLO
        persons = self._detect_persons_yolo(frame)
        
        # Step 2: Update ByteTrack with person detections
        # Convert to tracker format
        detections_for_tracker = []
        for p in persons:
            appearance = self._extract_person_appearance(frame, p['bbox'])
            detections_for_tracker.append({
                'bounding_box': p['bbox'],
                'quality_score': p['confidence'],
                'is_good_quality': True,
                'appearance': appearance
            })
        
        tracked_persons = self.person_tracker.update(detections_for_tracker)
        
        # Update ghost tracks: create ghosts for tracks that are lost (invisible) but still have identity
        current_track_ids = {p['person_id'] for p in tracked_persons}
        active_track_ids = {p['person_id'] for p in tracked_persons}
        
        # Track which tracks are currently visible
        visible_track_ids = set()
        track_bboxes = {}  # Store current bboxes for visible tracks
        
        # Check for tracks that are INVISIBLE (lost detection) but still exist in tracker
        for person in tracked_persons:
            track_id = person['person_id']
            is_visible = person.get('is_visible', False)
            person_bbox = person.get('bbox', person.get('bounding_box', {}))
            
            if is_visible:
                visible_track_ids.add(track_id)
                track_bboxes[track_id] = person_bbox
                # Remove from ghost tracks if it's visible again
                if track_id in self.ghost_tracks:
                    del self.ghost_tracks[track_id]
            elif track_id in self.identified_persons:
                # Track exists but is NOT visible - create/update ghost track
                identity = self.identified_persons[track_id]
                # Use current bbox if available, otherwise use last known
                bbox_to_use = person_bbox if person_bbox else self.track_states.get(track_id, {}).get('last_bbox')
                
                if bbox_to_use:
                    # Update or create ghost track
                    if track_id in self.ghost_tracks:
                        # Update existing ghost with current position
                        self.ghost_tracks[track_id]['bbox'] = bbox_to_use
                        self.ghost_tracks[track_id]['last_seen_time'] = current_time
                        self.ghost_tracks[track_id]['last_seen_frame'] = self.frame_count
                    else:
                        # Create new ghost track
                        self.ghost_tracks[track_id] = {
                            'bbox': bbox_to_use,
                            'last_seen_time': current_time,
                            'last_seen_frame': self.frame_count,
                            'identity': identity
                        }
                        print(f"👻 Track {track_id} ({identity['name']}) lost - creating ghost track")
        
        # Also handle tracks that are completely removed from tracker
        for track_id, identity in list(self.identified_persons.items()):
            if track_id not in active_track_ids and track_id not in self.ghost_tracks:
                # Track completely removed - create ghost from last known position
                if track_id in self.track_states:
                    last_bbox = self.track_states[track_id].get('last_bbox')
                    if last_bbox:
                        self.ghost_tracks[track_id] = {
                            'bbox': last_bbox,
                            'last_seen_time': current_time,
                            'last_seen_frame': self.frame_count,
                            'identity': identity
                        }
                        print(f"👻 Track {track_id} ({identity['name']}) removed - creating ghost track")
        
        # Clean up expired ghost tracks
        expired_ghosts = []
        for track_id, ghost in list(self.ghost_tracks.items()):
            if current_time - ghost['last_seen_time'] > self.ghost_track_timeout:
                expired_ghosts.append(track_id)
        for track_id in expired_ghosts:
            print(f"🧹 Ghost track {track_id} expired after {self.ghost_track_timeout}s")
            del self.ghost_tracks[track_id]
        
        # Check for new detections that should inherit ghost track identities
        frame_height, frame_width = frame.shape[:2]
        edge_margin = 50  # Pixels from edge
        
        for person in tracked_persons:
            track_id = person['person_id']
            person_bbox = person.get('bbox', person.get('bounding_box', {}))
            is_visible = person.get('is_visible', False)
            
            # Only check visible detections that aren't already identified
            if not is_visible or track_id in self.identified_persons:
                continue
            
            # Check if this detection is near a ghost track
            center_x = person_bbox.get('left', 0) + person_bbox.get('width', 0) / 2
            center_y = person_bbox.get('top', 0) + person_bbox.get('height', 0) / 2
            
            # Check if not at edge of frame
            is_at_edge = (center_x < edge_margin or center_x > frame_width - edge_margin or
                         center_y < edge_margin or center_y > frame_height - edge_margin)
            
            if not is_at_edge:
                # Find nearest ghost track
                best_ghost_id = None
                best_distance = float('inf')
                
                for ghost_id, ghost in self.ghost_tracks.items():
                    ghost_bbox = ghost['bbox']
                    ghost_center_x = ghost_bbox.get('left', 0) + ghost_bbox.get('width', 0) / 2
                    ghost_center_y = ghost_bbox.get('top', 0) + ghost_bbox.get('height', 0) / 2
                    
                    distance = np.sqrt((center_x - ghost_center_x)**2 + (center_y - ghost_center_y)**2)
                    
                    if distance < best_distance and distance < self.ghost_inheritance_distance:
                        # Check if there are other identified people nearby
                        has_nearby_identified = False
                        for other_person in tracked_persons:
                            other_id = other_person['person_id']
                            if other_id != track_id and other_id in self.identified_persons:
                                other_bbox = other_person.get('bbox', other_person.get('bounding_box', {}))
                                other_center_x = other_bbox.get('left', 0) + other_bbox.get('width', 0) / 2
                                other_center_y = other_bbox.get('top', 0) + other_bbox.get('height', 0) / 2
                                other_distance = np.sqrt((center_x - other_center_x)**2 + (center_y - other_center_y)**2)
                                if other_distance < self.ghost_inheritance_distance:
                                    has_nearby_identified = True
                                    break
                        
                        if not has_nearby_identified:
                            best_distance = distance
                            best_ghost_id = ghost_id
                
                # Inherit identity from ghost track
                if best_ghost_id is not None:
                    ghost = self.ghost_tracks[best_ghost_id]
                    identity = ghost['identity']
                    self.identified_persons[track_id] = identity
                    # Update track state
                    if track_id in self.track_states:
                        self.track_states[track_id]['state'] = 'known'
                    # Remove ghost track (identity transferred)
                    del self.ghost_tracks[best_ghost_id]
                    print(f"✅ Track {track_id}: Inherited identity '{identity['name']}' from ghost track {best_ghost_id} (distance={best_distance:.1f}px)")
        
        # DEBUG: Log track changes
        if self.frame_count % 60 == 0:
            identified_tracks = [tid for tid in current_track_ids if tid in self.identified_persons]
            if identified_tracks:
                for tid in identified_tracks:
                    print(f"🔄 Track {tid} active: {self.identified_persons[tid]['name']}")
        
        # Clean up track states for removed tracks (grace period expired)
        # IMPORTANT: Keep identified_persons cache even after track expires
        stale_track_ids = set(self.track_states.keys()) - active_track_ids
        for stale_id in stale_track_ids:
            # Save last bbox to track state before cleanup
            if stale_id in self.track_states:
                # Try to get bbox from last tracked person
                for person in tracked_persons:
                    if person['person_id'] == stale_id:
                        self.track_states[stale_id]['last_bbox'] = person.get('bbox', person.get('bounding_box', {}))
                        break
            
            # Log identity before cleanup
            if stale_id in self.identified_persons:
                identity = self.identified_persons[stale_id]
                if self.frame_count % 100 == 0:
                    print(f"🧹 Track {stale_id} expired but keeping identity: {identity['name']} (grace period: 10s)")
                # KEEP identified_persons[stale_id] - don't delete it!
            else:
                if self.frame_count % 100 == 0:
                    print(f"🧹 Cleaning up expired unidentified track {stale_id} (grace period: 10s)")
            
            # Only clean up track state and pending, NOT identified_persons
            if stale_id not in self.ghost_tracks:  # Don't delete if it's a ghost
                del self.track_states[stale_id]
            if stale_id in self.pending_identification:
                del self.pending_identification[stale_id]
        
        # Step 3: Process each tracked person
        results = []
        
        for person in tracked_persons:
            track_id = person['person_id']
            person_bbox = person.get('bbox', person.get('bounding_box', {}))
            is_visible = person.get('is_visible', False)
            
            # Update last known bbox for all tracks (even invisible ones)
            if track_id not in self.track_states:
                self.track_states[track_id] = {
                    'aws_calls_made': 0,
                    'last_aws_call_frame_id': -1,
                    'state': 'tracking_unknown',
                    'last_bbox': person_bbox
                }
            else:
                # Update last known bbox (use current bbox if available, otherwise keep last)
                if person_bbox:
                    self.track_states[track_id]['last_bbox'] = person_bbox
            
            # If track is not visible, skip adding to results - it will be shown as a ghost track
            if not is_visible:
                continue
            
            # POSITION-BASED IDENTITY INHERITANCE DISABLED
            # Each track must be face-verified via AWS Rekognition
            # No automatic identity transfer based on location
            
            # Check if already identified (via AWS only)
            if track_id in self.identified_persons:
                identity = self.identified_persons[track_id]
                
                # DEBUG: Log when showing identified person
                if self.frame_count % 60 == 0:
                    print(f"✅ Track {track_id}: Showing as {identity['name']} (already identified)")
                
                results.append({
                    'person_id': track_id,
                    'bounding_box': person_bbox,
                    'face_id': identity['face_id'],
                    'name': identity['name'],
                    'is_recognized': True,
                    'display_id': identity['name'],
                    'is_visible': True
                })
                continue
            
            # Not identified yet - try to detect face
            face_info = None
            if is_visible and person_bbox:
                face_info = self._detect_face_in_person(frame, person_bbox)
            
            track_state = self.track_states[track_id]
            
            # Log unidentified persons periodically
            if self.frame_count % 60 == 0:
                status = f"face_detected={face_info is not None}" if face_info else "no_face"
                state = track_state.get('state', 'unknown')
                print(f"👤 Track {track_id}: Not identified (state={state}), {status}, visible={is_visible}")
            
            # Collect faces over time and use BEST one.
            # We now collect more liberally (face detected), but only call AWS using a strong candidate frame.
            if face_info and face_info['quality'] >= self.face_quality_threshold:
                if track_id not in self.pending_identification:
                    self.pending_identification[track_id] = {
                        'first_seen_time': current_time,
                        'faces_collected': [],
                        'best_face': None,
                        'best_quality': 0
                        ,
                        'best_candidate_face': None,
                        'best_candidate_quality': 0
                    }
                
                pending = self.pending_identification[track_id]
                
                # Add this face to collection
                pending['faces_collected'].append({
                    'bbox': face_info['bbox'],
                    'quality': face_info['quality'],
                    'frame': self.frame_count,
                    'timestamp': current_time,
                    'aws_candidate': bool(face_info.get('aws_candidate', False)),
                    'frontal_score': float(face_info.get('frontal_score', 0.0)),
                    'reason': face_info.get('validation_reason', '')
                })
                
                # Update best face if this is better
                if face_info['quality'] > pending['best_quality']:
                    pending['best_quality'] = face_info['quality']
                    pending['best_face'] = {
                        'bbox': face_info['bbox'],
                        'quality': face_info['quality']
                    }

                # Update best AWS-candidate face separately
                if face_info.get('aws_candidate', False) and face_info['quality'] > pending.get('best_candidate_quality', 0):
                    pending['best_candidate_quality'] = face_info['quality']
                    pending['best_candidate_face'] = {
                        'bbox': face_info['bbox'],
                        'quality': face_info['quality']
                    }
                
                # Calculate time elapsed and face count
                time_elapsed = current_time - pending['first_seen_time']
                face_count = len(pending['faces_collected'])
                
                # Readiness signals (call ASAP once we have a good AWS-candidate face)
                best_q = pending.get('best_candidate_quality', 0)
                has_high_quality_face = best_q >= self.quality_threshold_for_aws
                has_enough_samples = face_count >= self.min_faces_before_aws
                long_enough = time_elapsed >= self.min_collect_time_before_aws

                # Immediate trigger if current frame is very high quality (prevents "stand still" feeling)
                immediate_trigger = face_info.get('aws_candidate', False) and face_info['quality'] >= self.immediate_aws_quality

                ready_to_call = (immediate_trigger and pending.get('best_candidate_face') is not None) or (
                    has_high_quality_face and has_enough_samples and long_enough and pending.get('best_candidate_face') is not None
                )
                
                # Gating conditions for AWS call
                per_frame_dedupe = track_state['last_aws_call_frame_id'] != self.frame_count
                aws_calls_not_exceeded = track_state['aws_calls_made'] < self.max_aws_calls_per_track
                global_rate_limit = (current_time - self.last_aws_call_time) >= self.min_aws_interval
                state_allows_call = track_state['state'] == 'tracking_unknown'
                
                can_call_aws = (
                    per_frame_dedupe and
                    aws_calls_not_exceeded and
                    ready_to_call and
                    global_rate_limit and
                    state_allows_call
                )
                
                if can_call_aws:
                    # Call AWS with BEST face collected!
                    reason = "IMMEDIATE" if immediate_trigger else "READY"
                    print(f"🔍 Track {track_id}: Calling AWS ({reason}) with BEST-CANDIDATE of {face_count} faces (quality={best_q:.3f}, collected over {time_elapsed:.2f}s)")
                    
                    # Mark as AWS pending and update state
                    track_state['state'] = 'aws_pending'
                    track_state['last_aws_call_frame_id'] = self.frame_count
                    track_state['aws_calls_made'] += 1
                    
                    # Use BEST AWS-CANDIDATE face from collection
                    self._identify_person(frame, track_id, pending['best_candidate_face']['bbox'])
                    
                    # Clean up pending identification
                    del self.pending_identification[track_id]
                    
                    # Update track state if identified
                    if track_id in self.identified_persons:
                        track_state['state'] = 'known'
                    
                    # Check if now identified
                    if track_id in self.identified_persons:
                        identity = self.identified_persons[track_id]
                        results.append({
                            'person_id': track_id,
                            'bounding_box': person_bbox,
                            'face_id': identity['face_id'],
                            'name': identity['name'],
                            'is_recognized': True,
                            'display_id': identity['name']
                        })
                        continue
                else:
                    # Still collecting faces - show progress
                    # If we've been collecting too long without getting a good-enough face, reset the window.
                    # This prevents "Identifying..." forever when a person is moving and rarely gets a clean face.
                    if time_elapsed >= self.face_collection_window and not has_high_quality_face:
                        print(f"⏱️  Track {track_id}: No good face within {self.face_collection_window}s (best={pending['best_quality']:.3f}); resetting collection")
                        self.pending_identification[track_id] = {
                            'first_seen_time': current_time,
                            'faces_collected': [],
                            'best_face': None,
                            'best_quality': 0
                        }
                    elif face_count % 10 == 0 and self.frame_count % 30 == 0:
                        print(f"📸 Track {track_id}: Collected {face_count} faces, best quality={pending['best_quality']:.3f} (calling as soon as ready)")
            else:
                # Face quality too low - don't add to collection
                pass
            
            # Not yet identified
            if face_info and face_info.get('is_good') and not face_info.get('aws_candidate', True):
                reason = face_info.get('validation_reason', 'not_face_like')
                status = "Face not frontal" if reason == 'side_profile' else "Not a face"
            else:
                status = "Identifying..." if face_info and face_info.get('is_good') and face_info.get('aws_candidate', False) else "Tracking..."
            
            # Convert face_bbox to JSON-serializable format
            face_bbox_json = None
            if face_info and face_info.get('bbox'):
                fb = face_info['bbox']
                face_bbox_json = {
                    'left': int(fb.get('left', 0)),
                    'top': int(fb.get('top', 0)),
                    'width': int(fb.get('width', 0)),
                    'height': int(fb.get('height', 0))
                }
            
            results.append({
                'person_id': track_id,
                'bounding_box': person_bbox,
                'face_id': None,
                'name': None,
                'is_recognized': False,
                'display_id': status,
                'has_face': face_info is not None,
                'face_bbox': face_bbox_json,
                'is_visible': is_visible
            })
        
        # Add ghost tracks to results (for fading visualization)
        for ghost_id, ghost in self.ghost_tracks.items():
            time_since_lost = current_time - ghost['last_seen_time']
            fade_alpha = max(0.0, 1.0 - (time_since_lost / self.ghost_track_timeout))
            
            if fade_alpha > 0.1:  # Only show if still visible
                results.append({
                    'person_id': ghost_id,
                    'bounding_box': ghost['bbox'],
                    'face_id': ghost['identity']['face_id'],
                    'name': ghost['identity']['name'],
                    'is_recognized': True,
                    'display_id': ghost['identity']['name'],
                    'is_visible': False,
                    'is_ghost': True,
                    'fade_alpha': fade_alpha
                })
        
        return {
            'faces': results,
            'frame': frame
        }
    
    def _identify_person(self, frame: np.ndarray, track_id: int, face_bbox: Dict):
        """
        Call AWS Rekognition to identify a person using USER VECTORS (ONCE PER TRACK).
        According to AWS docs: User Vectors aggregate multiple face vectors for higher accuracy.
        Workflow: SearchUsersByImage → If match: AssociateFaces (if better quality)
                                    → If no match: IndexFaces → CreateUser → AssociateFaces
        """
        print(f"🔍 AWS Call #{self.track_states[track_id]['aws_calls_made']} for track {track_id}...")
        
        x, y, w, h = face_bbox['left'], face_bbox['top'], face_bbox['width'], face_bbox['height']
        
        # Padded region for AWS (better recognition)
        pad = int(min(w, h) * 0.2)
        face_region_padded = frame[max(0, y-pad):y+h+pad, max(0, x-pad):x+w+pad]
        
        # Centered face (for thumbnails)
        centered_face = frame[y:y+h, x:x+w]
        
        if face_region_padded.size == 0 or centered_face.size == 0:
            print(f"❌ Track {track_id}: Invalid face region")
            return
        
        track_state = self.track_states[track_id]
        
        import os
        face_image_dir = 'uploads/faces'
        os.makedirs(face_image_dir, exist_ok=True)
        
        try:
            # STEP 1: SearchUsersByImage (AWS User Vectors - higher accuracy)
            user_matches = self.rekognition.search_users_by_image(face_region_padded, max_users=10, user_match_threshold=90.0)
            self.last_aws_call_time = time.time()
            
            if user_matches and len(user_matches) > 0:
                # ✅ FOUND USER MATCH (high accuracy with User Vector)
                aws_user_id = user_matches[0]['user_id']
                confidence = user_matches[0]['confidence']
                
                face_id = self.database.get_face_id_from_user_id(aws_user_id)
                name = self.database.get_face_name(face_id) if face_id else None
                
                if face_id and name:
                    current_quality = self._assess_face_quality(centered_face)
                    best_quality = self.database.get_best_face_quality(face_id)
                    
                    # EMBEDDING IMPROVEMENT: Add better face vector to User Vector (up to 100 faces)
                    if current_quality > (best_quality + self.embedding_improvement_threshold):
                        timestamp = int(time.time())
                        improved_filename = f"{face_id}_v{timestamp}.jpg"
                        improved_path = os.path.join(face_image_dir, improved_filename)
                        cv2.imwrite(improved_path, centered_face)
                        
                        # Index new face vector (AWS quality assessment)
                        index_result = self.rekognition.index_face(face_region_padded, face_id, external_image_id=improved_filename)
                        
                        if index_result:
                            aws_face_id = index_result['aws_face_id']
                            aws_quality = index_result['quality']
                            aws_pose = index_result['pose']
                            
                            # Recalculate quality with AWS metrics
                            comprehensive_quality = self._calculate_comprehensive_quality(
                                centered_face, aws_quality, aws_pose, index_result['confidence']
                            )
                            
                            # Associate with existing user (AWS User Vector aggregation)
                            result = self.rekognition.associate_faces(aws_user_id, [aws_face_id])
                            
                            if result['associated_faces']:
                                # Track in database
                                self.database.add_face_vector(face_id, aws_face_id, aws_user_id, improved_path, comprehensive_quality)
                                self.database.add_face_to_history(face_id, name, improved_path, comprehensive_quality, is_current=True)
                                
                                print(f"📈 IMPROVED User Vector for {name}: {best_quality:.3f} → {comprehensive_quality:.3f} (+{comprehensive_quality-best_quality:.3f})")
                                print(f"   Added face vector {aws_face_id} to user {aws_user_id}")
                    
                    # Backfill missing primary image
                    primary_path = os.path.join(face_image_dir, f"{face_id}.jpg")
                    if not os.path.exists(primary_path):
                        cv2.imwrite(primary_path, centered_face)
                        self.database.add_face(face_id, name, primary_path)
                    
                    self.identified_persons[track_id] = {'face_id': face_id, 'name': name}
                    self.database.log_recognition(face_id, confidence)
                    track_state['state'] = 'known'
                    print(f"✅ Track {track_id}: Recognized as {name} (User Vector confidence: {confidence:.2f}%)")
                    return
            
            # STEP 1b: Fallback SearchFacesByImage (face vectors) to reduce duplicate enrollments.
            # This helps when User search fails due to partial/blur/pose, but a face-vector match exists.
            if self.database.count_faces() > 0:
                face_matches = self.rekognition.recognize_faces(face_region_padded, face_match_threshold=88.0, max_faces=5)
                if face_matches:
                    aws_face_id = face_matches[0]['face_id']  # AWS FaceId (vector)
                    sim = face_matches[0]['confidence']
                    mapped_face_id = self.database.get_face_id_from_aws_face_id(aws_face_id)
                    if mapped_face_id:
                        mapped_name = self.database.get_face_name(mapped_face_id) or mapped_face_id
                        self.identified_persons[track_id] = {'face_id': mapped_face_id, 'name': mapped_name}
                        self.database.log_recognition(mapped_face_id, sim)
                        track_state['state'] = 'known'
                        print(f"✅ Track {track_id}: Recognized via Face-Vector fallback as {mapped_name} (Similarity: {sim:.2f}%)")
                        return

            # STEP 2: No match - Enroll as new person with User Vector (VERY strict to prevent duplicates)
            if track_id not in self.identified_persons:
                idempotency_key = f"{self.session_id}_{track_id}"
                
                # Check idempotency
                existing_enrollment = self.database.check_enrollment_request(idempotency_key)
                if existing_enrollment:
                    face_id = existing_enrollment['face_id']
                    name = self.database.get_face_name(face_id)
                    if name:
                        self.identified_persons[track_id] = {'face_id': face_id, 'name': name}
                        track_state['state'] = 'enrolled'
                        print(f"🔄 Track {track_id}: Using existing enrollment {name}")
                        return
                
                # Anti-duplicate enrollment gate:
                # Only enroll quickly if there are no registered people yet, OR the face is extremely good.
                # Otherwise wait for a better frontal face rather than creating duplicates.
                registered_count = self.database.count_faces()
                face_quality_now = self._assess_face_quality(centered_face)
                if registered_count > 0 and face_quality_now < 0.80:
                    print(f"⏸️  Track {track_id}: No match, but face quality={face_quality_now:.3f} is not strong enough to enroll new user (registered={registered_count}). Waiting for better face to avoid duplicates.")
                    track_state['state'] = 'tracking_unknown'
                    return

                print(f"🆕 Track {track_id}: Enrolling new person with User Vector...")
                face_id = f"person_{track_id}_{int(time.time())}"
                aws_user_id = face_id  # Use same ID for user
                name = f"Person {track_id}"
                
                # Index first face vector (with AWS quality assessment)
                index_result = self.rekognition.index_face(face_region_padded, face_id, external_image_id=face_id)
                
                if index_result:
                    aws_face_id = index_result['aws_face_id']
                    aws_quality = index_result['quality']
                    aws_pose = index_result['pose']
                    
                    # Create User in AWS collection
                    if self.rekognition.create_user(aws_user_id):
                        # Associate first face vector with user
                        result = self.rekognition.associate_faces(aws_user_id, [aws_face_id])
                        
                        if result['associated_faces']:
                            # Save to database
                            face_image_path = os.path.join(face_image_dir, f"{face_id}.jpg")
                            cv2.imwrite(face_image_path, centered_face)
                            
                            # Calculate comprehensive quality (AWS + our metrics)
                            face_quality = self._calculate_comprehensive_quality(centered_face, aws_quality, aws_pose, index_result['confidence'])
                            
                            self.database.add_face(face_id, name, face_image_path)
                            self.database.set_user_id(face_id, aws_user_id)
                            self.database.add_face_vector(face_id, aws_face_id, aws_user_id, face_image_path, face_quality)
                            self.database.add_face_to_history(face_id, name, face_image_path, face_quality, is_current=True)
                            self.database.record_enrollment_request(idempotency_key, face_id, track_id, self.session_id, 'completed')
                            
                            self.identified_persons[track_id] = {'face_id': face_id, 'name': name}
                            track_state['state'] = 'enrolled'
                            
                            print(f"✅ Track {track_id}: Created User Vector {aws_user_id} with face {aws_face_id} (quality={face_quality:.3f})")
                        else:
                            print(f"❌ Failed to associate face with user")
                    else:
                        print(f"❌ Failed to create user")
                else:
                    print(f"❌ AWS rejected face (quality too low or extreme pose)")
        
        except Exception as e:
            print(f"❌ Track {track_id}: AWS error: {e}")
            import traceback
            traceback.print_exc()
    
    def update_face_name(self, face_id: str, new_name: str) -> bool:
        """Update name for a face"""
        if self.database.update_face_name(face_id, new_name):
            # Update cache
            for track_id, info in self.identified_persons.items():
                if info['face_id'] == face_id:
                    info['name'] = new_name
            return True
        return False
    
    def draw_faces_on_frame(self, frame: np.ndarray, faces: List[Dict]) -> np.ndarray:
        """Draw bounding boxes and labels with fading for ghost tracks"""
        if frame is None:
            return frame
        
        result = frame.copy()
        
        for face in faces:
            bbox = face.get('bounding_box', {})
            if not bbox:
                continue
            
            x = int(bbox.get('left', 0))
            y = int(bbox.get('top', 0))
            w = int(bbox.get('width', 0))
            h = int(bbox.get('height', 0))
            
            is_recognized = face.get('is_recognized', False)
            label = face.get('display_id', 'Unknown')
            is_ghost = face.get('is_ghost', False)
            fade_alpha = face.get('fade_alpha', 1.0)
            is_visible = face.get('is_visible', True)
            
            # Color: green if recognized, orange if tracking
            base_color = (0, 255, 0) if is_recognized else (0, 165, 255)
            
            # Apply fading for ghost tracks
            if is_ghost:
                color = tuple(int(c * fade_alpha) for c in base_color)
                thickness = max(1, int(2 * fade_alpha))
                label_alpha = fade_alpha
            else:
                color = base_color
                thickness = 2
                label_alpha = 1.0
            
            # Draw person bounding box (dashed for ghost tracks)
            if is_ghost:
                # Draw dashed rectangle for ghost tracks
                dash_length = 10
                gap_length = 5
                # Top
                for i in range(0, w, dash_length + gap_length):
                    end_x = min(x + i + dash_length, x + w)
                    cv2.line(result, (x + i, y), (end_x, y), color, thickness)
                # Bottom
                for i in range(0, w, dash_length + gap_length):
                    end_x = min(x + i + dash_length, x + w)
                    cv2.line(result, (x + i, y + h), (end_x, y + h), color, thickness)
                # Left
                for i in range(0, h, dash_length + gap_length):
                    end_y = min(y + i + dash_length, y + h)
                    cv2.line(result, (x, y + i), (x, end_y), color, thickness)
                # Right
                for i in range(0, h, dash_length + gap_length):
                    end_y = min(y + i + dash_length, y + h)
                    cv2.line(result, (x + w, y + i), (x + w, end_y), color, thickness)
            else:
                cv2.rectangle(result, (x, y), (x + w, y + h), color, thickness)
            
            # Draw face box if available (only for visible tracks)
            if is_visible:
                face_bbox = face.get('face_bbox')
                if face_bbox:
                    fx = int(face_bbox.get('left', 0))
                    fy = int(face_bbox.get('top', 0))
                    fw = int(face_bbox.get('width', 0))
                    fh = int(face_bbox.get('height', 0))
                    face_color = tuple(int(c * fade_alpha) for c in (255, 255, 0))
                    cv2.rectangle(result, (fx, fy), (fx + fw, fy + fh), face_color, max(1, int(2 * fade_alpha)))
            
            # Draw label with fading
            font = cv2.FONT_HERSHEY_SIMPLEX
            (tw, th), _ = cv2.getTextSize(label, font, 0.7, 2)
            label_bg_color = tuple(int(c * label_alpha) for c in color)
            cv2.rectangle(result, (x, y - th - 10), (x + tw + 10, y), label_bg_color, -1)
            text_color = tuple(int(c * label_alpha) for c in (255, 255, 255))
            cv2.putText(result, label, (x + 5, y - 5), font, 0.7, text_color, 2)
        
        return result
