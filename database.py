import sqlite3
import json
from typing import List, Dict, Optional

class FaceDatabase:
    def __init__(self, db_path: str = 'face_database.db'):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create faces table - stores AWS User IDs and names
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS faces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                face_id TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                face_image_path TEXT,
                aws_user_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create aws_face_vectors table - stores individual face vectors associated with users
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS aws_face_vectors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                face_id TEXT NOT NULL,
                aws_face_id TEXT UNIQUE NOT NULL,
                aws_user_id TEXT NOT NULL,
                image_path TEXT NOT NULL,
                quality_score REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (face_id) REFERENCES faces(face_id)
            )
        ''')
        
        # Create recognition_log table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS recognition_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                face_id TEXT NOT NULL,
                recognized_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                confidence REAL,
                FOREIGN KEY (face_id) REFERENCES faces(face_id)
            )
        ''')
        
        # Create idempotency table to prevent duplicate enrollments
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS enrollment_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                idempotency_key TEXT UNIQUE NOT NULL,
                face_id TEXT NOT NULL,
                track_id INTEGER NOT NULL,
                session_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT NOT NULL,
                FOREIGN KEY (face_id) REFERENCES faces(face_id)
            )
        ''')
        
        # Create face history table - track all face embeddings used over time
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS face_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                face_id TEXT NOT NULL,
                person_name TEXT NOT NULL,
                image_path TEXT NOT NULL,
                quality_score REAL NOT NULL,
                is_current BOOLEAN DEFAULT 0,
                aws_face_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (face_id) REFERENCES faces(face_id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_face(self, face_id: str, name: str, face_image_path: str = None) -> bool:
        """Add a new face with a name (AWS Face ID) and optionally a face image"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO faces (face_id, name, face_image_path, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ''', (face_id, name, face_image_path))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error adding face: {e}")
            return False
    
    def get_face_name(self, face_id: str) -> Optional[str]:
        """Get the name associated with a face_id (AWS Face ID)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT name FROM faces WHERE face_id = ?', (face_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None

    def get_face(self, face_id: str) -> Optional[Dict]:
        """Get a registered face record by face_id"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                'SELECT face_id, name, face_image_path, aws_user_id, created_at, updated_at FROM faces WHERE face_id = ?',
                (face_id,),
            )
            row = cursor.fetchone()
            conn.close()
            if not row:
                return None
            return {
                'face_id': row[0],
                'name': row[1],
                'face_image_path': row[2],
                'aws_user_id': row[3],
                'created_at': row[4],
                'updated_at': row[5],
            }
        except Exception as e:
            print(f"Error getting face: {e}")
            return None
    
    def update_face_name(self, face_id: str, new_name: str) -> bool:
        """Update the name for a face"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE faces 
                SET name = ?, updated_at = CURRENT_TIMESTAMP
                WHERE face_id = ?
            ''', (new_name, face_id))
            conn.commit()
            conn.close()
            return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating face name: {e}")
            return False
    
    def get_all_faces(self) -> List[Dict]:
        """Get all registered faces"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT face_id, name, face_image_path, created_at, updated_at FROM faces')
        results = cursor.fetchall()
        conn.close()
        
        return [
            {
                'face_id': row[0],
                'name': row[1],
                'face_image_path': row[2],
                'created_at': row[3],
                'updated_at': row[4]
            }
            for row in results
        ]

    def count_faces(self) -> int:
        """Count registered people in local DB."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM faces')
            n = cursor.fetchone()[0]
            conn.close()
            return int(n or 0)
        except Exception as e:
            print(f"Error counting faces: {e}")
            return 0
    
    def log_recognition(self, face_id: str, confidence: float):
        """Log a face recognition event"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO recognition_log (face_id, confidence)
            VALUES (?, ?)
        ''', (face_id, confidence))
        conn.commit()
        conn.close()

    def get_recognition_log(self, face_id: str, limit: int = 50) -> List[Dict]:
        """Get recent recognition events for a person"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                '''
                SELECT recognized_at, confidence
                FROM recognition_log
                WHERE face_id = ?
                ORDER BY recognized_at DESC
                LIMIT ?
                ''',
                (face_id, limit),
            )
            rows = cursor.fetchall()
            conn.close()
            return [{'recognized_at': r[0], 'confidence': r[1]} for r in rows]
        except Exception as e:
            print(f"Error getting recognition log: {e}")
            return []
    
    def delete_face(self, face_id: str) -> bool:
        """Delete a face from the database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM faces WHERE face_id = ?', (face_id,))
            conn.commit()
            deleted = cursor.rowcount > 0
            conn.close()
            return deleted
        except Exception as e:
            print(f"Error deleting face: {e}")
            return False
    
    def merge_faces(self, keep_face_id: str, delete_face_ids: list) -> bool:
        """Merge multiple face entries into one (delete duplicates)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            for face_id in delete_face_ids:
                if face_id != keep_face_id:
                    cursor.execute('DELETE FROM faces WHERE face_id = ?', (face_id,))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error merging faces: {e}")
            return False
    
    def check_enrollment_request(self, idempotency_key: str) -> Optional[Dict]:
        """
        Check if an enrollment request with this idempotency key already exists.
        Returns the existing enrollment if found, None otherwise.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT face_id, status, created_at 
                FROM enrollment_requests 
                WHERE idempotency_key = ?
            ''', (idempotency_key,))
            result = cursor.fetchone()
            conn.close()
            
            if result:
                return {
                    'face_id': result[0],
                    'status': result[1],
                    'created_at': result[2]
                }
            return None
        except Exception as e:
            print(f"Error checking enrollment request: {e}")
            return None
    
    def record_enrollment_request(self, idempotency_key: str, face_id: str, 
                                   track_id: int, session_id: str, status: str = 'completed') -> bool:
        """
        Record an enrollment request with an idempotency key.
        This prevents duplicate enrollments from retries.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO enrollment_requests 
                (idempotency_key, face_id, track_id, session_id, status)
                VALUES (?, ?, ?, ?, ?)
            ''', (idempotency_key, face_id, track_id, session_id, status))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error recording enrollment request: {e}")
            return False
    
    def add_face_to_history(self, face_id: str, person_name: str, image_path: str, 
                            quality_score: float, is_current: bool = True, aws_face_id: str = None) -> bool:
        """Add a face image to the history for tracking embedding improvements"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Mark all previous faces as not current if this is current
            if is_current:
                cursor.execute('''
                    UPDATE face_history 
                    SET is_current = 0 
                    WHERE face_id = ?
                ''', (face_id,))
            
            # Add new face to history
            cursor.execute('''
                INSERT INTO face_history 
                (face_id, person_name, image_path, quality_score, is_current, aws_face_id)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (face_id, person_name, image_path, quality_score, is_current, aws_face_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error adding face to history: {e}")
            return False
    
    def get_face_history(self, face_id: str) -> List[Dict]:
        """Get all face images used for this person over time"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, image_path, quality_score, is_current, aws_face_id, created_at
                FROM face_history
                WHERE face_id = ?
                ORDER BY created_at DESC
            ''', (face_id,))
            results = cursor.fetchall()
            conn.close()
            
            return [
                {
                    'id': row[0],
                    'image_path': row[1],
                    'quality_score': row[2],
                    'is_current': bool(row[3]),
                    'aws_face_id': row[4],
                    'created_at': row[5]
                }
                for row in results
            ]
        except Exception as e:
            print(f"Error getting face history: {e}")
            return []
    
    def get_best_face_quality(self, face_id: str) -> float:
        """Get the current best quality score for a person"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT MAX(quality_score)
                FROM face_history
                WHERE face_id = ? AND is_current = 1
            ''', (face_id,))
            result = cursor.fetchone()
            conn.close()
            return result[0] if result and result[0] else 0.0
        except Exception as e:
            print(f"Error getting best face quality: {e}")
            return 0.0
    
    def add_face_vector(self, face_id: str, aws_face_id: str, aws_user_id: str, 
                        image_path: str, quality_score: float) -> bool:
        """Add a face vector (AWS Face ID) associated with a user"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO aws_face_vectors 
                (face_id, aws_face_id, aws_user_id, image_path, quality_score)
                VALUES (?, ?, ?, ?, ?)
            ''', (face_id, aws_face_id, aws_user_id, image_path, quality_score))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error adding face vector: {e}")
            return False
    
    def get_face_vectors(self, face_id: str) -> List[Dict]:
        """Get all AWS face vectors for a person"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT aws_face_id, aws_user_id, image_path, quality_score, created_at
                FROM aws_face_vectors
                WHERE face_id = ?
                ORDER BY quality_score DESC
            ''', (face_id,))
            results = cursor.fetchall()
            conn.close()
            
            return [
                {
                    'aws_face_id': row[0],
                    'aws_user_id': row[1],
                    'image_path': row[2],
                    'quality_score': row[3],
                    'created_at': row[4]
                }
                for row in results
            ]
        except Exception as e:
            print(f"Error getting face vectors: {e}")
            return []

    def get_face_id_from_aws_face_id(self, aws_face_id: str) -> Optional[str]:
        """Map AWS FaceId (vector) -> our internal face_id."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT face_id FROM aws_face_vectors WHERE aws_face_id = ?', (aws_face_id,))
            row = cursor.fetchone()
            conn.close()
            return row[0] if row else None
        except Exception as e:
            print(f"Error mapping aws_face_id: {e}")
            return None
    
    def get_user_id(self, face_id: str) -> Optional[str]:
        """Get AWS User ID for a person"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT aws_user_id FROM faces WHERE face_id = ?', (face_id,))
            result = cursor.fetchone()
            conn.close()
            return result[0] if result and result[0] else None
        except Exception as e:
            print(f"Error getting user ID: {e}")
            return None
    
    def set_user_id(self, face_id: str, aws_user_id: str) -> bool:
        """Set AWS User ID for a person"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE faces 
                SET aws_user_id = ?
                WHERE face_id = ?
            ''', (aws_user_id, face_id))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error setting user ID: {e}")
            return False
    
    def get_face_id_from_user_id(self, aws_user_id: str) -> Optional[str]:
        """Get our internal face_id from AWS User ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT face_id FROM faces WHERE aws_user_id = ?', (aws_user_id,))
            result = cursor.fetchone()
            conn.close()
            return result[0] if result else None
        except Exception as e:
            print(f"Error getting face ID from user ID: {e}")
            return None

