import unittest
from detection.metrics import compare, iou, summarize


def box(name='car', rect=None, ignore=False, confidence=.9):
    return dict(class_name=name,bbox=rect or [0,0,10,10],ignore=ignore,confidence=confidence)


class TestMetrics(unittest.TestCase):
    def test_duplicate_is_false_positive(self):
        r=compare([box()], [box(),box(confidence=.8)])
        self.assertEqual((r['tp'],r['fp'],r['fn']),(1,1,0))

    def test_wrong_class_is_not_hidden_by_ignore(self):
        r=compare([box(),box('ignore',ignore=True)],[box('truck')])
        self.assertEqual((r['tp'],r['fp'],r['fn'],r['ignored']),(0,1,1,0))

    def test_ignore_and_empty_frame(self):
        r=compare([box('ignore',ignore=True)],[box()])
        self.assertEqual((r['tp'],r['fp'],r['fn'],r['ignored']),(0,0,0,1))
        self.assertIsNone(summarize([r])['recall'])
        self.assertEqual(compare([], [box()])['fp'],1)

    def test_boundary_and_missed_target(self):
        self.assertEqual(iou([0,0,10,10],[0,0,5,10]),.5)
        r=compare([box(),box(rect=[20,20,30,30])],[box(rect=[0,0,5,10])])
        self.assertEqual((r['tp'],r['fn']),(1,1))

    def test_no_double_match(self):
        r=compare([box(),box()],[box()])
        self.assertEqual((r['tp'],r['fn']),(1,1))
