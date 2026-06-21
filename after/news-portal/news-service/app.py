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
    source = db.Column(db.String(200), default='Editorial')
    category = db.Column(db.String(50), nullable=False)
    url = db.Column(db.String(500))
    image_url = db.Column(db.String(500))
    published_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    views_count = db.Column(db.Integer, default=0)
    author_id = db.Column(db.Integer, nullable=False)
    is_published = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'summary': self.summary,
            'source': self.source,
            'category': self.category,
            'url': self.url,
            'image_url': self.image_url,
            'published_at': self.published_at.strftime('%d.%m.%Y %H:%M') if self.published_at else '',
            'views_count': self.views_count,
            'author_id': self.author_id,
            'is_published': self.is_published
        }

@app.route('/api/articles/<int:article_id>')
def get_article(article_id):
    article = Article.query.get_or_404(article_id)
    article.views_count += 1
    db.session.commit()
    return jsonify(article.to_dict())

@app.route('/api/articles', methods=['POST'])
def create_article():
    data = request.json
    
    required_fields = ['title', 'content', 'category', 'author_id']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'Field "{field}" is required'}), 400
    
    if len(data['title']) < 3:
        return jsonify({'error': 'Title must be at least 3 characters'}), 400
    if len(data['content']) < 10:
        return jsonify({'error': 'Content must be at least 10 characters'}), 400
    
    article = Article(
        title=data['title'],
        content=data['content'],
        summary=data.get('summary', data['content'][:200] + '...' if len(data['content']) > 200 else data['content']),
        source=data.get('source', 'Editorial'),
        category=data['category'],
        url=data.get('url', ''),
        image_url=data.get('image_url', ''),
        published_at=datetime.utcnow(),
        author_id=data['author_id'],
        is_published=data.get('is_published', True)
    )
    
    db.session.add(article)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'id': article.id,
        'message': 'Article created successfully'
    })

@app.route('/api/articles/<int:article_id>', methods=['PUT'])
def update_article(article_id):
    data = request.json
    article = Article.query.get_or_404(article_id)
    
    if article.author_id != data.get('author_id'):
        return jsonify({'error': 'You do not have permission to edit this article'}), 403
    
    if 'title' in data:
        if len(data['title']) < 3:
            return jsonify({'error': 'Title must be at least 3 characters'}), 400
        article.title = data['title']
    if 'content' in data:
        if len(data['content']) < 10:
            return jsonify({'error': 'Content must be at least 10 characters'}), 400
        article.content = data['content']
        if 'summary' not in data:
            article.summary = data['content'][:200] + '...' if len(data['content']) > 200 else data['content']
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
    
    article.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Article updated successfully'
    })

@app.route('/api/articles/<int:article_id>', methods=['DELETE'])
def delete_article(article_id):
    author_id = request.args.get('author_id', type=int)
    article = Article.query.get_or_404(article_id)
    
    if article.author_id != author_id:
        return jsonify({'error': 'You do not have permission to delete this article'}), 403
    
    db.session.delete(article)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Article deleted'})

@app.route('/api/articles/author/<int:author_id>')
def get_author_articles(author_id):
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
    query = request.args.get('q', '').strip()
    category = request.args.get('category', '')
    
    if not query:
        return jsonify({'articles': []})
    
    if len(query) < 2:
        return jsonify({'error': 'Minimum 2 characters for search'}), 400
    
    articles_query = Article.query.filter(
        (Article.title.contains(query)) | (Article.content.contains(query)),
        Article.is_published == True
    )
    
    if category and category != 'all':
        articles_query = articles_query.filter_by(category=category)
    
    articles = articles_query.order_by(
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
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    category = request.args.get('category')
    limit = request.args.get('limit', type=int)
    
    query = Article.query.filter_by(is_published=True)
    
    if category and category != 'all':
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
        
        if Article.query.count() == 0:
            test_articles = [
                Article(
                    title='New Technopark Opens in Moscow',
                    content='A new technopark with an area of 50,000 square meters has opened in Moscow. Investments in the project exceeded 10 billion rubles. The technopark will specialize in artificial intelligence and robotics.',
                    summary='The largest technopark in the capital has started operating',
                    category='technology',
                    author_id=2,
                    image_url='https://images.unsplash.com/photo-1518770660439-4636190af475?w=800'
                ),
                Article(
                    title='Russian Scientists Make Breakthrough in Quantum Physics',
                    content='A group of Russian physicists from Moscow State University has developed a new method of quantum computing that can increase the performance of quantum computers by 10 times.',
                    summary='New method will enable more powerful quantum computers',
                    category='science',
                    author_id=2,
                    image_url='https://images.unsplash.com/photo-1635070041078-e363dbe005cb?w=800'
                ),
                Article(
                    title='Russian Economy Grows by 3% in Q1',
                    content='According to Rosstat, Russia\'s GDP growth in the first quarter of 2026 was 3% compared to the same period last year. The main contribution came from industry and construction.',
                    summary='Economy shows steady growth',
                    category='business',
                    author_id=2,
                    image_url='https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=800'
                )
            ]
            for article in test_articles:
                db.session.add(article)
            db.session.commit()
            print("[OK] Test articles created")
    
    print("\n[START] News Service on port 5003")
    app.run(port=5003, debug=True)