"""A quick check that the example still draws and the camera still moves. Run: python -m unittest"""
import unittest

import numpy as np

import example


class Desk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = example.build()

    def test_draws_a_full_picture(self):
        picture = example.frame(self.table, 2.5)
        self.assertEqual(picture.size, (1920, 1080))
        self.assertGreater(np.asarray(picture).std(), 10)  # not a flat colour

    def test_camera_travels(self):
        start, end = self.table.camera(0.1), self.table.camera(3.5)
        self.assertGreater(end[0] - start[0], 1000)


if __name__ == "__main__":
    unittest.main()
