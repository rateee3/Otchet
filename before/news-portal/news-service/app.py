from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///news.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Article(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    content = db.Column(db.Text, nullable=False)
    summary = db.Column(db.Text)
    source = db.Column(db.String(200), default='Редакция портала')
    category = db.Column(db.String(50), nullable=False)
    url = db.Column(db.String(500))
    image_url = db.Column(db.String(500))
    published_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    views_count = db.Column(db.Integer, default=0)
    author_id = db.Column(db.Integer, nullable=False)  # ID редактора, создавшего статью
    is_published = db.Column(db.Boolean, default=True)

@app.route('/api/articles/<int:article_id>')
def get_article(article_id):
    article = Article.query.get_or_404(article_id)
    
    # Увеличиваем счетчик просмотров
    article.views_count += 1
    db.session.commit()
    
    return jsonify({
        'id': article.id,
        'title': article.title,
        'content': article.content,
        'summary': article.summary,
        'source': article.source,
        'category': article.category,
        'url': article.url,
        'image_url': article.image_url,
        'published_at': article.published_at.strftime('%d.%m.%Y %H:%M') if article.published_at else '',
        'views_count': article.views_count,
        'author_id': article.author_id,
        'is_published': article.is_published
    })

@app.route('/api/articles', methods=['POST'])
def create_article():
    """Создание новой статьи редактором"""
    data = request.json
    
    required_fields = ['title', 'content', 'category', 'author_id']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'Missing required field: {field}'}), 400
    
    article = Article(
        title=data['title'],
        content=data['content'],
        summary=data.get('summary', data['content'][:200] + '...'),
        source=data.get('source', 'Редакция портала'),
        category=data['category'],
        url=data.get('url', ''),
        image_url=data.get('image_url', ''),
        published_at=datetime.now(),
        author_id=data['author_id'],
        is_published=data.get('is_published', True)
    )
    
    db.session.add(article)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'id': article.id,
        'message': 'Статья успешно создана'
    })

@app.route('/api/articles/<int:article_id>', methods=['PUT'])
def update_article(article_id):
    """Обновление статьи"""
    data = request.json
    article = Article.query.get_or_404(article_id)
    
    # Проверка прав (автор или админ)
    if article.author_id != data.get('author_id'):
        # Проверка на админа будет на уровне API Gateway
        pass
    
    if 'title' in data:
        article.title = data['title']
    if 'content' in data:
        article.content = data['content']
        if 'summary' not in data:
            article.summary = data['content'][:200] + '...'
    if 'summary' in data:
        article.summary = data['summary']
    if 'source' in data:
        article.source = data['source']
    if 'category' in data:
        article.category = data['category']
    if 'image_url' in data:
        article.image_url = data['image_url']
    if 'is_published' in data:
        article.is_published = data['is_published']
    
    article.updated_at = datetime.now()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Статья успешно обновлена'
    })

@app.route('/api/articles/<int:article_id>', methods=['DELETE'])
def delete_article(article_id):
    """Удаление статьи"""
    author_id = request.args.get('author_id', type=int)
    article = Article.query.get_or_404(article_id)
    
    # Проверка прав
    if article.author_id != author_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    db.session.delete(article)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Статья удалена'})

@app.route('/api/articles/author/<int:author_id>')
def get_author_articles(author_id):
    """Получение статей конкретного автора"""
    articles = Article.query.filter_by(author_id=author_id).order_by(
        Article.published_at.desc()
    ).all()
    
    return jsonify({
        'articles': [{
            'id': a.id,
            'title': a.title,
            'summary': a.summary,
            'source': a.source,
            'category': a.category,
            'published_at': a.published_at.strftime('%d.%m.%Y %H:%M') if a.published_at else '',
            'views_count': a.views_count,
            'is_published': a.is_published
        } for a in articles]
    })

@app.route('/api/search')
def search():
    query = request.args.get('q', '')
    category = request.args.get('category', '')
    
    if not query:
        return jsonify({'articles': []})
    
    articles_query = Article.query.filter(
        Article.title.contains(query) | Article.content.contains(query)
    )
    
    if category and category != 'all':
        articles_query = articles_query.filter_by(category=category)
    
    articles = articles_query.filter_by(is_published=True).order_by(
        Article.published_at.desc()
    ).limit(50).all()
    
    return jsonify({
        'articles': [{
            'id': a.id,
            'title': a.title,
            'summary': a.summary,
            'source': a.source,
            'category': a.category,
            'image_url': a.image_url,
            'published_at': a.published_at.strftime('%d.%m.%Y %H:%M') if a.published_at else ''
        } for a in articles]
    })

@app.route('/api/admin/stats/articles')
def get_articles_stats():
    count = Article.query.count()
    published = Article.query.filter_by(is_published=True).count()
    
    category_stats = db.session.query(
        Article.category, db.func.count(Article.id)
    ).group_by(Article.category).all()
    
    return jsonify({
        'count': count,
        'published': published,
        'category_stats': [{'category': c, 'count': cnt} for c, cnt in category_stats]
    })

@app.route('/api/articles/list')
def get_articles_list():
    """Получение списка всех опубликованных статей (для feed-service)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    category = request.args.get('category')
    limit = request.args.get('limit', type=int)
    
    query = Article.query.filter_by(is_published=True)
    
    if category:
        query = query.filter_by(category=category)
    
    query = query.order_by(Article.published_at.desc())
    
    if limit:
        articles = query.limit(limit).all()
    else:
        articles = query.offset((page - 1) * per_page).limit(per_page).all()
    
    return jsonify({
        'articles': [{
            'id': a.id,
            'title': a.title,
            'summary': a.summary,
            'source': a.source,
            'category': a.category,
            'image_url': a.image_url,
            'published_at': a.published_at.strftime('%d.%m.%Y %H:%M') if a.published_at else '',
            'views_count': a.views_count
        } for a in articles],
        'total': query.count()
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Создание тестовых статей
        if Article.query.count() == 0:
            test_articles = [
                Article(
                    title='Новый технопарк открылся в Москве',
                    content='В Москве состоялось открытие нового технопарка площадью 50 тысяч квадратных метров...',
                    summary='Крупнейший технопарк столицы начал свою работу',
                    category='technology',
                    author_id=2,  # editor
                    image_url='https://via.placeholder.com/800x400?text=Technopark'
                ),
                Article(
                    title='Российские ученые совершили прорыв в квантовой физике',
                    content='Группа российских физиков из МГУ разработала новый метод квантовых вычислений...',
                    summary='Новый метод позволит создавать более мощные квантовые компьютеры',
                    category='science',
                    author_id=2,
                    image_url='https://via.placeholder.com/800x400?text=Science'
                ),
                Article(
                    title='Рост экономики составил 3% за квартал',
                    content='По данным Росстата, рост ВВП России в первом квартале составил 3%...',
                    summary='Экономика показывает уверенный рост',
                    category='business',
                    author_id=2,
                    image_url='https://via.placeholder.com/800x400?text=Economy'
                )
            ]
            for article in test_articles:
                db.session.add(article)
            db.session.commit()
    app.run(port=5003, debug=True)