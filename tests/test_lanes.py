import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np
from detection.lanes import LaneMap, draw_lanes, source_digest, validate_lanes


def config():
    return dict(schema_version='lanes-1.0', camera_id='test', view_id='view', image_size=[100,100],
                reference_source_sha256='0'*64, lanes=[dict(lane_id='voie_1', polygon=[[0,0],[50,0],[50,99],[0,99]],
                allowed_direction=[[25,80],[25,20]], direction_reviewed=True),
                dict(lane_id='voie_2', polygon=[[50,0],[99,0],[99,99],[50,99]],
                allowed_direction=[[75,20],[75,80]], direction_reviewed=True)])


def packet():
    return dict(frame=np.zeros((100,100,3),np.uint8), camera_id='test')


class TestLanes(unittest.TestCase):
    def test_two_lanes_boundary_and_outside(self):
        c=config(); c['lanes'][0]['polygon']=[[0,10],[50,10],[50,99],[0,99]]
        m=LaneMap(c)
        r=m.analyze(packet(),[{'bbox':b} for b in ([10,10,30,50],[60,10,90,50],[40,10,60,50],[0,0,10,5])])
        self.assertEqual([a['lane_id'] for a in r['lane_assignments']], ['voie_1','voie_2',None,None])
        self.assertEqual([a['status'] for a in r['lane_assignments']], ['assigned','assigned','ambiguous','outside'])
        self.assertFalse(r['lane_assignments'][0]['usable_for_rules'])
        self.assertEqual(r['lanes'][1]['allowed_direction'], [[75,20],[75,80]])
        draw_lanes(packet()['frame'],r)

    def test_overlap_is_ambiguous(self):
        c=config(); c['lanes'][1]['polygon']=[[20,0],[99,0],[99,99],[20,99]]
        r=LaneMap(c).analyze(packet(),[dict(bbox=[25,10,35,50])])
        self.assertEqual(r['lane_assignments'][0]['status'],'ambiguous')

    def test_geometry_validation(self):
        invalids=[[[0,0],[90,90],[0,90],[90,0]], [[0,0],[10,10],[20,20]],
                  [[0,0],[50,0],[50,100]], [[0,0],[50,0],[50,0],[0,99]]]
        for polygon in invalids:
            c=config();c['lanes'][0]['polygon']=polygon
            with self.assertRaises(ValueError):validate_lanes(c)
        for direction in ([[25,20],[25,20]], [[80,20],[80,80]], [[float('nan'),20],[25,80]]):
            c=config();c['lanes'][0]['allowed_direction']=direction
            with self.assertRaises(ValueError):validate_lanes(c)
        c=config();c['lanes'][1]['lane_id']='voie_1'
        with self.assertRaises(ValueError):validate_lanes(c)

    def test_source_reuse_and_review(self):
        with tempfile.TemporaryDirectory() as d:
            original=Path(d)/'first';original.write_bytes(b'first')
            other=Path(d)/'other';other.write_bytes(b'other')
            c=config();c['reference_source_sha256']=source_digest(original)
            m=LaneMap(c);m.verify_source(original)
            self.assertTrue(m.analyze(packet(),[dict(bbox=[10,10,30,50])])['lane_assignments'][0]['usable_for_rules'])
            with self.assertRaises(ValueError):m.verify_source(other)
            self.assertFalse(m.source_verified)
            m.verify_source(other,confirm_same_view=True)
            self.assertTrue(m.source_verified)
            m.config['lanes'][0]['direction_reviewed']=False
            self.assertFalse(m.analyze(packet(),[dict(bbox=[10,10,30,50])])['lane_assignments'][0]['usable_for_rules'])
            p=packet();p['camera_id']='other'
            with self.assertRaises(ValueError):m.analyze(p,[])
            p=packet();p['frame']=np.zeros((50,50,3),np.uint8)
            with self.assertRaises(ValueError):m.analyze(p,[])

    def test_no_mutation_or_infringement_claim(self):
        c=config();original=copy.deepcopy(c);m=LaneMap(c)
        r=m.analyze(packet(),[])
        r['lanes'][0]['polygon'][0][0]=90
        self.assertEqual(c,original)
        self.assertEqual(m.config,original)
        self.assertNotIn('wrong_way',r)
