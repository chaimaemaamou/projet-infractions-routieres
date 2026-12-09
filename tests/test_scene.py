import copy
import unittest
import numpy as np
from detection.scene import SceneAnalyzer, validate_scene


def config():
    return dict(schema_version='scene-1.0',scene_id='test',camera_id='camera_01',
        image_size=[100,100],source_sha256='0'*64,association_reviewed=True,
        lanes=[dict(lane_id='lane',signal_id='signal',stop_line_id='stop',
                    stop_line=[[0,80],[99,80]],
                    lamp_rois={'red':[10,10,20,20],'yellow':[10,25,20,35],'green':[10,40,20,50]})])


def packet(color='red',index=0):
    a=np.zeros((100,100,3),dtype='uint8')
    for c in color.split('+'):
        if c in ('red','yellow','green'):
            x1,y1,x2,y2=config()['lanes'][0]['lamp_rois'][c]
            a[y1:y2,x1:x2]={'red':(0,0,255),'yellow':(0,255,255),'green':(0,255,0)}[c]
    return dict(frame=a,camera_id='camera_01',video_timestamp_ms=index*100,source_frame_id=index)


class TestScene(unittest.TestCase):
    def test_three_colors_and_confirmation(self):
        for color in ('red','yellow','green'):
            analyzer=SceneAnalyzer(config())
            for i in range(3):
                result=analyzer.analyze(packet(color,i))['traffic_lights'][0]
                self.assertEqual(result['state'],color if i==2 else 'unknown')
            self.assertEqual(result['state_since_video_timestamp_ms'],0)
            self.assertTrue(result['usable_for_rules'])

    def test_dark_or_conflicting_lamps_clear_previous_state(self):
        for invalid in ('dark','red+green','red+yellow'):
            analyzer=SceneAnalyzer(config())
            for i in range(3):analyzer.analyze(packet('red',i))
            r=analyzer.analyze(packet(invalid,3))['traffic_lights'][0]
            self.assertEqual(r['state'],'unknown')
            self.assertFalse(r['usable_for_rules'])
            self.assertEqual(analyzer.analyze(packet('red',4))['traffic_lights'][0]['state'],'unknown')

    def test_transition_does_not_keep_stale_red(self):
        a=SceneAnalyzer(config())
        for i in range(3):a.analyze(packet('red',i))
        self.assertEqual(a.analyze(packet('green',3))['traffic_lights'][0]['state'],'unknown')

    def test_rewind_and_gap_reset_confirmation(self):
        for index in (0,20):
            a=SceneAnalyzer(config())
            for i in range(3):a.analyze(packet('red',i))
            self.assertEqual(a.analyze(packet('red',index))['traffic_lights'][0]['state'],'unknown')

    def test_demo_association_is_not_usable(self):
        c=config();c['association_reviewed']=False;a=SceneAnalyzer(c)
        for i in range(3):r=a.analyze(packet('red',i))
        self.assertEqual(r['traffic_lights'][0]['state'],'red')
        self.assertFalse(r['traffic_lights'][0]['usable_for_rules'])
        self.assertEqual(r['stop_lines'][0]['points'],[[0,80],[99,80]])
        self.assertEqual(r['stop_lines'][0]['method'],'manual_configuration')

    def test_bad_geometry_and_wrong_camera(self):
        c=config();c['lanes'][0]['lamp_rois']['red']=[-1,0,10,10]
        with self.assertRaises(ValueError):validate_scene(c)
        c=config();c['lanes'][0]['stop_line']=[[5,5],[5,5]]
        with self.assertRaises(ValueError):validate_scene(c)
        c=config();c['lanes'][0]['lamp_rois']['green']=[10,10,20,20]
        with self.assertRaises(ValueError):validate_scene(c)
        a=SceneAnalyzer(config());p=packet();p['camera_id']='other'
        with self.assertRaises(ValueError):a.analyze(p)
        p=packet();p['frame']=np.zeros((50,50,3),np.uint8)
        with self.assertRaises(ValueError):a.analyze(p)

    def test_signal_without_stop_line(self):
        c=config();c['schema_version']='scene-1.1'
        c['lanes'][0]['stop_line']=None;c['lanes'][0]['stop_line_id']=None
        a=SceneAnalyzer(c)
        for i in range(3):r=a.analyze(packet('red',i))
        self.assertEqual(r['stop_lines'],[])
        self.assertEqual(r['traffic_lights'][0]['state'],'red')
        c['schema_version']='scene-1.0'
        with self.assertRaises(ValueError):validate_scene(c)
