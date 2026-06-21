from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from datetime import datetime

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

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already exists'}), 400
    
    user = User(username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'user_id': user.id,
        'username': user.username
    })

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    if user and user.check_password(password):
        return jsonify({
            'success': True,
            'user_id': user.id,
            'username': user.username
        })
    
    return jsonify({'error': 'Invalid credentials'}), 401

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
# Добавить в конец файла после существующего кода

@app.route('/api/users', methods=['GET'])
def get_all_users():
    """Получение всех пользователей (админ)"""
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
    """Обновление роли пользователя (админ)"""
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
    """Удаление пользователя (админ)"""
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/users/<int:user_id>/make-editor', methods=['POST'])
def make_editor(user_id):
    """Назначение редактором"""
    user = User.query.get_or_404(user_id)
    user.is_editor = True
    db.session.commit()
    return jsonify({'success': True, 'is_editor': True})

@app.route('/api/users/<int:user_id>/remove-editor', methods=['POST'])
def remove_editor(user_id):
    """Снятие роли редактора"""
    user = User.query.get_or_404(user_id)
    user.is_editor = False
    db.session.commit()
    return jsonify({'success': True, 'is_editor': False})

if __name__ == '__main__':
    with app.app_context():
        # Создаем таблицы
        db.create_all()
        
        # Создание тестового администратора
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@example.com', is_admin=True)
            admin.set_password('admin123')
            db.session.add(admin)
            print("Тестовый администратор создан")
        
        # Создание тестового редактора
        if not User.query.filter_by(username='editor').first():
            editor = User(username='editor', email='editor@example.com', is_editor=True)
            editor.set_password('editor123')
            db.session.add(editor)
            print("Тестовый редактор создан")
        
        # Создание обычного пользователя
        if not User.query.filter_by(username='user').first():
            user = User(username='user', email='user@example.com', is_admin=False, is_editor=False)
            user.set_password('user123')
            db.session.add(user)
            print("Тестовый пользователь создан")
        
        db.session.commit()
    
    app.run(port=5001, debug=True)