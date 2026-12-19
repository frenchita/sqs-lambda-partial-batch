import io
import unittest
from contextlib import redirect_stdout

from src.app import handler


class PartialBatchTest(unittest.TestCase):
    def test_only_failed_record_is_reported(self):
        records = [
            {'messageId': name, 'body': body, 'attributes': {'ApproximateReceiveCount': '1'}}
            for name, body in [('first', 'ok-a'), ('middle', 'fail'), ('last', 'ok-b')]
        ]
        logs = io.StringIO()
        with redirect_stdout(logs):
            result = handler({'Records': records}, None)
        self.assertEqual(result, {'batchItemFailures': [{'itemIdentifier': 'middle'}]})
        self.assertIn('ok id=first receive_count=1', logs.getvalue())
        self.assertIn('ok id=last receive_count=1', logs.getvalue())


if __name__ == '__main__':
    unittest.main()
