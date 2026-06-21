from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///comments.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    article_id = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, nullable=False)
    username = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/api/comments/<int:article_id>', methods=['GET'])
def get_comments(article_id):
    comments = Comment.query.filter_by(article_id=article_id).order_by(
        Comment.created_at.desc()
    ).all()
    
    return jsonify([{
        'id': c.id,
        'user_id': c.user_id,
        'username': c.username,
        'content': c.content,
        'created_at': c.created_at.strftime('%d.%m.%Y %H:%M')
    } for c in comments])

@app.route('/api/comments', methods=['POST'])
def add_comment():
    data = request.json
    required_fields = ['article_id', 'user_id', 'username', 'content']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'Field "{field}" is required'}), 400
    
    if len(data['content']) < 2:
        return jsonify({'error': 'Comment must be at least 2 characters'}), 400
    if len(data['content']) > 1000:
        return jsonify({'error': 'Comment must not exceed 1000 characters'}), 400
    
    comment = Comment(
        article_id=data['article_id'],
        user_id=data['user_id'],
        username=data['username'],
        content=data['content']
    )
    db.session.add(comment)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'id': comment.id,
        'created_at': comment.created_at.strftime('%d.%m.%Y %H:%M')
    })

@app.route('/api/comments/<int:comment_id>', methods=['DELETE'])
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    db.session.delete(comment)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/admin/stats/comments')
def get_comments_stats():
    total = Comment.query.count()
    today = Comment.query.filter(
        Comment.created_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)
    ).count()
    
    top_users = db.session.query(
        Comment.username,
        db.func.count().label('count')
    ).group_by(Comment.username).order_by(db.func.count().desc()).limit(5).all()
    
    return jsonify({
        'total': total,
        'today': today,
        'top_users': [{'username': u, 'count': c} for u, c in top_users]
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    print("\n[START] Comments Service on port 5006")
    app.run(port=5006, debug=True)