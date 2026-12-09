import unittest
import tempfile
from pathlib import Path
import hashlib
import numpy as np
from src.m2_adapter import build_config, verify_video, M2Lights
from src.infractions.multi_red_light import MultiRedLightDetector

class AdapterTests(unittest.TestCase):
    def test_catalog(self):
        for kind in ('red_light','wrong_way'):
            for i in range(1,4):
                v=f'{kind}_{i:02}'
                safe=build_config(v)
                self.assertFalse(safe['red_light']['enabled'] or safe['wrong_way']['enabled'])
                exp=build_config(v,True)
                self.assertEqual(exp[kind]['enabled'],i<3)
    def test_direction(self):
        c=build_config('wrong_way_01',True)
        for lane, original in zip(c['wrong_way']['lanes'],c['m2_lanes']['lanes']):
            a, b = original['allowed_direction']
            vector = np.asarray(b) - a
            np.testing.assert_allclose(lane['direction'], vector / np.linalg.norm(vector))
            self.assertEqual(lane['calibration_status'], 'unreviewed')

    def test_local_revision_with_safe_default_and_raw_comparison(self):
        safe = build_config('red_light_01')
        self.assertFalse(safe['red_light']['enabled'])
        self.assertEqual(len(safe['m2_scene']['lanes']), 2)
        raw = build_config('red_light_01', True, raw=True)
        self.assertEqual([lane['id'] for lane in raw['red_light']['lanes']], ['voie_3'])
        local = build_config('red_light_01', True)
        self.assertEqual([lane['id'] for lane in local['red_light']['lanes']], ['voie_3', 'voie_1'])
        self.assertFalse(local['m2_scene']['association_reviewed'])
    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'video';p.write_bytes(b'abc')
            verify_video(p,hashlib.sha256(b'abc').hexdigest())
            with self.assertRaises(ValueError): verify_video(p,'0'*64)
    def test_lamps(self):
        c=build_config('red_light_02',True); scene=c['m2_scene']; detector=M2Lights(scene)
        frame=np.zeros((720,1280,3),np.uint8)
        x,y,X,Y=scene['lanes'][0]['lamp_rois']['red'];frame[y:Y,x:X]=(0,0,255)
        for i in range(3):
            states=detector.observe(dict(frame=frame,source_frame_id=i,video_timestamp_ms=i*100))
            self.assertEqual(states['signal_right'],'red' if i==2 else 'unknown')
    def test_exit_crossing(self):
        d=MultiRedLightDetector([dict(id='v',polygon=[[0,55],[100,55],[100,100],[0,100]],stop_line=[[0,50],[100,50]],light_id='r',allow_exit_crossing=True)])
        def v(y):return dict(track_id=1,position=[50,y],class_name='car',bbox=[40,y-10,60,y])
        self.assertEqual(d.detect([v(60)],{'r':'red'}),[])
        self.assertEqual(len(d.detect([v(45)],{'r':'red'})),1)
