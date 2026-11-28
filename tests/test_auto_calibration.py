import unittest
import tempfile
import json
from pathlib import Path
from src.auto_calibration.estimator import TrajectoryCollector, estimate_lanes
from auto_calibrate import build_config
from src.scene_config import load_scene_config

class AutoCalibrationTests(unittest.TestCase):
    def tracks(self):
        return {i:[(x,y) for y in (range(30,190,10) if i<5 else range(190,30,-10))] for i,x in enumerate([50,51,52,53,54,150,151,152,153,154])}
    def test_two_corridors(self):
        lanes=estimate_lanes(self.tracks(),200,220)
        self.assertEqual(len(lanes),2)
        self.assertEqual(sorted(round(l['direction'][1]) for l in lanes),[-1,1])
    def test_outlier(self):
        tracks=self.tracks(); tracks[20]=[(52,y) for y in range(190,30,-10)]
        self.assertEqual(len(estimate_lanes(tracks,200,220)),2)
    def test_empty(self):
        with self.assertRaises(ValueError): estimate_lanes({},200,220)
    def test_ambiguous(self):
        tracks={i:[(50,y) for y in (range(30,190,10) if i<5 else range(190,30,-10))] for i in range(10)}
        with self.assertRaises(ValueError): estimate_lanes(tracks,200,220)
    def test_collector(self):
        c=TrajectoryCollector(); c.update([{'track_id':1,'position':[1,2]}]); c.update([{'track_id':1,'position':[1,2]}]); self.assertEqual(c.tracks,{1:[(1,2)]})
    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config.json'; p.write_text(json.dumps(build_config('test',200,220,estimate_lanes(self.tracks(),200,220))))
            self.assertTrue(load_scene_config(p)['wrong_way']['enabled'])
    def test_perspective(self):
        tracks = {}
        for i in range(10):
            ys = range(40,200,10) if i<5 else range(190,30,-10)
            tracks[i] = [(100 + (-1 if i<5 else 1)*(.20*y+10) + (i%5-2)*(.025*y+1), y) for y in ys]
        lanes = estimate_lanes(tracks,200,220)
        self.assertEqual(len(lanes),2)
        import cv2
        import numpy as np
        for lane in lanes:
            p=sorted(lane['polygon'],key=lambda p:p[1])
            self.assertGreater(abs(p[2][0]-p[3][0]),abs(p[0][0]-p[1][0]))
        self.assertEqual(cv2.intersectConvexConvex(*[np.array(l['polygon'],np.float32) for l in lanes])[0],0)
