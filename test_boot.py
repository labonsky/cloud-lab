import unittest
from unittest.mock import Mock
from lab.boot import verify


class BootTests(unittest.TestCase):
    def test_ready(self):
        run = Mock(side_effect=[Mock(stdout="ACTIVE"), Mock(stdout="OPCP_DEBIAN_READY\r\n")])
        self.assertGreaterEqual(verify("id", run=run), 0)

    def test_error(self):
        with self.assertRaises(RuntimeError):
            verify("id", run=Mock(return_value=Mock(stdout="ERROR")))

    def test_deadline(self):
        with self.assertRaises(TimeoutError):
            verify("id", seconds=0)
