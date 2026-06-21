from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///history.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class ReadingHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    article_id = db.Column(db.Integer, nullable=False)
    read_at = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/api/history', methods=['GET'])
def get_history():
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    
    history = ReadingHistory.query.filter_by(user_id=user_id).order_by(
        ReadingHistory.read_at.desc()
    ).limit(20).all()
    
    return jsonify({
        'history': [{
            'id': h.id,
            'article_id': h.article_id,
            'article_title': f'Article {h.article_id}',
            'read_at': h.read_at.strftime('%d.%m.%Y %H:%M')
        } for h in history]
    })

@app.route('/api/history', methods=['POST'])
def add_history():
    data = request.json
    user_id = data.get('user_id')
    article_id = data.get('article_id')
    
    if not user_id or not article_id:
        return jsonify({'error': 'user_id and article_id required'}), 400
    
    ten_minutes_ago = datetime.utcnow().replace(minute=datetime.utcnow().minute - 10)
    existing = ReadingHistory.query.filter_by(
        user_id=user_id,
        article_id=article_id
    ).filter(ReadingHistory.read_at > ten_minutes_ago).first()
    
    if not existing:
        history = ReadingHistory(
            user_id=user_id,
            article_id=article_id
        )
        db.session.add(history)
        db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/admin/stats/views')
def get_views_stats():
    today_views = ReadingHistory.query.filter(
        ReadingHistory.read_at >= date.today()
    ).count()
    
    hour_stats = db.session.query(
        db.func.strftime('%H', ReadingHistory.read_at).label('hour'),
        db.func.count().label('count')
    ).filter(
        ReadingHistory.read_at >= date.today()
    ).group_by('hour').all()
    
    return jsonify({
        'today_views': today_views,
        'hourly_stats': [{'hour': h, 'count': c} for h, c in hour_stats]
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    print("\n[START] History Service on port 5005")
    app.run(port=5005, debug=True)