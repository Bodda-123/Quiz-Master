import unittest
from app import create_app, db
from app.models import User, Quiz, Question, Option, Result, QuizProgress

class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-only-key'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False

class QuizTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        for name, role in [('teacher', 'admin'), ('student', 'taker')]:
            u = User(username=name, email=name+'@example.com', role=role)
            u.set_password('TestPassword123')
            db.session.add(u)
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def login(self, name):
        return self.client.post('/auth/login', data={'username':name, 'password':'TestPassword123'})

    def test_registration_and_email_login(self):
        r = self.client.post('/auth/register', data={'username':'learner','email':'learner@example.com','password':'StrongPass123'})
        self.assertEqual(r.status_code, 302)
        self.assertIsNotNone(User.query.filter_by(username='learner').first())
        r = self.client.post('/auth/login', data={'username':'learner@example.com','password':'StrongPass123'})
        self.assertIn('/taker/dashboard', r.location)

    def test_empty_quiz_and_roles(self):
        q = Quiz(title='Empty')
        db.session.add(q)
        db.session.commit()
        self.login('student')
        self.assertEqual(self.client.get('/admin/dashboard').status_code, 302)
        r = self.client.post(f'/taker/quiz/{q.id}/start', follow_redirects=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'no questions', r.data)
        self.assertEqual(QuizProgress.query.count(), 0)

    def test_admin_create_and_student_complete(self):
        self.login('teacher')
        self.client.post('/admin/quiz/create', data={'title':'Math','description':'Basics'})
        q = Quiz.query.filter_by(title='Math').one()
        r = self.client.post(f'/admin/quiz/{q.id}/question/add', data={'text':'2+2?', 'question_type':'mcq','points':'5','option_text':['4','5'],'correct_option':'0'})
        self.assertEqual(r.status_code, 302)
        question = Question.query.one()
        self.assertEqual(self.client.get(f'/admin/quiz/{q.id}/delete').status_code, 405)
        self.client.post('/auth/logout')
        self.login('student')
        self.client.post(f'/taker/quiz/{q.id}/start')
        r = self.client.post(f'/taker/quiz/{q.id}/take', data={'question_id':str(question.id),'answer':'4'}, follow_redirects=True)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Result.query.one().score, 5)
        self.assertTrue(QuizProgress.query.one().completed)

    def test_invalid_question_not_saved(self):
        self.login('teacher')
        q = Quiz(title='Test')
        db.session.add(q)
        db.session.commit()
        r = self.client.post(f'/admin/quiz/{q.id}/question/add', data={'text':'Bad','question_type':'mcq','points':'oops'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Question.query.count(), 0)

if __name__ == '__main__':
    unittest.main()
