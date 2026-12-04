import unittest

from notice_bot.config import BASE_URL
from notice_bot.parser import Notice, PortalLoginRequiredError, parse_notices

from helpers import HTML, LOGIN_HTML


def row(num, category=None, data_url='/ctt/bb/bulletin?b=15&dm=r&p={num}'):
    prefix = f'<td class="bc-s-prefix"> {category} </td>' if category else ''
    url_attr = f' data-url="{data_url.format(num=num)}"' if data_url else ''
    return (f'<tr data-name="post_list"{url_attr}>{prefix}'
            f'<td class="bc-s-title"> 제목 {num} </td><td class="bc-s-cre_user_name">작성자</td>'
            f'<td class="bc-s-visit_cnt">{num}0</td><td class="bc-s-post_seq">{num}</td></tr>')


def page(*rows):
    return f'<table id="boardTypeList"><tbody>{"".join(rows)}</tbody></table>'


class ParserTests(unittest.TestCase):
    def test_parses_notice_fields(self):
        self.assertEqual(list(parse_notices(HTML, '일반공지')), [Notice(
            num='123', title='테스트 공지', category='카테고리 없음', author='담당자',
            views='10', url=BASE_URL + '/ctt/bb/bulletin?b=14&dm=r&p=123')])

    def test_category_and_multiple_rows(self):
        notices = list(parse_notices(page(row('1', '장학'), row('2')), '장학공지'))
        self.assertEqual([n.num for n in notices], ['1', '2'])
        self.assertEqual(notices[0].category, '장학')
        self.assertEqual(notices[0].title, '제목 1')
        self.assertEqual(notices[1].category, '카테고리 없음')

    def test_ignores_rows_that_are_not_posts(self):
        html = page('<tr><td>공지 없음</td></tr>', row('7'))
        self.assertEqual([n.num for n in parse_notices(html, '일반공지')], ['7'])

    def test_empty_board_returns_no_notices(self):
        self.assertEqual(list(parse_notices(page(), '일반공지')), [])

    def test_missing_table_raises_value_error(self):
        with self.assertRaises(ValueError) as caught:
            parse_notices('<html></html>', '일반공지')
        self.assertNotIsInstance(caught.exception, PortalLoginRequiredError)
        self.assertIn('공지 목록을 찾을 수 없습니다', str(caught.exception))

    def test_login_page_raises_login_required(self):
        with self.assertRaises(PortalLoginRequiredError):
            parse_notices(LOGIN_HTML, '현장실습공지')

    def test_row_missing_required_cell_or_url_raises_value_error(self):
        broken = [row('1', data_url=None),
                  row('1').replace('bc-s-post_seq', 'other')]
        for html in broken:
            with self.subTest(html=html), self.assertRaises(ValueError):
                list(parse_notices(page(html), '일반공지'))


if __name__ == '__main__':
    unittest.main()
