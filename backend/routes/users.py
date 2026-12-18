from flask import Blueprint, request, jsonify
from datetime import datetime
from database import db
from models import User, Run, RunParticipant
from middleware import require_auth
from utils.run_access import user_can_view_runs
from utils.drop_requests import serialize_run_for_viewer
from utils.app_time import local_today

users_bp = Blueprint('users', __name__)

@users_bp.route('/me', methods=['GET'])
@require_auth
def get_current_user_profile():
    """Get current user profile"""
    return jsonify({
        'user': request.current_user.to_dict()
    }), 200

@users_bp.route('/me', methods=['PUT'])
@require_auth
def update_user_profile():
    """Update current user profile"""
    data = request.get_json()
    user = request.current_user
    
    try:
        if 'email' in data:
            # Check if email is already taken by another user
            existing_user = User.query.filter(
                User.email == data['email'].strip().lower(),
                User.id != user.id
            ).first()
            if existing_user:
                return jsonify({'error': 'Email already in use'}), 400
            user.email = data['email'].strip().lower()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': user.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update profile'}), 500

@users_bp.route('/me/runs', methods=['GET'])
@require_auth
def get_user_runs():
    """Get user's runs (signed up + history) - confirmed, interested or waitlisted, not out"""
    user = request.current_user

    if not user_can_view_runs(user):
        return jsonify({'upcoming': [], 'history': []}), 200

    # Get only runs where user is confirmed, interested or waitlisted (exclude 'out')
    participations = RunParticipant.query.filter(
        RunParticipant.user_id == user.id,
        RunParticipant.status.in_(['confirmed', 'interested', 'waitlist'])
    ).all()
    run_ids = [p.run_id for p in participations]
    
    runs = Run.query.filter(Run.id.in_(run_ids)).all()
    
    # Separate into upcoming and history (completed runs go to history)
    today = local_today()
    upcoming = []
    history = []
    
    for run in runs:
        participation = next((p for p in participations if p.run_id == run.id), None)
        run_dict = serialize_run_for_viewer(run, user)
        
        # Completed runs: only include in history if the user actually attended.
        # This prevents stale RSVPs (e.g. on runs that were later opened to the
        # public, or runs the user RSVP'd to but never showed up for) from
        # polluting the profile history.
        if run.is_completed:
            if participation and participation.attended:
                history.append(run_dict)
        elif run.date >= today:
            upcoming.append(run_dict)
        else:
            # Past runs (not completed) go to history
            history.append(run_dict)
    
    # Sort upcoming runs by ascending date (nearest first), then by start_time
    upcoming.sort(key=lambda x: (x['date'], x['start_time']), reverse=False)
    # Sort history by descending date (most recent first), then by start_time
    history.sort(key=lambda x: (x['date'], x['start_time']), reverse=True)
    
    return jsonify({
        'upcoming': upcoming,
        'history': history
    }), 200

@users_bp.route('/<user_id>/profile', methods=['GET'])
def get_user_profile(user_id):
    """Get public profile for any user (read-only)"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    # Return public profile (excludes no_shows_count by default)
    from utils.achievements import compute_achievements
    achievements = compute_achievements([user.id]).get(user.id)
    return jsonify({
        'user': user.to_dict(include_no_shows=False, include_year_stats=True, achievements=achievements)
    }), 200

@users_bp.route('/<user_id>/attendance', methods=['GET'])
def get_user_attendance(user_id):
    """Dates of public completed runs a user attended, for the profile calendar.

    Same rules as the profile run stats: public runs only, completed, attended.
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    rows = db.session.query(Run.date, Run.title).join(RunParticipant).filter(
        Run.is_completed == True,
        Run.private_group_id.is_(None),
        RunParticipant.user_id == user.id,
        RunParticipant.attended == True
    ).order_by(Run.date, Run.start_time).all()

    by_date = {}
    for run_date, title in rows:
        by_date.setdefault(run_date.isoformat(), []).append(title)

    return jsonify({
        'current_year': local_today().year,
        'days': [{'date': d, 'count': len(t), 'titles': t} for d, t in by_date.items()]
    }), 200

@users_bp.route('/community', methods=['GET'])
@require_auth
def get_community():
    """Get all users for community page, grouped by badge"""
    # Get all users - stats are already in to_dict()
    users = User.query.all()
    from utils.achievements import compute_achievements
    achievements = compute_achievements([u.id for u in users])
    
    # Convert to dict with run_count (using runs_attended_count)
    user_data = []
    for user in users:
        user_dict = user.to_dict(include_year_stats=True, achievements=achievements.get(user.id))
        user_dict['run_count'] = user_dict['runs_attended_count']
        user_data.append(user_dict)
    
    # Group by badge (only regular and plus_one now)
    grouped = {
        'regular': [],
        'plus_one': [],
        'none': [],
        'unverified': []
    }
    
    for user in user_data:
        if not user['is_verified']:
            grouped['unverified'].append(user)
        elif user['badge']:
            # Convert old badges to regular
            if user['badge'] in ['vip', 'rookie']:
                user['badge'] = 'regular'
            if user['badge'] in grouped:
                grouped[user['badge']].append(user)
            else:
                grouped['none'].append(user)
        else:
            grouped['none'].append(user)
    
    # Sort each group by name
    for key in grouped:
        grouped[key].sort(key=lambda x: (x.get('first_name') or x.get('username', '')).lower())
    
    return jsonify({
        'users': grouped
    }), 200

