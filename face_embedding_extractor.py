import cv2
import numpy as np
from typing import Optional, Tuple
import hashlib

class FaceEmbeddingExtractor:
    """
    Extract face embeddings from detected faces.
    Uses a simple feature extraction method based on face region characteristics.
    For production, you might want to use a pre-trained face recognition model.
    """
    
    def __init__(self):
        # We'll use a combination of face region features as embedding
        # In production, consider using face_recognition library or a trained model
        pass
    
    def extract_embedding(self, face_region: np.ndarray) -> Optional[np.ndarray]:
        """
        Extract embedding from face region.
        Returns a feature vector representing the face.
        """
        if face_region.size == 0:
            return None
        
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
            
            # Resize to standard size for consistent features
            standard_size = (128, 128)
            resized = cv2.resize(gray, standard_size)
            
            # Extract multiple features
            features = []
            
            # 1. Histogram features (captures brightness distribution)
            hist = cv2.calcHist([resized], [0], None, [256], [0, 256])
            features.extend(hist.flatten()[:64])  # Use first 64 bins
            
            # 2. LBP (Local Binary Pattern) features (texture)
            lbp = self._local_binary_pattern(resized)
            lbp_hist = cv2.calcHist([lbp], [0], None, [256], [0, 256])
            features.extend(lbp_hist.flatten()[:64])
            
            # 3. Gradient features (edge information)
            grad_x = cv2.Sobel(resized, cv2.CV_64F, 1, 0, ksize=3)
            grad_y = cv2.Sobel(resized, cv2.CV_64F, 0, 1, ksize=3)
            gradient_magnitude = np.sqrt(grad_x**2 + grad_y**2)
            grad_features = np.mean(gradient_magnitude), np.std(gradient_magnitude)
            features.extend(grad_features)
            
            # 4. DCT (Discrete Cosine Transform) features (frequency domain)
            dct = cv2.dct(np.float32(resized))
            dct_features = dct[:16, :16].flatten()  # Use low-frequency components
            features.extend(dct_features[:32])
            
            # 5. Face region statistics
            features.extend([
                np.mean(resized),
                np.std(resized),
                np.median(resized),
                np.min(resized),
                np.max(resized)
            ])
            
            # Convert to numpy array and normalize
            embedding = np.array(features, dtype=np.float32)
            
            # Normalize to unit vector for better comparison
            norm = np.linalg.norm(embedding)
            if norm > 0:
                embedding = embedding / norm
            
            return embedding
        except Exception as e:
            print(f"Error extracting embedding: {e}")
            return None
    
    def _local_binary_pattern(self, image: np.ndarray, radius: int = 1, n_points: int = 8) -> np.ndarray:
        """Calculate Local Binary Pattern"""
        try:
            # Simple LBP implementation
            lbp = np.zeros_like(image)
            h, w = image.shape
            
            for i in range(radius, h - radius):
                for j in range(radius, w - radius):
                    center = image[i, j]
                    code = 0
                    for k in range(n_points):
                        angle = 2 * np.pi * k / n_points
                        x = int(i + radius * np.cos(angle))
                        y = int(j + radius * np.sin(angle))
                        if x < h and y < w:
                            if image[x, y] >= center:
                                code |= (1 << k)
                    lbp[i, j] = code
            
            return lbp.astype(np.uint8)
        except Exception as e:
            # Fallback to simpler method
            return image
    
    def generate_person_id(self, embedding: np.ndarray) -> str:
        """Generate a unique person ID from embedding"""
        # Use hash of embedding for unique ID
        embedding_str = str(embedding.tobytes())
        hash_obj = hashlib.md5(embedding_str.encode())
        return f"person_{hash_obj.hexdigest()[:12]}"


