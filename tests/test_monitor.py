import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import telegram

from notice_bot import monitor
from notice_bot.config import BASE_URL, CHECK_INTERVAL, Board
from notice_bot.parser import PortalLoginRequiredError
from notice_bot.storage import SentPostStore

from helpers import HTML, LOGIN_HTML, TEST_BOARDS

GENERAL = Board('일반공지', 'https://example.test', 'general.txt')


class MonitorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.data_dir = Path(self.directory.name)
        self.store = SentPostStore(self.data_dir / GENERAL.state_file)
        print_patcher = patch('notice_bot.monitor.print_notice')
        print_patcher.start()
        self.addCleanup(print_patcher.stop)
        self.bot = AsyncMock()
        self.client = httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text=HTML)))
        self.addAsyncCleanup(self.client.aclose)

    async def check(self, client=None, board=GENERAL, store=None):
        await monitor.check_board(board, store or self.store, client or self.client,
                                  self.bot, 'test-chat')

    async def monitor(self, client=None):
        await monitor.monitor_boards(client or self.client, self.bot, 'test-chat',
                                     TEST_BOARDS, self.data_dir)

    async def test_success_is_recorded_and_not_sent_twice(self):
        await self.check()
        await self.check()
        self.bot.send_message.assert_awaited_once()
        message = self.bot.send_message.call_args.kwargs
        self.assertEqual(message['chat_id'], 'test-chat')
        self.assertEqual(message['text'], '[일반공지]\n테스트 공지')
        [[views_button, link_button]] = message['reply_markup'].inline_keyboard
        self.assertEqual(views_button.text, '조회수: 10')
        self.assertEqual(views_button.callback_data, 'noop')
        self.assertEqual(link_button.text, '자세히 보기')
        self.assertEqual(link_button.url, BASE_URL + '/ctt/bb/bulletin?b=14&dm=r&p=123')
        self.assertTrue(self.store.is_sent('123'))
        self.assertFalse(self.store.is_sent('12'))

    async def test_failed_send_can_be_retried(self):
        self.bot.send_message.side_effect = telegram.error.NetworkError('offline')
        with self.assertRaises(telegram.error.NetworkError):
            await self.check()
        self.assertFalse(self.store.is_sent('123'))
        self.bot.send_message.side_effect = None
        await self.check()
        self.assertTrue(self.store.is_sent('123'))

    async def test_boards_fetch_sequentially_before_sleep(self):
        events = []

        async def response(request):
            events.append(str(request.url))
            await asyncio.sleep(0)
            return httpx.Response(200, text=HTML)

        # 감시 루프의 sleep만 가로채고 HTTP 요청 중의 양보는 그대로 둔다.
        real_sleep = asyncio.sleep

        async def sleep(delay):
            if delay == CHECK_INTERVAL:
                events.append(('sleep', delay))
                raise asyncio.CancelledError()
            await real_sleep(delay)

        async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
            with patch('notice_bot.monitor.asyncio.sleep', sleep):
                with self.assertRaises(asyncio.CancelledError):
                    await self.monitor(client)
        self.assertEqual(events, [board.url for board in TEST_BOARDS] + [('sleep', 1800)])
        self.assertEqual(self.bot.send_message.await_count, 3)
        for board in TEST_BOARDS:
            self.assertTrue(SentPostStore(self.data_dir / board.state_file).is_sent('123'))

    async def test_monitor_continues_after_request_failure(self):
        checks = AsyncMock(side_effect=[httpx.ConnectError('offline'), None, None,
                                       None, None, None])
        sleep = AsyncMock(side_effect=[None, asyncio.CancelledError()])
        with patch('notice_bot.monitor.check_board', checks), \
                patch('notice_bot.monitor.asyncio.sleep', sleep):
            with self.assertLogs('notice_bot.monitor', level='ERROR') as logs:
                with self.assertRaises(asyncio.CancelledError):
                    await self.monitor()
        self.assertEqual(checks.await_count, 6)
        self.assertEqual([call.args[0] for call in checks.await_args_list],
                         list(TEST_BOARDS) * 2)
        self.assertEqual(sleep.await_count, 2)
        sleep.assert_awaited_with(1800)
        self.assertIn('ConnectError', logs.output[0])

    async def test_monitor_handles_unexpected_error(self):
        checks = AsyncMock(side_effect=[RuntimeError('unexpected'), None, None])
        with patch('notice_bot.monitor.check_board', checks), \
                patch('notice_bot.monitor.asyncio.sleep',
                      AsyncMock(side_effect=asyncio.CancelledError())):
            with self.assertLogs('notice_bot.monitor', level='ERROR'):
                with self.assertRaises(asyncio.CancelledError):
                    await self.monitor()
        self.assertEqual(checks.await_count, 3)

    async def test_error_log_contains_only_exception_type(self):
        secret = 'https://api.telegram.org/botSECRET-TOKEN/sendMessage'
        checks = AsyncMock(side_effect=[httpx.ConnectError(secret), None, None])
        with patch('notice_bot.monitor.check_board', checks), \
                patch('notice_bot.monitor.asyncio.sleep',
                      AsyncMock(side_effect=asyncio.CancelledError())):
            with self.assertLogs('notice_bot.monitor', level='ERROR') as logs:
                with self.assertRaises(asyncio.CancelledError):
                    await self.monitor()
        self.assertNotIn('SECRET-TOKEN', '\n'.join(logs.output))

    async def test_http_error_and_missing_table_do_not_record_notice(self):
        for status, html, error in [(500, HTML, httpx.HTTPStatusError),
                                    (200, '<html></html>', ValueError)]:
            with self.subTest(status=status):
                async with httpx.AsyncClient(transport=httpx.MockTransport(
                        lambda request: httpx.Response(status, text=html))) as client:
                    with self.assertRaises(error):
                        await self.check(client)
                self.assertFalse(self.store.is_sent('123'))
        self.bot.send_message.assert_not_awaited()

    async def test_ipp_login_page_does_not_send_or_record_notice(self):
        ipp = Board('현장실습공지', BASE_URL + '/ctt/bb/bulletin?b=151', 'postNum_IPP.txt')
        store = SentPostStore(self.data_dir / ipp.state_file)
        async with httpx.AsyncClient(transport=httpx.MockTransport(
                lambda request: httpx.Response(200, text=LOGIN_HTML))) as client:
            with self.assertRaises(PortalLoginRequiredError):
                await self.check(client, board=ipp, store=store)
        self.assertFalse(store.is_sent('123'))
        self.bot.send_message.assert_not_awaited()

    async def test_monitor_reports_login_requirement_and_continues(self):
        checks = AsyncMock(side_effect=[PortalLoginRequiredError(), None, None])
        with patch('notice_bot.monitor.check_board', checks), \
                patch('notice_bot.monitor.asyncio.sleep',
                      AsyncMock(side_effect=asyncio.CancelledError())):
            with self.assertLogs('notice_bot.monitor', level='ERROR') as logs:
                with self.assertRaises(asyncio.CancelledError):
                    await self.monitor()
        self.assertIn('포털 로그인이 필요합니다', logs.output[0])
        self.assertEqual(checks.await_count, 3)

    async def test_bad_row_after_valid_row_still_sends_earlier_notice(self):
        bad_row = '<tr data-name="post_list" data-url="/x"><td class="bc-s-title">깨진 행</td></tr>'
        html = HTML.replace('</tbody>', bad_row + '</tbody>')
        async with httpx.AsyncClient(transport=httpx.MockTransport(
                lambda request: httpx.Response(200, text=html))) as client:
            with self.assertRaises(ValueError):
                await self.check(client)
        self.bot.send_message.assert_awaited_once()
        self.assertTrue(self.store.is_sent('123'))


if __name__ == '__main__':
    unittest.main()
