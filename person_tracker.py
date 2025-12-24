import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
import time

class PersonTracker:
    """
    Tracks people across frames using bounding box position and size.
    Even when face turns away, we track the person's position.
    """
    def __init__(self, max_disappeared=30, max_distance=100):
        """
        Args:
            max_disappeared: Frames a person can be missing before removing
            max_distance: Maximum distance for matching bounding boxes
        """
        self.next_id = 0
        self.trackers = {}  # {person_id: {'bbox': bbox, 'last_seen': frame_num, 'face_id': face_id, 'name': name}}
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance
        self.frame_count = 0
    
    def _calculate_distance(self, bbox1: Dict, bbox2: Dict) -> float:
        """Calculate distance between two bounding boxes (centroid distance)"""
        center1_x = bbox1['left'] + bbox1['width'] / 2
        center1_y = bbox1['top'] + bbox1['height'] / 2
        center2_x = bbox2['left'] + bbox2['width'] / 2
        center2_y = bbox2['top'] + bbox2['height'] / 2
        
        return np.sqrt((center1_x - center2_x)**2 + (center1_y - center2_y)**2)
    
    def _calculate_iou(self, bbox1: Dict, bbox2: Dict) -> float:
        """Calculate Intersection over Union (IoU) of two bounding boxes"""
        x1_min = bbox1['left']
        x1_max = bbox1['left'] + bbox1['width']
        y1_min = bbox1['top']
        y1_max = bbox1['top'] + bbox1['height']
        
        x2_min = bbox2['left']
        x2_max = bbox2['left'] + bbox2['width']
        y2_min = bbox2['top']
        y2_max = bbox2['top'] + bbox2['height']
        
        # Calculate intersection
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
    
    def update(self, detected_faces: List[Dict]) -> List[Dict]:
        """
        Update tracker with new detections.
        Returns list of tracked persons with their IDs and info.
        """
        self.frame_count += 1
        current_bboxes = [face['bounding_box'] for face in detected_faces]
        
        # If no detections, mark all as disappeared
        if len(current_bboxes) == 0:
            for person_id in list(self.trackers.keys()):
                self.trackers[person_id]['last_seen'] = self.frame_count
            # Remove old trackers
            to_remove = [pid for pid, info in self.trackers.items() 
                        if self.frame_count - info['last_seen'] > self.max_disappeared]
            for pid in to_remove:
                del self.trackers[pid]
            return []
        
        # Match detected faces to existing trackers
        matched_tracker_ids = set()
        matched_detection_indices = set()
        
        # Try to match each detection to an existing tracker
        for det_idx, det_bbox in enumerate(current_bboxes):
            best_match_id = None
            best_iou = 0.0
            
            for person_id, tracker_info in self.trackers.items():
                if person_id in matched_tracker_ids:
                    continue
                
                tracker_bbox = tracker_info['bbox']
                iou = self._calculate_iou(det_bbox, tracker_bbox)
                
                if iou > best_iou and iou > 0.3:  # Minimum IoU threshold
                    best_iou = iou
                    best_match_id = person_id
            
            if best_match_id is not None:
                # Update existing tracker
                self.trackers[best_match_id]['bbox'] = det_bbox
                self.trackers[best_match_id]['last_seen'] = self.frame_count
                # Update face info if available
                if detected_faces[det_idx].get('face_id'):
                    self.trackers[best_match_id]['face_id'] = detected_faces[det_idx].get('face_id')
                if detected_faces[det_idx].get('name'):
                    self.trackers[best_match_id]['name'] = detected_faces[det_idx].get('name')
                
                matched_tracker_ids.add(best_match_id)
                matched_detection_indices.add(det_idx)
        
        # Create new trackers for unmatched detections
        for det_idx, det_bbox in enumerate(current_bboxes):
            if det_idx not in matched_detection_indices:
                person_id = self.next_id
                self.next_id += 1
                self.trackers[person_id] = {
                    'bbox': det_bbox,
                    'last_seen': self.frame_count,
                    'face_id': detected_faces[det_idx].get('face_id'),
                    'name': detected_faces[det_idx].get('name')
                }
        
        # Remove old trackers that haven't been seen
        to_remove = [pid for pid, info in self.trackers.items() 
                    if self.frame_count - info['last_seen'] > self.max_disappeared]
        for pid in to_remove:
            del self.trackers[pid]
        
        # Return tracked persons
        tracked_persons = []
        for person_id, info in self.trackers.items():
            # Find corresponding detection if still visible
            is_visible = False
            face_info = {}
            for det_idx, det_bbox in enumerate(current_bboxes):
                if self._calculate_iou(info['bbox'], det_bbox) > 0.3:
                    is_visible = True
                    face_info = detected_faces[det_idx]
                    break
            
            tracked_persons.append({
                'person_id': person_id,
                'bounding_box': info['bbox'],
                'face_id': info.get('face_id'),
                'name': info.get('name'),
                'is_visible': is_visible,
                'frames_since_seen': self.frame_count - info['last_seen'],
                'face_info': face_info if is_visible else {}
            })
        
        return tracked_persons


