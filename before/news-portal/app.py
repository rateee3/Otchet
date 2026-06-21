from flask import Flask, render_template, request, jsonify, session, redirect
import requests
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'

# URL микросервисов
AUTH_SERVICE_URL = 'http://localhost:5001'
PREFERENCES_SERVICE_URL = 'http://localhost:5002'
NEWS_SERVICE_URL = 'http://localhost:5003'
FEED_SERVICE_URL = 'http://localhost:5004'
HISTORY_SERVICE_URL = 'http://localhost:5005'
COMMENTS_SERVICE_URL = 'http://localhost:5006'

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        # Проверка прав через auth-service
        response = requests.get(
            f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}/is-admin'
        )
        if response.status_code != 200 or not response.json().get('is_admin'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated_function

def editor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        # Проверка прав редактора или администратора
        admin_response = requests.get(
            f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}/is-admin'
        )
        editor_response = requests.get(
            f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}/is-editor'
        )
        
        is_admin = admin_response.status_code == 200 and admin_response.json().get('is_admin')
        is_editor = editor_response.status_code == 200 and editor_response.json().get('is_editor')
        
        if not (is_admin or is_editor):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.json if request.is_json else request.form
        # Вызов auth-service
        response = requests.post(
            f'{AUTH_SERVICE_URL}/api/register',
            json=data
        )
        if response.status_code == 200:
            user_data = response.json()
            session['user_id'] = user_data['user_id']
            session['username'] = user_data['username']
            session['is_admin'] = False
            session['is_editor'] = False
            
            # Добавляем redirect в ответ
            response_data = user_data
            response_data['redirect'] = '/dashboard'
            return jsonify(response_data), response.status_code
            
        return jsonify(response.json()), response.status_code
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.json if request.is_json else request.form
        response = requests.post(
            f'{AUTH_SERVICE_URL}/api/login',
            json=data
        )
        if response.status_code == 200:
            user_data = response.json()
            session['user_id'] = user_data['user_id']
            session['username'] = user_data['username']
            
            # Проверка ролей для передачи в шаблон
            try:
                admin_response = requests.get(
                    f'{AUTH_SERVICE_URL}/api/users/{user_data["user_id"]}/is-admin'
                )
                editor_response = requests.get(
                    f'{AUTH_SERVICE_URL}/api/users/{user_data["user_id"]}/is-editor'
                )
                
                session['is_admin'] = admin_response.status_code == 200 and admin_response.json().get('is_admin', False)
                session['is_editor'] = editor_response.status_code == 200 and editor_response.json().get('is_editor', False)
            except:
                session['is_admin'] = False
                session['is_editor'] = False
            
            # Добавляем redirect в ответ
            response_data = user_data
            response_data['redirect'] = '/dashboard'
            return jsonify(response_data), response.status_code
        
        return jsonify(response.json()), response.status_code
    
    return render_template('login.html')
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/profile')
@login_required
def profile():
    # Получение данных пользователя из auth-service
    user_response = requests.get(
        f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}'
    )
    user_data = user_response.json()
    
    # Обновление ролей в сессии
    session['is_admin'] = user_data.get('is_admin', False)
    session['is_editor'] = user_data.get('is_editor', False)
    
    return render_template('profile.html', user=user_data)

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/article/<int:article_id>')
@login_required
def view_article(article_id):
    # Получение статьи из news-service
    article_response = requests.get(
        f'{NEWS_SERVICE_URL}/api/articles/{article_id}'
    )
    
    if article_response.status_code != 200:
        return redirect('/dashboard')
    
    article_data = article_response.json()
    
    # Запись в историю через history-service
    requests.post(
        f'{HISTORY_SERVICE_URL}/api/history',
        json={
            'user_id': session['user_id'],
            'article_id': article_id
        }
    )
    
    return render_template('article.html', article=article_data)

@app.route('/editor')
@editor_required
def editor_panel():
    """Панель редактора"""
    return render_template('editor.html')

@app.route('/editor/create-article', methods=['GET', 'POST'])
@editor_required
def create_article():
    """Создание новой статьи"""
    if request.method == 'POST':
        data = request.json if request.is_json else request.form
        data['author_id'] = session['user_id']
        
        response = requests.post(
            f'{NEWS_SERVICE_URL}/api/articles',
            json=data
        )
        return jsonify(response.json()), response.status_code
    
    return render_template('create_article.html')

@app.route('/editor/my-articles')
@editor_required
def my_articles():
    """Список статей редактора"""
    response = requests.get(
        f'{NEWS_SERVICE_URL}/api/articles/author/{session["user_id"]}'
    )
    return jsonify(response.json()), response.status_code

@app.route('/editor/articles/<int:article_id>/edit', methods=['GET', 'PUT'])
@editor_required
def edit_article(article_id):
    """Редактирование статьи"""
    if request.method == 'PUT':
        data = request.json
        data['author_id'] = session['user_id']
        
        response = requests.put(
            f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
            json=data
        )
        return jsonify(response.json()), response.status_code
    
    # GET - отображение формы редактирования
    article_response = requests.get(f'{NEWS_SERVICE_URL}/api/articles/{article_id}')
    if article_response.status_code != 200:
        return redirect('/editor')
    
    article_data = article_response.json()
    return render_template('edit_article.html', article=article_data)

@app.route('/editor/articles/<int:article_id>/delete', methods=['DELETE'])
@editor_required
def delete_article(article_id):
    """Удаление статьи"""
    response = requests.delete(
        f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
        params={'author_id': session['user_id']}
    )
    return jsonify(response.json()), response.status_code

@app.route('/admin')
@admin_required
def admin_panel():
    return render_template('admin.html')

# API маршруты (прокси к микросервисам)
@app.route('/api/preferences', methods=['GET', 'POST', 'PUT'])
@login_required
def api_preferences():
    if request.method == 'GET':
        response = requests.get(
            f'{PREFERENCES_SERVICE_URL}/api/preferences',
            params={'user_id': session['user_id']}
        )
    elif request.method == 'POST':
        data = request.json
        data['user_id'] = session['user_id']
        response = requests.post(
            f'{PREFERENCES_SERVICE_URL}/api/preferences',
            json=data
        )
    elif request.method == 'PUT':
        data = request.json
        data['user_id'] = session['user_id']
        response = requests.put(
            f'{PREFERENCES_SERVICE_URL}/api/preferences',
            json=data
        )
    
    return jsonify(response.json()), response.status_code

@app.route('/api/preferences/<int:preference_id>', methods=['DELETE'])
@login_required
def delete_preference(preference_id):
    response = requests.delete(
        f'{PREFERENCES_SERVICE_URL}/api/preferences/{preference_id}',
        params={'user_id': session['user_id']}
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/personalized-feed')
@login_required
def get_personalized_feed():
    params = request.args.to_dict()
    params['user_id'] = session['user_id']
    
    response = requests.get(
        f'{FEED_SERVICE_URL}/api/feed',
        params=params
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/search')
@login_required
def search_articles():
    response = requests.get(
        f'{NEWS_SERVICE_URL}/api/search',
        params=request.args
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/history')
@login_required
def get_reading_history():
    response = requests.get(
        f'{HISTORY_SERVICE_URL}/api/history',
        params={'user_id': session['user_id']}
    )
    return jsonify(response.json()), response.status_code

# Маршруты для статей (созданных редакторами)
@app.route('/api/articles', methods=['POST'])
@editor_required
def create_article_api():
    """API для создания статьи"""
    data = request.json
    data['author_id'] = session['user_id']
    
    response = requests.post(
        f'{NEWS_SERVICE_URL}/api/articles',
        json=data
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/articles/<int:article_id>', methods=['PUT'])
@editor_required
def update_article_api(article_id):
    """API для обновления статьи"""
    data = request.json
    data['author_id'] = session['user_id']
    
    response = requests.put(
        f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
        json=data
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/articles/<int:article_id>', methods=['DELETE'])
@editor_required
def delete_article_api(article_id):
    """API для удаления статьи"""
    response = requests.delete(
        f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
        params={'author_id': session['user_id']}
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/articles/author/<int:author_id>')
@login_required
def get_author_articles(author_id):
    """Получение статей автора"""
    response = requests.get(
        f'{NEWS_SERVICE_URL}/api/articles/author/{author_id}'
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/fetch-news', methods=['POST'])
@admin_required
def fetch_news():
    response = requests.post(
        f'{NEWS_SERVICE_URL}/api/fetch-news',
        json=request.json
    )
    return jsonify(response.json()), response.status_code

@app.route('/api/admin/stats')
@admin_required
def get_admin_stats():
    # Сбор статистики из всех сервисов
    users_response = requests.get(f'{AUTH_SERVICE_URL}/api/admin/stats/users')
    articles_response = requests.get(f'{NEWS_SERVICE_URL}/api/admin/stats/articles')
    history_response = requests.get(f'{HISTORY_SERVICE_URL}/api/admin/stats/views')
    
    stats = {
        'users_count': users_response.json().get('count', 0),
        'articles_count': articles_response.json().get('count', 0),
        'today_views': history_response.json().get('today_views', 0),
        'category_stats': articles_response.json().get('category_stats', []),
        'editors_count': users_response.json().get('editors', 0)
    }
    
    return jsonify(stats)


@app.route('/api/comments/<int:article_id>', methods=['GET'])
@login_required
def get_comments(article_id):
    response = requests.get(f'{COMMENTS_SERVICE_URL}/api/comments/{article_id}')
    return jsonify(response.json()), response.status_code

@app.route('/api/comments', methods=['POST'])
@login_required
def add_comment():
    data = request.json
    data['user_id'] = session['user_id']
    data['username'] = session['username']
    response = requests.post(f'{COMMENTS_SERVICE_URL}/api/comments', json=data)
    return jsonify(response.json()), response.status_code

@app.route('/api/comments/<int:comment_id>', methods=['DELETE'])
@admin_required
def delete_comment(comment_id):
    response = requests.delete(f'{COMMENTS_SERVICE_URL}/api/comments/{comment_id}')
    return jsonify(response.json()), response.status_code

@app.route('/api/admin/users')
@admin_required
def get_all_users():
    response = requests.get(f'{AUTH_SERVICE_URL}/api/users')
    return jsonify(response.json()), response.status_code

@app.route('/api/admin/users/<int:user_id>/make-editor', methods=['POST'])
@admin_required
def make_editor(user_id):
    response = requests.post(f'{AUTH_SERVICE_URL}/api/users/{user_id}/make-editor')
    return jsonify(response.json()), response.status_code

@app.route('/api/admin/users/<int:user_id>/remove-editor', methods=['POST'])
@admin_required
def remove_editor(user_id):
    response = requests.post(f'{AUTH_SERVICE_URL}/api/users/{user_id}/remove-editor')
    return jsonify(response.json()), response.status_code

@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    response = requests.delete(f'{AUTH_SERVICE_URL}/api/users/{user_id}')
    return jsonify(response.json()), response.status_code

@app.route('/admin/users')
@admin_required
def admin_users():
    return render_template('admin_users.html')

if __name__ == '__main__':
    app.run(port=5000, debug=True)