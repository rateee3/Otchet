from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///preferences.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class UserPreference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    preference_score = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/api/preferences', methods=['GET'])
def get_preferences():
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    
    preferences = UserPreference.query.filter_by(user_id=user_id).all()
    return jsonify([{
        'id': p.id,
        'category': p.category,
        'preference_score': p.preference_score
    } for p in preferences])

@app.route('/api/preferences', methods=['POST'])
def add_preference():
    data = request.json
    user_id = data.get('user_id')
    category = data.get('category')
    preference_score = data.get('preference_score', 1)
    
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    if not category:
        return jsonify({'error': 'category required'}), 400
    
    valid_categories = ['business', 'technology', 'science', 'health', 'sports', 'entertainment', 'general']
    if category not in valid_categories:
        return jsonify({'error': f'Invalid category. Available: {", ".join(valid_categories)}'}), 400
    
    if not 1 <= preference_score <= 5:
        return jsonify({'error': 'preference_score must be between 1 and 5'}), 400
    
    existing = UserPreference.query.filter_by(
        user_id=user_id, category=category
    ).first()
    
    if existing:
        return jsonify({'error': f'Category "{category}" already added'}), 400
    
    preference = UserPreference(
        user_id=user_id,
        category=category,
        preference_score=preference_score
    )
    db.session.add(preference)
    db.session.commit()
    
    return jsonify({'success': True, 'id': preference.id})

@app.route('/api/preferences', methods=['PUT'])
def update_preference():
    data = request.json
    preference_id = data.get('id')
    user_id = data.get('user_id')
    preference_score = data.get('preference_score')
    
    if not preference_id or not user_id:
        return jsonify({'error': 'id and user_id required'}), 400
    
    preference = UserPreference.query.get_or_404(preference_id)
    
    if preference.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    if preference_score:
        if not 1 <= preference_score <= 5:
            return jsonify({'error': 'preference_score must be between 1 and 5'}), 400
        preference.preference_score = preference_score
    
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/preferences/<int:preference_id>', methods=['DELETE'])
def delete_preference(preference_id):
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    
    preference = UserPreference.query.get_or_404(preference_id)
    
    if preference.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    db.session.delete(preference)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/admin/stats/preferences')
def get_preferences_stats():
    total = UserPreference.query.count()
    
    category_stats = db.session.query(
        UserPreference.category,
        db.func.count().label('count'),
        db.func.avg(UserPreference.preference_score).label('avg_score')
    ).group_by(UserPreference.category).all()
    
    return jsonify({
        'total': total,
        'category_stats': [{
            'category': c,
            'count': cnt,
            'avg_score': round(avg, 2) if avg else 0
        } for c, cnt, avg in category_stats]
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    print("\n[START] Preferences Service on port 5002")
    app.run(port=5002, debug=True)