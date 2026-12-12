from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file
from flask_login import login_required, current_user
from app import db
from app.models import User, Quiz, Question, Option, Result
from functools import wraps
from email_validator import validate_email, EmailNotValidError
from app.models import QuizProgress
import csv
import io
from reportlab.pdfgen import canvas

bp = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('You do not have permission to access this page.')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    return render_template('admin/dashboard.html')

# --- Quiz Management ---
@bp.route('/quizzes')
@login_required
@admin_required
def quizzes():
    quizzes = Quiz.query.all()
    return render_template('admin/quizzes.html', quizzes=quizzes)

@bp.route('/quiz/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_quiz():
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        description = (request.form.get('description') or '').strip()
        if not title or len(title) > 128 or len(description) > 256:
            flash('Enter a title of up to 128 characters and description of up to 256.')
            return render_template('admin/create_quiz.html')
        quiz = Quiz(title=title, description=description)
        db.session.add(quiz)
        db.session.commit()
        flash('Quiz created successfully.')
        return redirect(url_for('admin.quizzes'))
    return render_template('admin/create_quiz.html')

@bp.route('/quiz/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_quiz(id):
    quiz = Quiz.query.get_or_404(id)
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        description = (request.form.get('description') or '').strip()
        if not title or len(title) > 128 or len(description) > 256:
            flash('Invalid quiz title or description.')
            return render_template('admin/edit_quiz.html', quiz=quiz)
        quiz.title = title
        quiz.description = description
        db.session.commit()
        flash('Quiz updated successfully.')
        return redirect(url_for('admin.quizzes'))
    return render_template('admin/edit_quiz.html', quiz=quiz)

@bp.route('/quiz/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_quiz(id):
    quiz = Quiz.query.get_or_404(id)
    db.session.delete(quiz)
    db.session.commit()
    flash('Quiz deleted successfully.')
    return redirect(url_for('admin.quizzes'))

# --- Question Management ---
@bp.route('/quiz/<int:quiz_id>/questions')
@login_required
@admin_required
def quiz_questions(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    return render_template('admin/quiz_questions.html', quiz=quiz)

@bp.route('/quiz/<int:quiz_id>/question/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_question(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if request.method == 'POST':
        if QuizProgress.query.filter_by(quiz_id=quiz.id, completed=False).first():
            flash('Cannot change questions while a quiz attempt is in progress.')
            return redirect(url_for('admin.quiz_questions', quiz_id=quiz.id))
        text = (request.form.get('text') or '').strip()
        q_type = request.form.get('question_type')
        points = request.form.get('points', type=int)
        options = [v.strip() for v in request.form.getlist('option_text')]
        correct_idx = request.form.get('correct_option', type=int)
        correct_val = request.form.get('correct_tf')
        correct_text = (request.form.get('correct_answer_text') or '').strip()
        valid = bool(text) and len(text) <= 512 and points is not None and 1 <= points <= 1000
        if q_type == 'mcq':
            valid = valid and 2 <= len(options) <= 20 and all(0 < len(v) <= 256 for v in options) and len(set(options)) == len(options) and correct_idx is not None and 0 <= correct_idx < len(options)
        elif q_type == 'true_false':
            valid = valid and correct_val in ('True', 'False')
        elif q_type == 'short_answer':
            valid = valid and 0 < len(correct_text) <= 512
        else:
            valid = False
        if not valid:
            flash('Invalid question, answer options, or points.')
            return render_template('admin/add_question.html', quiz=quiz)
        
        question = Question(quiz_id=quiz.id, text=text, question_type=q_type, points=points)
        db.session.add(question)
        db.session.flush()
        
        # Handle options based on type
        if q_type == 'mcq':
            for idx, opt_text in enumerate(options):
                is_correct = (idx == correct_idx)
                option = Option(question_id=question.id, text=opt_text, is_correct=is_correct)
                db.session.add(option)
        elif q_type == 'true_false':
            correct_val = request.form.get('correct_tf')
            db.session.add(Option(question_id=question.id, text='True', is_correct=(correct_val == 'True')))
            db.session.add(Option(question_id=question.id, text='False', is_correct=(correct_val == 'False')))
        elif q_type == 'short_answer':
            question.correct_answer = correct_text
            
        db.session.commit()
        flash('Question added successfully.')
        return redirect(url_for('admin.quiz_questions', quiz_id=quiz.id))
    return render_template('admin/add_question.html', quiz=quiz)

@bp.route('/question/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_question(id):
    question = Question.query.get_or_404(id)
    quiz_id = question.quiz_id
    if QuizProgress.query.filter_by(quiz_id=quiz_id, completed=False).first():
        flash('Cannot delete questions while a quiz attempt is in progress.')
        return redirect(url_for('admin.quiz_questions', quiz_id=quiz_id))
    db.session.delete(question)
    db.session.commit()
    flash('Question deleted successfully.')
    return redirect(url_for('admin.quiz_questions', quiz_id=quiz_id))

# --- User Management ---
@bp.route('/users')
@login_required
@admin_required
def users():
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@bp.route('/user/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_user():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        email = (request.form.get('email') or '').strip()
        password = request.form.get('password') or ''
        if not 3 <= len(username) <= 64 or not 8 <= len(password) <= 128 or len(email) > 120:
            flash('Invalid username, email, or password length.')
            return render_template('admin/create_user.html')
        try:
            email = validate_email(email, check_deliverability=False).normalized
        except EmailNotValidError:
            flash('Invalid email address.')
            return render_template('admin/create_user.html')
        
        if User.query.filter_by(username=username).first() or User.query.filter_by(email=email).first():
            flash('User already exists.')
            return redirect(url_for('admin.create_user'))
            
        user = User(username=username, email=email, role='taker')
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('User created successfully.')
        return redirect(url_for('admin.users'))
    return render_template('admin/create_user.html')

@bp.route('/user/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(id):
    user = User.query.get_or_404(id)
    if user.id == current_user.id:
        flash('You cannot delete your own account.')
        return redirect(url_for('admin.users'))
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully.')
    return redirect(url_for('admin.users'))

@bp.route('/user/<int:id>/promote', methods=['POST'])
@login_required
@admin_required
def promote_user(id):
    user = User.query.get_or_404(id)
    
    if user.role == 'admin':
        flash('User is already an admin.')
        return redirect(url_for('admin.users'))
        
    if user.id == current_user.id:
        flash('You are already an admin.')
        return redirect(url_for('admin.users'))

    user.role = 'admin'
    db.session.commit()
    flash('User promoted and is now an Administrator.')
    return redirect(url_for('admin.users'))

# --- Reports ---
@bp.route('/reports')
@login_required
@admin_required
def reports():
    user_id = request.args.get('user_id', type=int)
    quiz_id = request.args.get('quiz_id', type=int)
    results = filtered_results(user_id, quiz_id)
    return render_template('admin/reports.html', results=results, users=User.query.filter_by(role='taker').all(), quizzes=Quiz.query.all(), user_id=user_id, quiz_id=quiz_id)

def filtered_results(user_id, quiz_id):
    query = Result.query
    if user_id is not None:
        query = query.filter_by(user_id=user_id)
    if quiz_id is not None:
        query = query.filter_by(quiz_id=quiz_id)
    return query.order_by(Result.completed_at.desc()).all()

@bp.route('/reports/export/<fmt>')
@login_required
@admin_required
def export_reports(fmt):
    results = filtered_results(request.args.get('user_id', type=int), request.args.get('quiz_id', type=int))
    if fmt == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['User', 'Quiz', 'Score', 'Total', 'Percentage', 'Date'])
        for r in results:
            writer.writerow([r.user.username, r.quiz.title, r.score, r.total_points, r.percentage, r.completed_at])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name='report.csv'
        )
    # PDF export implementation would go here (simplified for brevity)
    return redirect(url_for('admin.reports'))
