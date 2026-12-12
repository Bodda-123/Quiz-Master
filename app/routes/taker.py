from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_required, current_user
from app import db
from app.models import Quiz, Question, QuizProgress, Result, Option
import json
from functools import wraps

def taker_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if current_user.role != 'taker':
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return wrapped

bp = Blueprint('taker', __name__)

@bp.route('/dashboard')
@login_required
@taker_required
def dashboard():
    quizzes = Quiz.query.all()
    # Filter out quizzes already taken? Or show them with results?
    # For now, show all.
    active = {p.quiz_id for p in QuizProgress.query.filter_by(user_id=current_user.id, completed=False).all()}
    return render_template('taker/dashboard.html', quizzes=quizzes, active=active)

@bp.route('/quiz/<int:quiz_id>/start', methods=['POST'])
@login_required
@taker_required
def start_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if not quiz.questions.count():
        flash('This quiz has no questions yet.')
        return redirect(url_for('taker.dashboard'))
    # Check if already in progress
    progress = QuizProgress.query.filter_by(user_id=current_user.id, quiz_id=quiz_id, completed=False).first()
    if not progress:
        progress = QuizProgress(user_id=current_user.id, quiz_id=quiz_id, answers={})
        db.session.add(progress)
        db.session.commit()
    return redirect(url_for('taker.take_quiz', quiz_id=quiz_id))

@bp.route('/quiz/<int:quiz_id>/take', methods=['GET', 'POST'])
@login_required
@taker_required
def take_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    progress = QuizProgress.query.filter_by(user_id=current_user.id, quiz_id=quiz_id, completed=False).first()
    if not progress:
        return redirect(url_for('taker.dashboard'))
    
    quiz = Quiz.query.get_or_404(quiz_id)
    questions = quiz.questions.order_by(Question.id).all()
    total_questions = len(questions)
    if not total_questions or not 0 <= progress.current_question_index < total_questions:
        flash('This quiz is no longer available.')
        return redirect(url_for('taker.dashboard'))
    current_question = questions[progress.current_question_index]
    
    if request.method == 'POST':
        # Save answer
        question_id = request.form.get('question_id')
        answer = request.form.get('answer')
        if request.form.get('action') == 'save_exit':
            return redirect(url_for('taker.dashboard'))
        if question_id != str(current_question.id) or not answer or not answer.strip() or len(answer) > 512:
            flash('Please submit a valid answer to the current question.')
            return redirect(url_for('taker.take_quiz', quiz_id=quiz_id))
        if current_question.question_type in ('mcq', 'true_false') and answer not in [o.text for o in current_question.options]:
            flash('Invalid answer choice.')
            return redirect(url_for('taker.take_quiz', quiz_id=quiz_id))
        
        # Update answers in progress
        current_answers = dict(progress.answers) if progress.answers else {}
        current_answers[question_id] = answer
        progress.answers = current_answers
        
        # Move to next question or finish
        next_index = progress.current_question_index + 1
        if next_index >= total_questions:
            # Finish quiz
            return finish_quiz(progress)
        else:
            progress.current_question_index = next_index
            db.session.commit()
            return redirect(url_for('taker.take_quiz', quiz_id=quiz_id))

    return render_template('taker/take_quiz.html', quiz=quiz, question=current_question, progress=progress, total=total_questions)

def finish_quiz(progress):
    quiz = Quiz.query.get(progress.quiz_id)
    questions = quiz.questions.all()
    score = 0
    total_points = 0
    details = []
    
    answers = progress.answers or {}
    
    for q in questions:
        total_points += q.points
        user_answer = answers.get(str(q.id))
        is_correct = False
        correct_answer = q.correct_answer
        
        if q.question_type == 'mcq' or q.question_type == 'true_false':
            # Find the correct option
            correct_option = q.options.filter_by(is_correct=True).first()
            correct_answer = correct_option.text if correct_option else None
            if correct_option and user_answer == correct_option.text:
                score += q.points
                is_correct = True
        elif q.question_type == 'short_answer':
            if user_answer and q.correct_answer and user_answer.lower().strip() == q.correct_answer.lower().strip():
                score += q.points
                is_correct = True
                
        details.append({
            'question': q.text,
            'user_answer': user_answer,
            'correct': is_correct,
            'correct_answer': correct_answer,
            'points': q.points if is_correct else 0
        })
        
    percentage = (score / total_points * 100) if total_points > 0 else 0
    
    result = Result(
        user_id=progress.user_id,
        quiz_id=progress.quiz_id,
        score=score,
        total_points=total_points,
        percentage=percentage,
        details=details
    )
    
    progress.completed = True
    db.session.add(result)
    db.session.commit()
    
    return redirect(url_for('taker.result', result_id=result.id))

@bp.route('/result/<int:result_id>')
@login_required
@taker_required
def result(result_id):
    result = Result.query.get_or_404(result_id)
    if result.user_id != current_user.id:
        flash('Access denied')
        return redirect(url_for('taker.dashboard'))
    
    details = json.loads(result.details) if isinstance(result.details, str) else (result.details or [])
    return render_template('taker/result.html', result=result, details=details)
