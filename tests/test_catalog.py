import unittest
from detection.run_dataset import ROOT, load_catalog
from detection.lanes import LaneMap
from detection.scene import SceneAnalyzer


class TestCatalog(unittest.TestCase):
    def test_all_six_videos_have_explicit_status(self):
        entries=load_catalog(ROOT/'configs/videos/index.json')
        self.assertEqual({e['video_id'] for e in entries}, {f'{kind}_{i:02d}' for kind in ('red_light','wrong_way') for i in (1,2,3)})
        night=next(e for e in entries if e['video_id']=='wrong_way_03')
        self.assertEqual(night['status'],'unavailable')
        self.assertIsNone(night['lanes']);self.assertIsNone(night['scene'])

    def test_configs_consistent_and_not_certified(self):
        for e in load_catalog(ROOT/'configs/videos/index.json'):
            lanes=LaneMap.from_file(ROOT/e['lanes']) if e['lanes'] else None
            scene=SceneAnalyzer.from_file(ROOT/e['scene']) if e['scene'] else None
            for obj in (lanes,scene):
                if obj:self.assertEqual(obj.config['camera_id'],e['camera_id'])
            if lanes:
                self.assertEqual(lanes.config['reference_source_sha256'],e['source_sha256'])
                self.assertTrue(all(not l['direction_reviewed'] for l in lanes.config['lanes']))
            if scene:
                self.assertEqual(scene.config['source_sha256'],e['source_sha256'])
                self.assertFalse(scene.config['association_reviewed'])
                self.assertTrue(all(l['lane_id'] in {a['lane_id'] for a in lanes.config['lanes']} for l in scene.config['lanes']))
                if e['video_id']=='red_light_03':
                    self.assertTrue(all(l['stop_line'] is None for l in scene.config['lanes']))
