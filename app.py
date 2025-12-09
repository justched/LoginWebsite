import os
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from flask_mail import Mail, Message
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
import time
import sys

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY','dev-secret-key')
# Database
DB_USER = os.environ.get('POSTGRES_USER','postgres')
DB_PASS = os.environ.get('POSTGRES_PASSWORD','postgres')
DB_NAME = os.environ.get('POSTGRES_DB','appdb')
DB_HOST = os.environ.get('POSTGRES_HOST','db')
app.config['SQLALCHEMY_DATABASE_URI'] = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:5432/{DB_NAME}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Mail (MailHog)
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER','mailhog')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT',1025))
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME',None)
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD',None)
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER','noreply@example.com')

db = SQLAlchemy(app)
mail = Mail(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Token serializer for password reset
serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

    def get_id(self):
        return str(self.id)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def wait_for_db(retries=10, delay=1):
    from sqlalchemy import create_engine
    url = app.config['SQLALCHEMY_DATABASE_URI']
    for i in range(retries):
        try:
            engine = create_engine(url)
            conn = engine.connect()
            conn.close()
            return
        except Exception as e:
            print('Waiting for DB...', e, file=sys.stderr)
            time.sleep(delay)
    raise RuntimeError('Could not connect to the database')

# Initialize DB on startup (Flask 3 compatible)
with app.app_context():
    try:
        wait_for_db()
        db.create_all()
    except Exception as e:
        print("Database init error:", e)


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        email = request.form['email'].lower().strip()
        password = request.form['password']
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register'))
        user = User(email=email, password=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash('Registered! You can now login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].lower().strip()
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Logged in successfully', 'success')
            return redirect(url_for('profile'))
        flash('Invalid credentials', 'danger')
        return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out', 'info')
    return redirect(url_for('index'))

@app.route('/forgot', methods=['GET','POST'])
def forgot():
    if request.method == 'POST':
        email = request.form['email'].lower().strip()
        user = User.query.filter_by(email=email).first()
        if user:
            token = serializer.dumps(user.email, salt='password-reset-salt')
            link = url_for('reset_with_token', token=token, _external=True)
            msg = Message('Password Reset', recipients=[user.email])
            msg.body = f'Click the link to reset your password (valid 15 minutes):\n\n{link}\n\nIf you did not request this, ignore.'
            mail.send(msg)
            flash('Password reset email sent (check MailHog)', 'info')
        else:
            flash('If that email exists, a reset link was sent.', 'info')
        return redirect(url_for('index'))
    return render_template('forgot.html')

@app.route('/reset/<token>', methods=['GET','POST'])
def reset_with_token(token):
    try:
        email = serializer.loads(token, salt='password-reset-salt', max_age=900)  # 15 minutes
    except SignatureExpired:
        flash('Token expired', 'danger')
        return redirect(url_for('forgot'))
    except BadSignature:
        flash('Invalid token', 'danger')
        return redirect(url_for('forgot'))

    user = User.query.filter_by(email=email).first_or_404()
    if request.method == 'POST':
        new_password = request.form['password']
        user.password = generate_password_hash(new_password)
        db.session.commit()
        flash('Password has been reset. You can now login.', 'success')
        return redirect(url_for('login'))
    return render_template('reset_with_token.html', token=token)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
