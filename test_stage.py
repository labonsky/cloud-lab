import unittest
from unittest.mock import Mock
from lab.check_stage import check


class StageTest(unittest.TestCase):
    def test_api(self):
        for status, body, valid in [(200, b'{"images":[]}', True), (200, b'{}', False),
                                    (503, b'', False), (401, b'', False)]:
            with self.subTest(status=status, body=body):
                conn = Mock()
                response = conn.getresponse.return_value
                response.status = status
                response.read.return_value = body
                if valid:
                    check("dummy", conn)
                else:
                    with self.assertRaises(RuntimeError):
                        check("dummy", conn)
                conn.close.assert_called_once()
