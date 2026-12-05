import unittest

import numpy as np

from simulate import failure_schedule, network, route_pingpong, route_tables, route_tapestry


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(nodes=80, failure_fraction=.05, duration_s=1800, bucket_s=30,
                        heartbeat_s=60, failure_s=900, restart_s=1080,
                        timeout_ms=40000, miss_ms=100)
        self.dist = np.ones((4, 4)) - np.eye(4)
        self.ids = ["0000", "0001", "0100", "1000"]
        self.tables = route_tables(self.ids, self.dist, 3)
        self.up = np.zeros(4, dtype=bool)

    def test_network_symmetric_connected(self):
        d = network(20, 3, np.random.default_rng(29))
        self.assertTrue(np.isfinite(d).all())
        np.testing.assert_allclose(d, d.T)
        np.testing.assert_array_equal(np.diag(d), 0)

    def test_prefix_lookup_and_message_counts(self):
        # Один пересланный запрос и один ответ.
        self.assertEqual(route_tapestry(0, (1, 3), self.ids, self.tables,
                                      self.up, self.up, self.dist, self.cfg),
                         (True, 1, 2.0, 2))

    def test_live_replica_after_primary_failure(self):
        dropped = self.up.copy()
        dropped[1] = True
        got = route_tapestry(0, (1, 3), self.ids, self.tables, self.up, dropped, self.dist, self.cfg)
        self.assertEqual(got, (True, 1, 102.0, 3))

    def test_pingpong_counts_bad_probe_without_response(self):
        dropped = self.up.copy()
        dropped[1] = True
        order = np.arange(4)
        got = route_pingpong(0, (1, 3), order, order, 1, dropped, self.dist, self.cfg)
        self.assertEqual(got, (True, 2, 104.0, 5))

    def test_both_replicas_down(self):
        dropped = np.array([False, True, False, True])
        order = np.arange(4)
        self.assertFalse(route_pingpong(0, (1, 3), order, order, 1, dropped, self.dist, self.cfg)[0])
        self.assertFalse(route_tapestry(0, (1, 3), self.ids, self.tables, self.up, dropped, self.dist, self.cfg)[0])

    def test_missed_deadline(self):
        cfg = dict(self.cfg, timeout_ms=1)
        order = np.arange(4)
        self.assertEqual(route_pingpong(0, (1, 3), order, order, 1, self.up, self.dist, cfg),
                         (False, 0, 1, 1))
        self.assertFalse(route_tapestry(0, (1, 3), self.ids, self.tables,
                                       self.up, self.up, self.dist, cfg)[0])

    def test_mass_window(self):
        offline = failure_schedule("mass", self.cfg, np.random.default_rng(29)).sum(axis=1)
        np.testing.assert_array_equal(offline[30:36], 4)
        self.assertEqual(offline.sum(), 24)


if __name__ == "__main__":
    unittest.main()
