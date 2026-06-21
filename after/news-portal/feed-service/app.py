from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import requests
from datetime import datetime
import concurrent.futures

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///feed.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

NEWS_SERVICE_URL = 'http://localhost:5003'
PREFERENCES_SERVICE_URL = 'http://localhost:5002'

class ArticleCache(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    article_id = db.Column(db.Integer, unique=True)
    title = db.Column(db.String(500))
    summary = db.Column(db.Text)
    source = db.Column(db.String(200))
    category = db.Column(db.String(50))
    image_url = db.Column(db.String(500))
    published_at = db.Column(db.DateTime)
    cached_at = db.Column(db.DateTime, default=datetime.utcnow)
    views_count = db.Column(db.Integer, default=0)

@app.route('/api/feed')
def get_personalized_feed():
    user_id = request.args.get('user_id', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    category = request.args.get('category', 'all')
    
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            prefs_future = executor.submit(
                requests.get,
                f'{PREFERENCES_SERVICE_URL}/api/preferences',
                params={'user_id': user_id},
                timeout=2
            )
            
            prefs_response = prefs_future.result()
        
        preferences = prefs_response.json() if prefs_response.status_code == 200 else []
        preference_categories = [p['category'] for p in preferences] if preferences else []
        
        articles = get_articles_from_news_service(preference_categories, category, page, per_page)
        
        return jsonify({
            'articles': articles,
            'total_pages': 10,
            'current_page': page,
            'has_next': page < 10,
            'has_prev': page > 1
        })
    except Exception as e:
        print(f"Feed error: {e}")
        return jsonify({
            'articles': [],
            'total_pages': 1,
            'current_page': page,
            'has_next': False,
            'has_prev': False
        })

def get_articles_from_news_service(preference_categories, filter_category, page, per_page):
    try:
        response = requests.get(
            f'{NEWS_SERVICE_URL}/api/articles/list',
            params={
                'page': page,
                'per_page': per_page * 3,
                'category': filter_category if filter_category != 'all' else None
            },
            timeout=3
        )
        
        if response.status_code != 200:
            return []
        
        data = response.json()
        articles = data.get('articles', [])
        
        if preference_categories:
            filtered = [a for a in articles if a.get('category') in preference_categories]
        else:
            filtered = articles
        
        if filter_category and filter_category != 'all':
            filtered = [a for a in filtered if a.get('category') == filter_category]
        
        return filtered[:per_page]
    except Exception as e:
        print(f"Error fetching articles: {e}")
        return []

@app.route('/api/feed/refresh-cache', methods=['POST'])
def refresh_cache():
    try:
        response = requests.get(f'{NEWS_SERVICE_URL}/api/articles/list', params={'limit': 100}, timeout=5)
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            
            ArticleCache.query.delete()
            
            for article in articles:
                cache_entry = ArticleCache(
                    article_id=article['id'],
                    title=article['title'],
                    summary=article.get('summary', ''),
                    source=article.get('source', 'Editorial'),
                    category=article.get('category', 'general'),
                    image_url=article.get('image_url', ''),
                    views_count=article.get('views_count', 0),
                    published_at=datetime.strptime(article['published_at'], '%d.%m.%Y %H:%M') if article.get('published_at') else datetime.utcnow()
                )
                db.session.add(cache_entry)
            
            db.session.commit()
            return jsonify({'success': True, 'count': len(articles)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    print("\n[START] Feed Service on port 5004")
    app.run(port=5004, debug=True)