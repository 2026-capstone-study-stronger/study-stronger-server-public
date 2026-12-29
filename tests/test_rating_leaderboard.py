import os
import unittest
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from account_support import authenticated_client, member_fixture
from import_questions import QuestionImport, import_question
from rating import rating_delta


class StudentRatingDeltaTests(unittest.TestCase):
    def test_scale_the_existing_whole_point_change_before_applying_score_bounds(self):
        cases = [
            (3500, 3005, .10, True, 3505),
            (3500, 3005, .10, False, 3475),
            (1000, 3500, .01, True, 1090),
            (4495, 1000, .99, False, 4455),
            (4498, 3500, .01, True, 4500),
            (1003, 3005, .10, False, 1000),
            (3500, 1495, .90, True, 3500),
        ]
        for before, difficulty, rate, correct, expected in cases:
            with self.subTest(before=before, difficulty=difficulty, correct=correct):
                self.assertEqual(rating_delta(before, difficulty, rate, correct)[0], expected)


@unittest.skipUnless(os.environ.get('RUN_LEARNING_LINK_DB_TESTS') == '1', 'use tests/run_learning_link.py')
class CourseLeaderboardTests(unittest.TestCase):
    path = '/api/v1/ratings/leaderboard'

    def member(self, nickname):
        user, tokens = member_fixture()
        with self.admin() as c:
            c.execute('UPDATE public.users SET nickname=%s WHERE id=%s', (nickname, user['id']))
        return self.enterContext(authenticated_client(tokens))

    def admin(self):
        return psycopg.connect(os.environ['TEST_ADMIN_DSN'], row_factory=dict_row)

    def course(self):
        code = f'RANK-{uuid4()}'
        with self.admin() as c:
            c.execute("INSERT INTO public.learning_units(subject_id,code,name) "
                      "SELECT id,%s,'테스트 과목' FROM public.subjects WHERE code='MATH'", (code,))
        return code

    def question(self, course, *, choice=False):
        choices = [{'id': '1', 'text': '1'}, {'id': '0', 'text': '0'}] if choice else []
        with self.admin() as c:
            version = import_question(c, QuestionImport.model_validate({
                'sourceKey': f'leaderboard:{uuid4()}', 'sourceType': 'TEST_FIXTURE', 'unitCode': course,
                'sourceMetadata': {'exam': 'synthetic', 'schoolYear': 2026, 'section': '공통'},
                'format': 'CHOICE' if choice else 'INTEGER', 'choices': choices,
                'prompt': '1 + 0', 'correctAnswer': '1', 'correctRate': .9,
                'correctRateSource': 'fixture', 'correctRateSourceUrl': 'https://example.invalid/rate',
            }))
            return str(c.execute('SELECT question_id FROM public.question_versions WHERE id=%s',
                                 (version,)).fetchone()['question_id'])

    def solve(self, client, question, answer):
        start = client.post('/api/v1/question-runs', json={'clientRequestId': str(uuid4()),
                            'questionIds': [question], 'ratingMode': 'RATED'})
        self.assertEqual(start.status_code, 200, start.text)
        run = start.json()
        if answer is None:
            return
        response = client.post(f"/api/v1/question-runs/{run['runId']}/answers",
                               json={'answers': [{'itemId': run['items'][0]['itemId'], 'answer': answer}]})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['items'][0]['ratingResult']

    def board(self, client, course, **params):
        response = client.get(self.path, params={'courseCode': course, **params})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_choice_gain_and_integer_loss_use_scaled_points(self):
        course = self.course()
        correct, incorrect = self.question(course, choice=True), self.question(course)
        client = self.member('변동 폭 확인')
        for question, answer, expected in ((correct, '1', (1000, 1040, 40)),
                                           (incorrect, '0', (1040, 1030, -10))):
            result = self.solve(client, question, answer)
            self.assertEqual(result['status'], 'APPLIED')
            self.assertEqual((result['before'], result['after'], result['delta']), expected)
        self.assertEqual(self.board(client, course)['me'], {'rank': 1, 'rating': 1030})

    def test_grade_then_rank_by_course_with_ties_crossing_pages_and_private_me(self):
        course, other = self.course(), self.course()
        q1, q2, q3 = [self.question(c) for c in (course, course, other)]
        first, tie_a, tie_b, me, pending = [self.member(n) for n in ('상위', '공동A', '공동B', '본인', '대기')]
        self.assertEqual(self.board(me, course), {
            'courseCode': course, 'items': [], 'me': {'rank': None, 'rating': 1000}, 'hasMore': False})
        for client in (first, tie_a, tie_b):
            self.solve(client, q1, '1')
        self.solve(first, q2, '1')
        zero = self.solve(me, q1, '0')
        self.assertEqual((zero['status'], zero['delta']), ('APPLIED', 0))
        self.solve(pending, q2, None)
        # A balance alone is not proof of participation.
        with self.admin() as c:
            c.execute("INSERT INTO public.course_ratings(owner_id,course_id) "
                      "SELECT %s,id FROM public.learning_units WHERE code=%s",
                      (pending.get('/api/v1/me').json()['userId'], course))
        self.solve(me, q3, '1')

        page1 = self.board(me, course, limit=2)
        page2 = self.board(me, course, limit=2, offset=2)
        self.assertTrue(page1['hasMore'])
        self.assertFalse(page2['hasMore'])
        rows = page1['items'] + page2['items']
        self.assertEqual(rows, self.board(me, course)['items'])
        self.assertEqual([r['rank'] for r in rows], [1, 2, 2, 4])
        self.assertEqual({r['nickname'] for r in rows[1:3]}, {'공동A', '공동B'})
        self.assertEqual([r['isMe'] for r in rows], [False, False, False, True])
        self.assertTrue(all(set(r) == {'rank', 'nickname', 'rating', 'isMe'} for r in rows))
        self.assertEqual(page1['me'], {'rank': 4, 'rating': zero['after']})
        self.assertEqual(self.board(me, course, offset=100)['me'], page1['me'])
        self.assertEqual(self.board(pending, course)['me'], {'rank': None, 'rating': 1000})
        other_board = self.board(me, other)
        self.assertEqual(len(other_board['items']), 1)
        self.assertEqual(other_board['me']['rank'], 1)
        own = {r['courseCode']: r['rating'] for r in me.get('/api/v1/ratings').json()['items']}
        self.assertEqual(other_board['me']['rating'], own[other])
        self.assertEqual(page1['me']['rating'], own[course])
        applied = self.solve(me, q2, '1')
        self.assertEqual(self.board(me, course)['me'], {'rank': 2, 'rating': applied['after']})
        self.assertEqual(self.board(me, other), other_board)

    def test_only_authenticated_members_read_and_only_active_applied_members_appear(self):
        viewer, disabled = self.member('참가 전'), self.member('비활성')
        course = self.course()
        q = self.question(course)
        guest_response = viewer.post('/api/v1/auth/guest', json={})
        self.assertEqual(guest_response.status_code, 201)
        guest = self.enterContext(authenticated_client(guest_response.json()))
        for client in (disabled, guest):
            self.assertEqual(self.solve(client, q, '1')['status'], 'APPLIED')
        revoked = disabled.get('/api/v1/me').json()['userId']
        with self.admin() as c:
            c.execute("UPDATE public.users SET status='DISABLED' WHERE id=%s", (revoked,))
        self.assertEqual(self.board(viewer, course)['items'], [])
        self.assertEqual(guest.get(self.path, params={'courseCode': course}).status_code, 403)
        # No fallback to legacy/local identity when the Bearer header is absent.
        del guest.headers['Authorization']
        self.assertEqual(guest.get(self.path, params={'courseCode': course}).status_code, 401)
        self.assertEqual(viewer.get(self.path, params={'courseCode': 'missing'}).status_code, 404)
        for params in ({'limit': 0}, {'limit': 101}, {'offset': -1}):
            self.assertEqual(viewer.get(self.path, params={'courseCode': course, **params}).status_code, 400)
