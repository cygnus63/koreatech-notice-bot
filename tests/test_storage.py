import tempfile
import unittest
from pathlib import Path

from notice_bot.storage import SentPostStore


class StorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'postNum_ilban.txt'
        self.store = SentPostStore(self.path)

    def test_missing_file_means_nothing_sent(self):
        self.assertFalse(self.store.is_sent('1'))

    def test_mark_sent_appends_number_and_timestamp(self):
        self.store.mark_sent('123')
        self.store.mark_sent('124')
        lines = self.path.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 2)
        for num, line in zip(['123', '124'], lines):
            self.assertRegex(line, rf'^{num} - \d{{4}}-\d{{2}}-\d{{2}} \d{{2}}:\d{{2}}:\d{{2}}$')
        self.assertTrue(self.store.is_sent('123'))

    def test_matches_whole_number_only(self):
        self.store.mark_sent('123')
        for other in ['12', '1234', '23']:
            self.assertFalse(self.store.is_sent(other), other)

    def test_reads_existing_state_file(self):
        self.path.write_text('100 - 2025-10-10 20:42:00\n101 - 2025-10-10 20:42:01\n',
                             encoding='utf-8')
        self.assertTrue(self.store.is_sent('101'))
        self.assertFalse(self.store.is_sent('102'))
        self.store.mark_sent('102')
        self.assertRegex(self.path.read_text(encoding='utf-8'),
                         r'^100 - 2025-10-10 20:42:00\n101 - 2025-10-10 20:42:01\n102 - .+\n$')


if __name__ == '__main__':
    unittest.main()
