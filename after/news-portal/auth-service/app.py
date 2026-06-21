from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from datetime import datetime
import re

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///auth.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)
    is_editor = db.Column(db.Boolean, default=False)

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

def validate_username(username):
    """Валидация имени пользователя"""
    if not username or len(username) < 3:
        return False, 'Имя пользователя должно содержать минимум 3 символа'
    if len(username) > 50:
        return False, 'Имя пользователя не должно превышать 50 символов'
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return False, 'Имя пользователя может содержать только латиницу, цифры, "_" и "-"'
    return True, ''

def validate_email(email):
    """Валидация email с проверкой домена верхнего уровня"""
    if not email:
        return False, 'Email обязателен для заполнения'
    if len(email) > 120:
        return False, 'Email не должен превышать 120 символов'
    # Проверка формата с доменом верхнего уровня (минимум 2 символа)
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return False, 'Введите корректный email адрес (пример: user@domain.com)'
    return True, ''

def validate_password(password):
    """Валидация пароля"""
    if not password:
        return False, 'Пароль обязателен для заполнения'
    if len(password) < 6:
        return False, 'Пароль должен содержать минимум 6 символов'
    if len(password) > 100:
        return False, 'Пароль не должен превышать 100 символов'
    return True, ''

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    valid, msg = validate_username(username)
    if not valid:
        return jsonify({'error': msg, 'field': 'username'}), 400
    
    valid, msg = validate_email(email)
    if not valid:
        return jsonify({'error': msg, 'field': 'email'}), 400
    
    valid, msg = validate_password(password)
    if not valid:
        return jsonify({'error': msg, 'field': 'password'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({
            'error': f'Пользователь с именем "{username}" уже существует',
            'field': 'username'
        }), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({
            'error': f'Пользователь с email "{email}" уже зарегистрирован',
            'field': 'email'
        }), 400
    
    user = User(username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'user_id': user.id,
        'username': user.username,
        'message': 'Регистрация успешно завершена'
    })

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username:
        return jsonify({'error': 'Введите имя пользователя', 'field': 'username'}), 400
    
    if not password:
        return jsonify({'error': 'Введите пароль', 'field': 'password'}), 400
    
    user = User.query.filter_by(username=username).first()
    if user and user.check_password(password):
        return jsonify({
            'success': True,
            'user_id': user.id,
            'username': user.username,
            'message': 'Вход выполнен успешно'
        })
    
    return jsonify({'error': 'Неверное имя пользователя или пароль'}), 401

@app.route('/api/users/<int:user_id>')
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'created_at': user.created_at.strftime('%d.%m.%Y'),
        'is_admin': user.is_admin,
        'is_editor': user.is_editor
    })

@app.route('/api/users/<int:user_id>/is-admin')
def is_admin(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify({'is_admin': user.is_admin})

@app.route('/api/users/<int:user_id>/is-editor')
def is_editor(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify({'is_editor': user.is_editor})

@app.route('/api/admin/stats/users')
def get_users_stats():
    count = User.query.count()
    editors = User.query.filter_by(is_editor=True).count()
    admins = User.query.filter_by(is_admin=True).count()
    return jsonify({
        'count': count,
        'editors': editors,
        'admins': admins
    })

@app.route('/api/users', methods=['GET'])
def get_all_users():
    users = User.query.all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'email': u.email,
        'created_at': u.created_at.strftime('%d.%m.%Y'),
        'is_admin': u.is_admin,
        'is_editor': u.is_editor
    } for u in users])

@app.route('/api/users/<int:user_id>/role', methods=['PUT'])
def update_user_role(user_id):
    data = request.json
    user = User.query.get_or_404(user_id)
    
    if 'is_admin' in data:
        user.is_admin = data['is_admin']
    if 'is_editor' in data:
        user.is_editor = data['is_editor']
    
    db.session.commit()
    return jsonify({
        'success': True,
        'user_id': user.id,
        'is_admin': user.is_admin,
        'is_editor': user.is_editor
    })

@app.route('/api/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/users/<int:user_id>/make-editor', methods=['POST'])
def make_editor(user_id):
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        return jsonify({'error': 'Администратор не может быть назначен редактором'}), 400
    user.is_editor = True
    db.session.commit()
    return jsonify({'success': True, 'is_editor': True})

@app.route('/api/users/<int:user_id>/remove-editor', methods=['POST'])
def remove_editor(user_id):
    user = User.query.get_or_404(user_id)
    user.is_editor = False
    db.session.commit()
    return jsonify({'success': True, 'is_editor': False})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@example.com', is_admin=True, is_editor=True)
            admin.set_password('admin123')
            db.session.add(admin)
            print("[OK] Тестовый администратор создан (admin/admin123)")
        
        if not User.query.filter_by(username='editor').first():
            editor = User(username='editor', email='editor@example.com', is_editor=True)
            editor.set_password('editor123')
            db.session.add(editor)
            print("[OK] Тестовый редактор создан (editor/editor123)")
        
        if not User.query.filter_by(username='user').first():
            user = User(username='user', email='user@example.com', is_admin=False, is_editor=False)
            user.set_password('user123')
            db.session.add(user)
            print("[OK] Тестовый пользователь создан (user/user123)")
        
        db.session.commit()
    
    print("\n[START] Auth Service on port 5001")
    app.run(port=5001, debug=True)