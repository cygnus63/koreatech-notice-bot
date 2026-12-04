"""테스트 공용 데이터."""

from notice_bot.config import Board

HTML = '''<table id="boardTypeList"><tbody>
<tr data-name="post_list" data-url="/ctt/bb/bulletin?b=14&amp;dm=r&amp;p=123">
<td class="bc-s-title"><div><span title="테스트 공지">테스트 공지</span></div><img src="attach.gif"></td>
<td class="bc-s-cre_user_name">담당자</td><td class="bc-s-visit_cnt">10</td>
<td class="bc-s-post_seq">123</td></tr></tbody></table>'''

LOGIN_HTML = "<script>function userUnAuth(){alert('로그인이 필요한 서비스 입니다. 로그인 해주세요.');}</script>"

TEST_BOARDS = tuple(Board(name, f'https://example.test/?b={number}', f'{index}.txt')
                    for index, (name, number) in enumerate(
                        [('일반공지', 14), ('장학공지', 15), ('학사공지', 16)]))
