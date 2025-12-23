from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file
from flask_login import login_required, current_user
from app import db
from app.models import User, Quiz, Question, Option, Result
from functools import wraps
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
        title = request.form.get('title')
        description = request.form.get('description')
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
        quiz.title = request.form.get('title')
        quiz.description = request.form.get('description')
        db.session.commit()
        flash('Quiz updated successfully.')
        return redirect(url_for('admin.quizzes'))
    return render_template('admin/edit_quiz.html', quiz=quiz)

@bp.route('/quiz/<int:id>/delete')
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
        text = request.form.get('text')
        q_type = request.form.get('question_type')
        points = int(request.form.get('points'))
        
        question = Question(quiz_id=quiz.id, text=text, question_type=q_type, points=points)
        db.session.add(question)
        db.session.commit()
        
        # Handle options based on type
        if q_type == 'mcq':
            options = request.form.getlist('option_text')
            correct_idx = int(request.form.get('correct_option'))
            for idx, opt_text in enumerate(options):
                is_correct = (idx == correct_idx)
                option = Option(question_id=question.id, text=opt_text, is_correct=is_correct)
                db.session.add(option)
        elif q_type == 'true_false':
            correct_val = request.form.get('correct_tf')
            db.session.add(Option(question_id=question.id, text='True', is_correct=(correct_val == 'True')))
            db.session.add(Option(question_id=question.id, text='False', is_correct=(correct_val == 'False')))
        elif q_type == 'short_answer':
            question.correct_answer = request.form.get('correct_answer_text')
            
        db.session.commit()
        flash('Question added successfully.')
        return redirect(url_for('admin.quiz_questions', quiz_id=quiz.id))
    return render_template('admin/add_question.html', quiz=quiz)

@bp.route('/question/<int:id>/delete')
@login_required
@admin_required
def delete_question(id):
    question = Question.query.get_or_404(id)
    quiz_id = question.quiz_id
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
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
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

@bp.route('/user/<int:id>/delete')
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
    results = Result.query.all()
    return render_template('admin/reports.html', results=results)

@bp.route('/reports/export/<fmt>')
@login_required
@admin_required
def export_reports(fmt):
    results = Result.query.all()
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
