from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///preferences.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class UserPreference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)  # ID из auth-service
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
    
    # Проверка дубликатов
    existing = UserPreference.query.filter_by(
        user_id=user_id, category=category
    ).first()
    
    if existing:
        return jsonify({'error': 'Preference already exists'}), 400
    
    preference = UserPreference(
        user_id=user_id,
        category=category,
        preference_score=data.get('preference_score', 1)
    )
    db.session.add(preference)
    db.session.commit()
    
    return jsonify({'success': True, 'id': preference.id})

@app.route('/api/preferences', methods=['PUT'])
def update_preference():
    data = request.json
    preference_id = data.get('id')
    user_id = data.get('user_id')
    
    preference = UserPreference.query.get_or_404(preference_id)
    
    if preference.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    preference.preference_score = data.get('preference_score', preference.preference_score)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/preferences/<int:preference_id>', methods=['DELETE'])
def delete_preference(preference_id):
    user_id = request.args.get('user_id', type=int)
    preference = UserPreference.query.get_or_404(preference_id)
    
    if preference.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    db.session.delete(preference)
    db.session.commit()
    
    return jsonify({'success': True})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(port=5002, debug=True)