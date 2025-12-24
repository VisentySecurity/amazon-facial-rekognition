import boto3
import cv2
import numpy as np
from typing import List, Dict, Optional, Tuple
import base64
import os
import time
from config import AWS_REGION, REKOGNITION_COLLECTION_ID, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY

class RekognitionService:
    def __init__(self):
        # Configure boto3 with credentials if provided
        if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
            self.rekognition = boto3.client(
                'rekognition',
                region_name=AWS_REGION,
                aws_access_key_id=AWS_ACCESS_KEY_ID,
                aws_secret_access_key=AWS_SECRET_ACCESS_KEY
            )
        else:
            # Use default credential chain (environment variables, ~/.aws/credentials, IAM role, etc.)
            self.rekognition = boto3.client(
                'rekognition',
                region_name=AWS_REGION
            )
        self.collection_id = REKOGNITION_COLLECTION_ID
        self._ensure_collection_exists()
        
        # API call tracking
        self.api_calls = {
            'detect_faces': 0,
            'search_faces': 0,
            'search_users': 0,
            'index_faces': 0,
            'delete_faces': 0,
            'list_faces': 0,
            'create_user': 0,
            'associate_faces': 0,
            'create_collection': 0,
            'delete_collection': 0,
            'total': 0
        }
        self.session_start = time.time()
    
    def get_api_stats(self) -> Dict:
        """Get API call statistics"""
        elapsed = time.time() - self.session_start
        return {
            'calls': self.api_calls.copy(),
            'session_duration_seconds': int(elapsed),
            'calls_per_minute': round(self.api_calls['total'] / max(elapsed / 60, 1), 2)
        }
    
    def reset_stats(self):
        """Reset API call statistics"""
        for key in self.api_calls:
            self.api_calls[key] = 0
        self.session_start = time.time()
    
    def _track_call(self, call_type: str):
        """Track an API call"""
        self.api_calls[call_type] = self.api_calls.get(call_type, 0) + 1
        self.api_calls['total'] += 1
    
    def _ensure_collection_exists(self):
        """Create the face collection if it doesn't exist"""
        try:
            collections = self.rekognition.list_collections()
            if self.collection_id not in collections.get('CollectionIds', []):
                self._track_call('create_collection')
                self.rekognition.create_collection(CollectionId=self.collection_id)
                print(f"Created collection: {self.collection_id}")
        except Exception as e:
            print(f"Error ensuring collection exists: {e}")

    def reset_collection(self) -> bool:
        """
        HARD RESET: Delete and recreate the collection.
        This wipes ALL stored face vectors and user vectors in Rekognition.

        References:
        - CreateCollection: https://docs.aws.amazon.com/rekognition/latest/APIReference/API_CreateCollection.html
        """
        try:
            self._track_call('delete_collection')
            self.rekognition.delete_collection(CollectionId=self.collection_id)
            print(f"🧹 Deleted collection: {self.collection_id}")
        except Exception as e:
            # If it doesn't exist or can't be deleted, continue to create.
            print(f"⚠️  Could not delete collection (may not exist): {e}")

        try:
            self._track_call('create_collection')
            self.rekognition.create_collection(CollectionId=self.collection_id)
            print(f"✅ Recreated collection: {self.collection_id}")
            return True
        except Exception as e:
            print(f"❌ Failed to recreate collection: {e}")
            return False
    
    def _frame_to_bytes(self, frame: np.ndarray) -> bytes:
        """Convert OpenCV frame to bytes for Rekognition API"""
        _, buffer = cv2.imencode('.jpg', frame)
        return buffer.tobytes()
    
    def detect_faces(self, frame: np.ndarray) -> List[Dict]:
        """Detect faces in a frame"""
        try:
            self._track_call('detect_faces')
            image_bytes = self._frame_to_bytes(frame)
            
            response = self.rekognition.detect_faces(
                Image={'Bytes': image_bytes},
                Attributes=['ALL']
            )
            
            faces = []
            for face_detail in response.get('FaceDetails', []):
                bbox = face_detail['BoundingBox']
                faces.append({
                    'bounding_box': {
                        'left': int(bbox['Left'] * frame.shape[1]),
                        'top': int(bbox['Top'] * frame.shape[0]),
                        'width': int(bbox['Width'] * frame.shape[1]),
                        'height': int(bbox['Height'] * frame.shape[0])
                    },
                    'confidence': face_detail['Confidence'],
                    'face_detail': face_detail
                })
            
            return faces
        except self.rekognition.exceptions.ThrottlingException as e:
            print(f"⚠️  Rate limit exceeded for face detection: {e}")
            print("   Waiting before retry...")
            time.sleep(1)  # Wait 1 second before retry
            return []
        except Exception as e:
            print(f"Error detecting faces: {e}")
            return []
    
    def create_user(self, user_id: str) -> bool:
        """Create a user in the collection for storing multiple face vectors"""
        try:
            self._track_call('create_user')
            response = self.rekognition.create_user(
                CollectionId=self.collection_id,
                UserId=user_id
            )
            return response.get('ResponseMetadata', {}).get('HTTPStatusCode') == 200
        except self.rekognition.exceptions.ResourceAlreadyExistsException:
            print(f"User {user_id} already exists")
            return True
        except Exception as e:
            print(f"Error creating user: {e}")
            return False
    
    def associate_faces(self, user_id: str, face_ids: List[str]) -> Dict:
        """Associate face vectors with a user for improved accuracy"""
        try:
            self._track_call('associate_faces')
            response = self.rekognition.associate_faces(
                CollectionId=self.collection_id,
                UserId=user_id,
                FaceIds=face_ids
            )
            return {
                'associated_faces': response.get('AssociatedFaces', []),
                'unsuccessful_faces': response.get('UnsuccessfulFaceAssociations', [])
            }
        except Exception as e:
            print(f"Error associating faces: {e}")
            return {'associated_faces': [], 'unsuccessful_faces': []}
    
    def search_users_by_image(self, frame: np.ndarray, max_users: int = 10, 
                               user_match_threshold: float = 90.0) -> List[Dict]:
        """
        Search for users (more accurate than individual face search).
        Uses user vectors which aggregate multiple face vectors per person.
        """
        try:
            self._track_call('search_users')
            image_bytes = self._frame_to_bytes(frame)
            
            response = self.rekognition.search_users_by_image(
                CollectionId=self.collection_id,
                Image={'Bytes': image_bytes},
                MaxUsers=max_users,
                UserMatchThreshold=user_match_threshold,
                QualityFilter='AUTO'
            )
            
            matched_users = []
            for match in response.get('UserMatches', []):
                matched_users.append({
                    'user_id': match['User']['UserId'],
                    'confidence': match['Similarity'],
                    'user_status': match['User'].get('UserStatus', 'ACTIVE')
                })
            
            return matched_users
        except self.rekognition.exceptions.ResourceNotFoundException as e:
            # Collection might not have users yet, fall back to face search
            print(f"No users in collection yet, falling back to face search")
            return []
        except self.rekognition.exceptions.ThrottlingException as e:
            print(f"⚠️  Rate limit exceeded for user search: {e}")
            time.sleep(0.5)
            return []
        except Exception as e:
            print(f"Error searching users: {e}")
            return []
    
    def recognize_faces(self, frame: np.ndarray, face_match_threshold: float = 90.0, max_faces: int = 10) -> List[Dict]:
        """Recognize faces (face vectors) in a frame using the collection."""
        try:
            self._track_call('search_faces')
            image_bytes = self._frame_to_bytes(frame)
            
            response = self.rekognition.search_faces_by_image(
                CollectionId=self.collection_id,
                Image={'Bytes': image_bytes},
                MaxFaces=max_faces,
                FaceMatchThreshold=float(face_match_threshold)
            )
            
            recognized_faces = []
            for match in response.get('FaceMatches', []):
                recognized_faces.append({
                    'face_id': match['Face']['FaceId'],
                    'confidence': match['Similarity'],
                    'bounding_box': match['Face'].get('BoundingBox', {})
                })
            
            return recognized_faces
        except self.rekognition.exceptions.ThrottlingException as e:
            print(f"⚠️  Rate limit exceeded for face recognition: {e}")
            print("   Waiting before retry...")
            time.sleep(0.5)  # Wait 0.5 seconds before retry
            return []
        except Exception as e:
            print(f"Error recognizing faces: {e}")
            return []
    
    def index_face(self, frame: np.ndarray, face_id: str, external_image_id: Optional[str] = None) -> Optional[Dict]:
        """
        Index a face in the collection using AWS best practices.
        Returns dict with AWS FaceId and quality metrics if successful, None otherwise.
        
        AWS Best Practices:
        - QualityFilter='AUTO': Let AWS filter low-quality faces
        - MaxFaces=1: Index only the best/largest face
        - DetectionAttributes=['DEFAULT']: Get quality metrics (Brightness, Sharpness, Pose)
        """
        try:
            self._track_call('index_faces')
            image_bytes = self._frame_to_bytes(frame)
            
            response = self.rekognition.index_faces(
                CollectionId=self.collection_id,
                Image={'Bytes': image_bytes},
                ExternalImageId=external_image_id or face_id,
                MaxFaces=1,
                QualityFilter='AUTO',  # AWS filters low-quality faces automatically
                DetectionAttributes=['DEFAULT']  # Get Brightness, Sharpness, Pose, Quality
            )
            
            # Log face model version
            face_model_version = response.get('FaceModelVersion', 'unknown')
            
            # Handle successfully indexed faces
            if response.get('FaceRecords') and len(response['FaceRecords']) > 0:
                face_record = response['FaceRecords'][0]['Face']
                
                aws_face_id = face_record['FaceId']
                quality = face_record.get('Quality', {})
                pose = face_record.get('Pose', {})
                confidence = face_record.get('Confidence', 0)
                
                # Log AWS quality assessment
                print(f"   AWS Quality: Brightness={quality.get('Brightness', 0):.1f}, "
                      f"Sharpness={quality.get('Sharpness', 0):.1f}, "
                      f"Confidence={confidence:.1f}%")
                print(f"   AWS Pose: Pitch={pose.get('Pitch', 0):.1f}°, "
                      f"Yaw={pose.get('Yaw', 0):.1f}°, "
                      f"Roll={pose.get('Roll', 0):.1f}°")
                print(f"   Face Model: v{face_model_version}")
                
                return {
                    'aws_face_id': aws_face_id,
                    'quality': quality,
                    'pose': pose,
                    'confidence': confidence,
                    'face_model_version': face_model_version
                }
            
            # Handle faces that weren't indexed (quality too low)
            if response.get('UnindexedFaces'):
                for unindexed in response['UnindexedFaces']:
                    reasons = unindexed.get('Reasons', [])
                    print(f"⚠️  AWS did not index face. Reasons: {', '.join(reasons)}")
                    # Reasons can be: EXCEEDS_MAX_FACES, EXTREME_POSE, LOW_BRIGHTNESS,
                    #                 LOW_SHARPNESS, LOW_CONFIDENCE, SMALL_BOUNDING_BOX
            
            return None
        except Exception as e:
            print(f"Error indexing face: {e}")
            return None
    
    def delete_face(self, face_id: str) -> bool:
        """Delete a face from the collection"""
        try:
            self._track_call('delete_faces')
            self.rekognition.delete_faces(
                CollectionId=self.collection_id,
                FaceIds=[face_id]
            )
            return True
        except Exception as e:
            print(f"Error deleting face: {e}")
            return False
    
    def list_faces_in_collection(self) -> List[Dict]:
        """List all faces in the collection"""
        try:
            self._track_call('list_faces')
            faces = []
            response = self.rekognition.list_faces(
                CollectionId=self.collection_id,
                MaxResults=1000
            )
            
            for face in response.get('Faces', []):
                faces.append({
                    'face_id': face['FaceId'],
                    'external_image_id': face.get('ExternalImageId', ''),
                    'confidence': face.get('Confidence', 0)
                })
            
            return faces
        except Exception as e:
            print(f"Error listing faces: {e}")
            return []
    
    def delete_all_faces(self) -> int:
        """Delete all faces from the collection"""
        try:
            faces = self.list_faces_in_collection()
            if not faces:
                return 0
            
            face_ids = [f['face_id'] for f in faces]
            
            # Delete in batches of 100 (AWS limit)
            deleted_count = 0
            for i in range(0, len(face_ids), 100):
                batch = face_ids[i:i+100]
                self._track_call('delete_faces')
                self.rekognition.delete_faces(
                    CollectionId=self.collection_id,
                    FaceIds=batch
                )
                deleted_count += len(batch)
            
            return deleted_count
        except Exception as e:
            print(f"Error deleting all faces: {e}")
            return 0
    
    def detect_and_recognize(self, frame: np.ndarray) -> Tuple[List[Dict], List[Dict]]:
        """Detect all faces and recognize known faces in one call"""
        detected = self.detect_faces(frame)
        recognized = self.recognize_faces(frame)
        
        # Match detected faces with recognized faces
        # This is a simplified matching - in production you'd want more sophisticated matching
        return detected, recognized
