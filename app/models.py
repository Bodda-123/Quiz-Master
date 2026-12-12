from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True)
    email = db.Column(db.String(120), index=True, unique=True)
    password_hash = db.Column(db.String(255))
    role = db.Column(db.String(20), default='taker') # 'admin' or 'taker'
    
    quiz_progress = db.relationship('QuizProgress', backref='user', lazy='dynamic', cascade="all, delete-orphan")
    results = db.relationship('Result', backref='user', lazy='dynamic', cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return '<User {}>'.format(self.username)

@login.user_loader
def load_user(id):
    return User.query.get(int(id))

class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128))
    description = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    questions = db.relationship('Question', backref='quiz', lazy='dynamic', cascade="all, delete-orphan")
    results = db.relationship('Result', backref='quiz', lazy='dynamic', cascade="all, delete-orphan")
    progress_entries = db.relationship('QuizProgress', backref='quiz', lazy='dynamic', cascade="all, delete-orphan")

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'))
    text = db.Column(db.String(512))
    question_type = db.Column(db.String(20)) # 'mcq', 'true_false', 'short_answer'
    points = db.Column(db.Integer, default=1)
    options = db.relationship('Option', backref='question', lazy='dynamic', cascade="all, delete-orphan")
    correct_answer = db.Column(db.String(512)) # For short answer or holding the correct option ID/text

class Option(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'))
    text = db.Column(db.String(256))
    is_correct = db.Column(db.Boolean, default=False)

class QuizProgress(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'))
    current_question_index = db.Column(db.Integer, default=0)
    answers = db.Column(db.JSON) # Store answers as JSON: {question_id: answer}
    completed = db.Column(db.Boolean, default=False)

class Result(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'))
    score = db.Column(db.Integer)
    total_points = db.Column(db.Integer)
    percentage = db.Column(db.Float)
    completed_at = db.Column(db.DateTime, default=datetime.utcnow)
    details = db.Column(db.JSON) # Detailed breakdown of correct/wrong answers
