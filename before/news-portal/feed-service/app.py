from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import requests
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///feed.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# URL других сервисов
NEWS_SERVICE_URL = 'http://localhost:5003'

class ArticleCache(db.Model):
    """Кэш статей для быстрого доступа"""
    id = db.Column(db.Integer, primary_key=True)
    article_id = db.Column(db.Integer, unique=True)
    title = db.Column(db.String(500))
    summary = db.Column(db.Text)
    source = db.Column(db.String(200))
    category = db.Column(db.String(50))
    image_url = db.Column(db.String(500))
    published_at = db.Column(db.DateTime)
    cached_at = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/api/feed')
def get_personalized_feed():
    user_id = request.args.get('user_id', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    category = request.args.get('category', 'all')
    
    # Получение предпочтений пользователя из preferences-service
    PREFERENCES_SERVICE_URL = 'http://localhost:5002'
    prefs_response = requests.get(
        f'{PREFERENCES_SERVICE_URL}/api/preferences',
        params={'user_id': user_id}
    )
    
    if prefs_response.status_code != 200:
        return jsonify({'error': 'Failed to get preferences'}), 500
    
    preferences = prefs_response.json()
    preference_categories = [p['category'] for p in preferences]
    
    # Получение статей из news-service (реальные данные)
    articles = get_articles_from_news_service(preference_categories, category, page, per_page)
    
    return jsonify({
        'articles': articles,
        'total_pages': 10,  # Можно сделать динамическим
        'current_page': page,
        'has_next': page < 10,
        'has_prev': page > 1
    })

def get_articles_from_news_service(preference_categories, filter_category, page, per_page):
    """Получение статей из news-service (реальные данные из БД)"""
    try:
        # Запрос к news-service для получения всех опубликованных статей
        response = requests.get(
            f'{NEWS_SERVICE_URL}/api/articles/list',
            params={
                'page': page,
                'per_page': per_page * 3,  # Запрашиваем больше для фильтрации
                'category': filter_category if filter_category != 'all' else None
            }
        )
        
        if response.status_code != 200:
            print(f"Error fetching articles: {response.status_code}")
            return []
        
        data = response.json()
        articles = data.get('articles', [])
        
        # Фильтрация по категориям предпочтений (если есть предпочтения)
        if preference_categories:
            filtered = [a for a in articles if a.get('category') in preference_categories]
        else:
            # Если нет предпочтений, показываем все статьи
            filtered = articles
        
        # Дополнительная фильтрация по выбранной категории (если не all)
        if filter_category and filter_category != 'all':
            filtered = [a for a in filtered if a.get('category') == filter_category]
        
        # Пагинация уже обработана на уровне news-service
        # Но дополнительно ограничиваем количество
        return filtered[:per_page]
        
    except Exception as e:
        print(f"Error getting articles from news-service: {e}")
        return []

def refresh_article_cache():
    """Обновление кэша статей (опционально)"""
    try:
        response = requests.get(f'{NEWS_SERVICE_URL}/api/articles/list', params={'limit': 100})
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            
            # Очистка старого кэша
            ArticleCache.query.delete()
            
            # Добавление новых статей в кэш
            for article in articles:
                cache_entry = ArticleCache(
                    article_id=article['id'],
                    title=article['title'],
                    summary=article.get('summary', ''),
                    source=article.get('source', 'Редакция портала'),
                    category=article.get('category', 'general'),
                    image_url=article.get('image_url', ''),
                    published_at=datetime.strptime(article['published_at'], '%d.%m.%Y %H:%M') if article.get('published_at') else datetime.utcnow()
                )
                db.session.add(cache_entry)
            
            db.session.commit()
            print(f"Cache refreshed with {len(articles)} articles")
    except Exception as e:
        print(f"Error refreshing cache: {e}")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(port=5004, debug=True)