from flask import Flask, render_template, request, jsonify, session, redirect
import requests
from functools import wraps
import concurrent.futures
from functools import lru_cache
import time
import re

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'

# URL микросервисов
AUTH_SERVICE_URL = 'http://localhost:5001'
PREFERENCES_SERVICE_URL = 'http://localhost:5002'
NEWS_SERVICE_URL = 'http://localhost:5003'
FEED_SERVICE_URL = 'http://localhost:5004'
HISTORY_SERVICE_URL = 'http://localhost:5005'
COMMENTS_SERVICE_URL = 'http://localhost:5006'

# Кэширование результатов (TTL 60 секунд)
@lru_cache(maxsize=128)
def get_cached_news(category=None, limit=50):
    """Получение новостей с кэшированием"""
    try:
        response = requests.get(
            f'{NEWS_SERVICE_URL}/api/articles/list',
            params={'category': category, 'limit': limit},
            timeout=3
        )
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"Cache error: {e}")
    return {'articles': []}

def clear_cache():
    """Очистка кэша"""
    get_cached_news.cache_clear()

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
        try:
            response = requests.get(
                f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}/is-admin',
                timeout=2
            )
            if response.status_code != 200 or not response.json().get('is_admin'):
                return redirect('/')
        except:
            return redirect('/')
        return f(*args, **kwargs)
    return decorated_function

def editor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                admin_future = executor.submit(
                    requests.get,
                    f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}/is-admin',
                    timeout=2
                )
                editor_future = executor.submit(
                    requests.get,
                    f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}/is-editor',
                    timeout=2
                )
                
                admin_response = admin_future.result()
                editor_response = editor_future.result()
                
                is_admin = admin_response.status_code == 200 and admin_response.json().get('is_admin', False)
                is_editor = editor_response.status_code == 200 and editor_response.json().get('is_editor', False)
                
                if not (is_admin or is_editor):
                    return redirect('/')
        except:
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
        try:
            response = requests.post(
                f'{AUTH_SERVICE_URL}/api/register',
                json=data,
                timeout=5
            )
            if response.status_code == 200:
                user_data = response.json()
                session['user_id'] = user_data['user_id']
                session['username'] = user_data['username']
                session['is_admin'] = False
                session['is_editor'] = False
                
                response_data = user_data
                response_data['redirect'] = '/dashboard'
                return jsonify(response_data), response.status_code
            
            return jsonify(response.json()), response.status_code
        except requests.exceptions.Timeout:
            return jsonify({'error': 'Сервер временно недоступен. Попробуйте позже.'}), 503
        except Exception as e:
            return jsonify({'error': 'Ошибка соединения с сервером'}), 500
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.json if request.is_json else request.form
        try:
            response = requests.post(
                f'{AUTH_SERVICE_URL}/api/login',
                json=data,
                timeout=5
            )
            if response.status_code == 200:
                user_data = response.json()
                session['user_id'] = user_data['user_id']
                session['username'] = user_data['username']
                
                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                        admin_future = executor.submit(
                            requests.get,
                            f'{AUTH_SERVICE_URL}/api/users/{user_data["user_id"]}/is-admin',
                            timeout=2
                        )
                        editor_future = executor.submit(
                            requests.get,
                            f'{AUTH_SERVICE_URL}/api/users/{user_data["user_id"]}/is-editor',
                            timeout=2
                        )
                        
                        admin_response = admin_future.result()
                        editor_response = editor_future.result()
                        
                        session['is_admin'] = admin_response.status_code == 200 and admin_response.json().get('is_admin', False)
                        session['is_editor'] = editor_response.status_code == 200 and editor_response.json().get('is_editor', False)
                except:
                    session['is_admin'] = False
                    session['is_editor'] = False
                
                response_data = user_data
                response_data['redirect'] = '/dashboard'
                return jsonify(response_data), response.status_code
            
            return jsonify(response.json()), response.status_code
        except requests.exceptions.Timeout:
            return jsonify({'error': 'Сервер временно недоступен. Попробуйте позже.'}), 503
        except Exception as e:
            return jsonify({'error': 'Ошибка соединения с сервером'}), 500
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/profile')
@login_required
def profile():
    try:
        user_response = requests.get(
            f'{AUTH_SERVICE_URL}/api/users/{session["user_id"]}',
            timeout=3
        )
        user_data = user_response.json() if user_response.status_code == 200 else {}
        
        session['is_admin'] = user_data.get('is_admin', False)
        session['is_editor'] = user_data.get('is_editor', False)
        
        return render_template('profile.html', user=user_data)
    except:
        return render_template('profile.html', user={'username': session.get('username', 'Пользователь')})

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/article/<int:article_id>')
@login_required
def view_article(article_id):
    try:
        # Параллельные запросы для ускорения
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            article_future = executor.submit(
                requests.get,
                f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
                timeout=5
            )
            comments_future = executor.submit(
                requests.get,
                f'{COMMENTS_SERVICE_URL}/api/comments/{article_id}',
                timeout=5
            )
            
            article_response = article_future.result()
            comments_response = comments_future.result()
        
        if article_response.status_code != 200:
            return render_template('error.html', error='Статья не найдена')
        
        article_data = article_response.json()
        
        # Запись в историю (асинхронно, не блокирует)
        try:
            requests.post(
                f'{HISTORY_SERVICE_URL}/api/history',
                json={'user_id': session['user_id'], 'article_id': article_id},
                timeout=2
            )
        except:
            pass
        
        return render_template('article.html', article=article_data)
    except requests.exceptions.Timeout:
        return render_template('error.html', error='Сервер временно недоступен. Попробуйте позже.')
    except Exception as e:
        print(f"Article error: {e}")
        return render_template('error.html', error='Ошибка загрузки статьи')

@app.route('/editor')
@editor_required
def editor_panel():
    return render_template('editor.html')

@app.route('/editor/create-article', methods=['GET', 'POST'])
@editor_required
def create_article():
    if request.method == 'POST':
        data = request.json if request.is_json else request.form
        data['author_id'] = session['user_id']
        
        try:
            response = requests.post(
                f'{NEWS_SERVICE_URL}/api/articles',
                json=data,
                timeout=5
            )
            return jsonify(response.json()), response.status_code
        except:
            return jsonify({'error': 'Ошибка создания статьи'}), 500
    
    return render_template('create_article.html')

@app.route('/editor/my-articles')
@editor_required
def my_articles():
    try:
        response = requests.get(
            f'{NEWS_SERVICE_URL}/api/articles/author/{session["user_id"]}',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'articles': []}), 500

@app.route('/editor/articles/<int:article_id>/edit', methods=['GET', 'PUT'])
@editor_required
def edit_article(article_id):
    if request.method == 'PUT':
        data = request.json
        data['author_id'] = session['user_id']
        
        try:
            response = requests.put(
                f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
                json=data,
                timeout=5
            )
            return jsonify(response.json()), response.status_code
        except:
            return jsonify({'error': 'Ошибка обновления статьи'}), 500
    
    try:
        article_response = requests.get(
            f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
            timeout=3
        )
        if article_response.status_code != 200:
            return redirect('/editor')
        
        article_data = article_response.json()
        return render_template('edit_article.html', article=article_data)
    except:
        return render_template('error.html', error='Ошибка загрузки статьи')

@app.route('/editor/articles/<int:article_id>/delete', methods=['DELETE'])
@editor_required
def delete_article(article_id):
    try:
        response = requests.delete(
            f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
            params={'author_id': session['user_id']},
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка удаления'}), 500

@app.route('/admin')
@admin_required
def admin_panel():
    return render_template('admin.html')

@app.route('/api/preferences', methods=['GET', 'POST', 'PUT'])
@login_required
def api_preferences():
    try:
        if request.method == 'GET':
            response = requests.get(
                f'{PREFERENCES_SERVICE_URL}/api/preferences',
                params={'user_id': session['user_id']},
                timeout=3
            )
        elif request.method == 'POST':
            data = request.json
            data['user_id'] = session['user_id']
            response = requests.post(
                f'{PREFERENCES_SERVICE_URL}/api/preferences',
                json=data,
                timeout=3
            )
        elif request.method == 'PUT':
            data = request.json
            data['user_id'] = session['user_id']
            response = requests.put(
                f'{PREFERENCES_SERVICE_URL}/api/preferences',
                json=data,
                timeout=3
            )
        return jsonify(response.json()), response.status_code
    except requests.exceptions.Timeout:
        return jsonify({'error': 'Сервер предпочтений не отвечает'}), 503
    except:
        return jsonify({'error': 'Ошибка обработки запроса'}), 500

@app.route('/api/preferences/<int:preference_id>', methods=['DELETE'])
@login_required
def delete_preference(preference_id):
    try:
        response = requests.delete(
            f'{PREFERENCES_SERVICE_URL}/api/preferences/{preference_id}',
            params={'user_id': session['user_id']},
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка удаления'}), 500

@app.route('/api/personalized-feed')
@login_required
def get_personalized_feed():
    user_id = session['user_id']
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    category = request.args.get('category', 'all')
    
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            prefs_future = executor.submit(
                requests.get,
                f'{PREFERENCES_SERVICE_URL}/api/preferences',
                params={'user_id': user_id},
                timeout=2
            )
            history_future = executor.submit(
                requests.get,
                f'{HISTORY_SERVICE_URL}/api/history',
                params={'user_id': user_id},
                timeout=2
            )
            
            prefs_response = prefs_future.result()
            history_response = history_future.result()
        
        preferences = prefs_response.json() if prefs_response.status_code == 200 else []
        preference_categories = [p['category'] for p in preferences] if preferences else []
        
        cache_category = preference_categories[0] if preference_categories else None
        
        news_data = get_cached_news(cache_category, limit=50)
        all_articles = news_data.get('articles', [])
        
        if preference_categories:
            filtered_articles = [a for a in all_articles if a.get('category') in preference_categories]
        else:
            filtered_articles = all_articles
        
        if category and category != 'all':
            filtered_articles = [a for a in filtered_articles if a.get('category') == category]
        
        start = (page - 1) * per_page
        end = start + per_page
        paginated_articles = filtered_articles[start:end]
        
        total = len(filtered_articles)
        total_pages = (total + per_page - 1) // per_page if total > 0 else 1
        
        return jsonify({
            'articles': paginated_articles,
            'total_pages': total_pages,
            'current_page': page,
            'has_next': page < total_pages,
            'has_prev': page > 1,
            'total_articles': total
        })
    except Exception as e:
        print(f"Feed error: {e}")
        return jsonify({
            'articles': [],
            'total_pages': 1,
            'current_page': 1,
            'has_next': False,
            'has_prev': False
        })

@app.route('/api/search')
@login_required
def search_articles():
    try:
        response = requests.get(
            f'{NEWS_SERVICE_URL}/api/search',
            params=request.args,
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'articles': []}), 500

@app.route('/api/history')
@login_required
def get_reading_history():
    try:
        response = requests.get(
            f'{HISTORY_SERVICE_URL}/api/history',
            params={'user_id': session['user_id']},
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'history': []}), 500

@app.route('/api/articles', methods=['POST'])
@editor_required
def create_article_api():
    data = request.json
    data['author_id'] = session['user_id']
    
    try:
        response = requests.post(
            f'{NEWS_SERVICE_URL}/api/articles',
            json=data,
            timeout=5
        )
        clear_cache()
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка создания'}), 500

@app.route('/api/articles/<int:article_id>', methods=['PUT'])
@editor_required
def update_article_api(article_id):
    data = request.json
    data['author_id'] = session['user_id']
    
    try:
        response = requests.put(
            f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
            json=data,
            timeout=5
        )
        clear_cache()
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка обновления'}), 500

@app.route('/api/articles/<int:article_id>', methods=['DELETE'])
@editor_required
def delete_article_api(article_id):
    try:
        response = requests.delete(
            f'{NEWS_SERVICE_URL}/api/articles/{article_id}',
            params={'author_id': session['user_id']},
            timeout=3
        )
        clear_cache()
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка удаления'}), 500

@app.route('/api/articles/author/<int:author_id>')
@login_required
def get_author_articles(author_id):
    try:
        response = requests.get(
            f'{NEWS_SERVICE_URL}/api/articles/author/{author_id}',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'articles': []}), 500

@app.route('/api/fetch-news', methods=['POST'])
@admin_required
def fetch_news():
    try:
        response = requests.post(
            f'{NEWS_SERVICE_URL}/api/fetch-news',
            json=request.json,
            timeout=10
        )
        clear_cache()
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка загрузки новостей'}), 500

@app.route('/api/admin/stats')
@admin_required
def get_admin_stats():
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            users_future = executor.submit(
                requests.get,
                f'{AUTH_SERVICE_URL}/api/admin/stats/users',
                timeout=3
            )
            articles_future = executor.submit(
                requests.get,
                f'{NEWS_SERVICE_URL}/api/admin/stats/articles',
                timeout=3
            )
            history_future = executor.submit(
                requests.get,
                f'{HISTORY_SERVICE_URL}/api/admin/stats/views',
                timeout=3
            )
            
            users_response = users_future.result()
            articles_response = articles_future.result()
            history_response = history_future.result()
        
        stats = {
            'users_count': users_response.json().get('count', 0) if users_response.status_code == 200 else 0,
            'articles_count': articles_response.json().get('count', 0) if articles_response.status_code == 200 else 0,
            'today_views': history_response.json().get('today_views', 0) if history_response.status_code == 200 else 0,
            'category_stats': articles_response.json().get('category_stats', []) if articles_response.status_code == 200 else [],
            'editors_count': users_response.json().get('editors', 0) if users_response.status_code == 200 else 0
        }
        
        return jsonify(stats)
    except:
        return jsonify({
            'users_count': 0,
            'articles_count': 0,
            'today_views': 0,
            'category_stats': [],
            'editors_count': 0
        })

@app.route('/api/comments/<int:article_id>', methods=['GET'])
@login_required
def get_comments(article_id):
    try:
        response = requests.get(
            f'{COMMENTS_SERVICE_URL}/api/comments/{article_id}',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify([]), 500

@app.route('/api/comments', methods=['POST'])
@login_required
def add_comment():
    data = request.json
    data['user_id'] = session['user_id']
    data['username'] = session['username']
    
    try:
        response = requests.post(
            f'{COMMENTS_SERVICE_URL}/api/comments',
            json=data,
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка добавления комментария'}), 500

@app.route('/api/comments/<int:comment_id>', methods=['DELETE'])
@admin_required
def delete_comment(comment_id):
    try:
        response = requests.delete(
            f'{COMMENTS_SERVICE_URL}/api/comments/{comment_id}',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка удаления'}), 500

@app.route('/api/admin/users')
@admin_required
def get_all_users():
    try:
        response = requests.get(
            f'{AUTH_SERVICE_URL}/api/users',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify([]), 500

@app.route('/api/admin/users/<int:user_id>/make-editor', methods=['POST'])
@admin_required
def make_editor(user_id):
    try:
        response = requests.post(
            f'{AUTH_SERVICE_URL}/api/users/{user_id}/make-editor',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка назначения'}), 500

@app.route('/api/admin/users/<int:user_id>/remove-editor', methods=['POST'])
@admin_required
def remove_editor(user_id):
    try:
        response = requests.post(
            f'{AUTH_SERVICE_URL}/api/users/{user_id}/remove-editor',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка снятия роли'}), 500

@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    try:
        response = requests.delete(
            f'{AUTH_SERVICE_URL}/api/users/{user_id}',
            timeout=3
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': 'Ошибка удаления'}), 500

@app.route('/admin/users')
@admin_required
def admin_users():
    return render_template('admin_users.html')

@app.route('/error')
def error_page():
    return render_template('error.html')

if __name__ == '__main__':
    app.run(port=5000, debug=True)