"""
ByteTrack-based person tracker for multi-object tracking.
Adapted for face tracking with bounding boxes.
"""
import numpy as np
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import time

class BYTETracker:
    """
    ByteTrack tracker for tracking people across frames.
    Uses Kalman filtering and IoU matching for robust tracking.
    """
    def __init__(self, frame_rate=30, track_thresh=0.3, high_thresh=0.5, match_thresh=0.5, 
                 track_buffer=300, mot_thresh=0.7):
        """
        Args:
            frame_rate: Video frame rate
            track_thresh: Detection confidence threshold (lower = more detections kept)
            high_thresh: High confidence threshold
            match_thresh: Matching threshold for IoU (lower = more lenient matching)
            track_buffer: Buffer frames for track recovery (300 = 10 seconds at 30fps)
            mot_thresh: MOT (Multiple Object Tracking) threshold
        """
        self.frame_rate = frame_rate
        self.track_thresh = track_thresh
        self.high_thresh = high_thresh
        self.match_thresh = match_thresh
        self.track_buffer = track_buffer  # Keep tracks for 10 seconds even if not visible
        self.mot_thresh = mot_thresh
        
        self.frame_id = 0
        self.tracked_tracks = []  # Confirmed tracks
        self.lost_tracks = []  # Lost tracks
        self.removed_tracks = []  # Removed tracks
        
        self.next_id = 0
    
    def _get_center(self, bbox: Dict) -> Tuple[float, float]:
        """Get center point of bounding box"""
        return (
            bbox['left'] + bbox['width'] / 2,
            bbox['top'] + bbox['height'] / 2
        )
    
    def _get_area(self, bbox: Dict) -> float:
        """Get area of bounding box"""
        return bbox['width'] * bbox['height']
    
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

    def _center_dist_cost(self, bbox1: Dict, bbox2: Dict) -> float:
        """
        Normalized center distance cost in [0, 1+].
        Helps reduce ID switches when IoU is temporarily low but the motion is consistent.
        """
        c1x = bbox1['left'] + bbox1['width'] / 2.0
        c1y = bbox1['top'] + bbox1['height'] / 2.0
        c2x = bbox2['left'] + bbox2['width'] / 2.0
        c2y = bbox2['top'] + bbox2['height'] / 2.0

        dx = c1x - c2x
        dy = c1y - c2y
        dist = np.sqrt(dx * dx + dy * dy)

        # normalize by average box diagonal (avoid huge penalty for large boxes)
        d1 = np.sqrt(max(1.0, bbox1['width'] ** 2 + bbox1['height'] ** 2))
        d2 = np.sqrt(max(1.0, bbox2['width'] ** 2 + bbox2['height'] ** 2))
        denom = (d1 + d2) / 2.0
        return dist / max(1.0, denom)

    def _appearance_cost(self, a1: Optional[np.ndarray], a2: Optional[np.ndarray]) -> float:
        """
        Appearance cost in [0, 1]. Lower is better.
        If either embedding is missing, return a neutral cost.
        """
        if a1 is None or a2 is None:
            return 0.35
        try:
            v1 = a1.astype(np.float32)
            v2 = a2.astype(np.float32)
            n1 = np.linalg.norm(v1)
            n2 = np.linalg.norm(v2)
            if n1 < 1e-6 or n2 < 1e-6:
                return 0.35
            sim = float(np.dot(v1, v2) / (n1 * n2))
            sim = max(-1.0, min(1.0, sim))
            return float((1.0 - sim) / 2.0)
        except Exception:
            return 0.35
    
    def _linear_assignment(self, cost_matrix: np.ndarray, thresh: float) -> Tuple[List, List, List]:
        """
        Hungarian algorithm for linear assignment.
        Simplified version using greedy matching.
        """
        if cost_matrix.size == 0:
            return [], list(range(cost_matrix.shape[0])), list(range(cost_matrix.shape[1]))
        
        matches = []
        unmatched_a = list(range(cost_matrix.shape[0]))
        unmatched_b = list(range(cost_matrix.shape[1]))
        
        # Greedy matching
        while len(unmatched_a) > 0 and len(unmatched_b) > 0:
            min_cost = float('inf')
            min_i = -1
            min_j = -1
            
            for i in unmatched_a:
                for j in unmatched_b:
                    if cost_matrix[i, j] < min_cost:
                        min_cost = cost_matrix[i, j]
                        min_i = i
                        min_j = j
            
            if min_cost <= thresh:
                matches.append([min_i, min_j])
                unmatched_a.remove(min_i)
                unmatched_b.remove(min_j)
            else:
                break
        
        return matches, unmatched_a, unmatched_b
    
    def update(self, detections: List[Dict]) -> List[Dict]:
        """
        Update tracker with new detections.
        
        Args:
            detections: List of detections, each with 'bounding_box', 'quality_score', 'is_good_quality'
        
        Returns:
            List of tracked objects with person_id, bounding_box, is_visible, etc.
        """
        self.frame_id += 1
        
        # Separate detections by confidence
        detections_high = []
        detections_low = []
        
        for det in detections:
            quality_score = det.get('quality_score', 0.0)
            is_good_quality = det.get('is_good_quality', False)
            
            # Use quality score as confidence
            conf = quality_score if is_good_quality else quality_score * 0.5
            
            if conf >= self.high_thresh:
                detections_high.append(det)
            elif conf >= self.track_thresh:
                detections_low.append(det)
        
        # Update confirmed tracks
        activated_tracks = []
        refind_tracks = []
        lost_tracks = []
        removed_tracks = []
        
        # Match high confidence detections with tracked tracks
        if len(self.tracked_tracks) > 0:
            track_bboxes = [t['bbox'] for t in self.tracked_tracks]
            det_bboxes_high = [d['bounding_box'] for d in detections_high]
            
            if len(det_bboxes_high) > 0:
                # Calculate cost matrix - balanced approach
                # Emphasize IoU for nearby detections, appearance for re-identification
                cost_matrix = np.zeros((len(track_bboxes), len(det_bboxes_high)))
                for i, track_bbox in enumerate(track_bboxes):
                    for j, det_bbox in enumerate(det_bboxes_high):
                        iou_cost = 1.0 - self._calculate_iou(track_bbox, det_bbox)
                        dist_cost = self._center_dist_cost(track_bbox, det_bbox)
                        app_cost = self._appearance_cost(
                            self.tracked_tracks[i].get('appearance'),
                            detections_high[j].get('appearance'),
                        )
                        # Balanced weighting: IoU is most important, appearance helps with re-ID
                        cost_matrix[i, j] = 0.50 * iou_cost + 0.15 * dist_cost + 0.35 * app_cost
                
                # Balanced matching threshold
                matches, unmatched_tracks, unmatched_dets = self._linear_assignment(
                    cost_matrix, 1.0 - self.match_thresh
                )
                
                # Update matched tracks
                for match in matches:
                    track_idx, det_idx = match
                    track = self.tracked_tracks[track_idx]
                    det = detections_high[det_idx]
                    
                    # Update track
                    track['bbox'] = det['bounding_box']
                    track['last_seen'] = self.frame_id
                    track['face_info'] = det
                    track['is_visible'] = True
                    if det.get('appearance') is not None:
                        track['appearance'] = det.get('appearance')
                    activated_tracks.append(track)
                
                # Handle unmatched tracks (lost)
                for track_idx in unmatched_tracks:
                    track = self.tracked_tracks[track_idx]
                    if track['last_seen'] < self.frame_id - self.track_buffer:
                        removed_tracks.append(track)
                    else:
                        track['is_visible'] = False
                        lost_tracks.append(track)
                
                # Handle unmatched detections (new tracks)
                for det_idx in unmatched_dets:
                    new_track = {
                        'person_id': self.next_id,
                        'bbox': detections_high[det_idx]['bounding_box'],
                        'last_seen': self.frame_id,
                        'face_info': detections_high[det_idx],
                        'is_visible': True,
                        'face_id': None,
                        'name': None,
                        'is_identified': False,
                        'appearance': detections_high[det_idx].get('appearance')
                    }
                    self.next_id += 1
                    activated_tracks.append(new_track)
            else:
                # No detections, mark all as lost
                for track in self.tracked_tracks:
                    if track['last_seen'] < self.frame_id - self.track_buffer:
                        removed_tracks.append(track)
                    else:
                        track['is_visible'] = False
                        lost_tracks.append(track)
        else:
            # No existing tracks, create new ones from high confidence detections
            for det in detections_high:
                new_track = {
                    'person_id': self.next_id,
                    'bbox': det['bounding_box'],
                    'last_seen': self.frame_id,
                    'face_info': det,
                    'is_visible': True,
                    'face_id': None,
                    'name': None,
                    'is_identified': False,
                    'appearance': det.get('appearance')
                }
                self.next_id += 1
                activated_tracks.append(new_track)
        
        # Match low confidence detections with lost tracks
        if len(self.lost_tracks) > 0 and len(detections_low) > 0:
            lost_bboxes = [t['bbox'] for t in self.lost_tracks]
            det_bboxes_low = [d['bounding_box'] for d in detections_low]
            
            cost_matrix = np.zeros((len(lost_bboxes), len(det_bboxes_low)))
            for i, lost_bbox in enumerate(lost_bboxes):
                for j, det_bbox in enumerate(det_bboxes_low):
                    iou_cost = 1.0 - self._calculate_iou(lost_bbox, det_bbox)
                    dist_cost = self._center_dist_cost(lost_bbox, det_bbox)
                    app_cost = self._appearance_cost(
                        self.lost_tracks[i].get('appearance'),
                        detections_low[j].get('appearance'),
                    )
                    # Higher emphasis on appearance for lost track recovery
                    cost_matrix[i, j] = 0.35 * iou_cost + 0.15 * dist_cost + 0.50 * app_cost
            
            # Slightly more permissive for recovering lost tracks
            matches, unmatched_lost, unmatched_dets_low = self._linear_assignment(
                cost_matrix, 1.0 - self.match_thresh + 0.10
            )
            
            # Reactivate matched lost tracks
            for match in matches:
                lost_idx, det_idx = match
                track = self.lost_tracks[lost_idx]
                det = detections_low[det_idx]
                
                track['bbox'] = det['bounding_box']
                track['last_seen'] = self.frame_id
                track['face_info'] = det
                track['is_visible'] = True
                if det.get('appearance') is not None:
                    track['appearance'] = det.get('appearance')
                refind_tracks.append(track)
        
        # Update track lists
        self.tracked_tracks = [t for t in activated_tracks + refind_tracks 
                              if t not in removed_tracks]
        self.lost_tracks = [t for t in lost_tracks 
                           if t not in refind_tracks and t not in removed_tracks]
        self.removed_tracks.extend(removed_tracks)
        
        # Return all active tracks
        return self.tracked_tracks + self.lost_tracks

