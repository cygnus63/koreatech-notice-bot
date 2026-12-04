import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import main
from notice_bot import config

ENV = {'TELEGRAM_TOKEN': 'test-token', 'TELEGRAM_CHAT_ID': 'test-chat'}


class ConfigTests(unittest.TestCase):
    def setUp(self):
        # 실제 .env 파일을 읽지 않도록 막는다.
        patcher = patch('notice_bot.config.load_dotenv')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_boards_and_state_files_unchanged(self):
        self.assertEqual(config.CHECK_INTERVAL, 1800)
        self.assertEqual(
            [(b.name, b.url, b.state_file) for b in config.BOARDS],
            [('일반공지', 'https://portal.koreatech.ac.kr/ctt/bb/bulletin?b=14', 'postNum_ilban.txt'),
             ('장학공지', 'https://portal.koreatech.ac.kr/ctt/bb/bulletin?b=15', 'postNum_scholar.txt'),
             ('학사공지', 'https://portal.koreatech.ac.kr/ctt/bb/bulletin?b=16', 'postNum_barchelor.txt')])

    def test_data_dir_defaults_to_directory_of_main_py(self):
        with patch.dict(os.environ, ENV, clear=True):
            settings = config.load_settings()
        self.assertEqual(settings.data_dir, Path(main.__file__).resolve().parent)
        self.assertEqual((settings.token, settings.chat_id), ('test-token', 'test-chat'))

    def test_empty_data_dir_uses_default(self):
        with patch.dict(os.environ, {**ENV, 'DATA_DIR': ''}, clear=True):
            self.assertEqual(config.load_settings().data_dir, config.PROJECT_ROOT)

    def test_data_dir_from_env_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / 'nested' / 'data'
            with patch.dict(os.environ, {**ENV, 'DATA_DIR': str(data_dir)}, clear=True):
                settings = config.load_settings()
            self.assertEqual(settings.data_dir, data_dir)
            self.assertTrue(data_dir.is_dir())

    def test_missing_token_or_chat_id_raises(self):
        for env in [{}, {'TELEGRAM_TOKEN': 'x'}, {'TELEGRAM_CHAT_ID': 'x'}]:
            with self.subTest(env=env), patch.dict(os.environ, env, clear=True):
                with self.assertRaisesRegex(ValueError, 'TELEGRAM_TOKEN 또는 TELEGRAM_CHAT_ID'):
                    config.load_settings()

    def test_token_not_in_repr(self):
        with patch.dict(os.environ, ENV, clear=True):
            self.assertNotIn('test-token', repr(config.load_settings()))


if __name__ == '__main__':
    unittest.main()
