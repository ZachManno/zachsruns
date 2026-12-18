from flask import Blueprint, request, jsonify
from datetime import datetime, date, time, timedelta
from sqlalchemy import func
import logging
from database import db
from models import User, Run, RunParticipant, Announcement, DropRequest
from middleware import require_admin
from utils.waitlist import (
    is_full,
    waitlist_queue,
    set_status,
    fill_from_waitlist,
    notify_promotions,
    notify_if_now_full,
)
from utils.email import send_account_verified_email, send_account_inactive_email, send_account_active_email, send_run_completed_email, send_run_reminder_email, send_announcement_email, send_spot_opened_email

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/users', methods=['GET'])
@require_admin
def get_all_users():
    """Get all users (for admin verification)"""
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify({
        'users': [user.to_dict() for user in users]
    }), 200

@admin_bp.route('/users/<user_id>/verify', methods=['PUT'])
@require_admin
def verify_user(user_id):
    """Verify or unverify a user"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    is_verified = data.get('is_verified', True)
    
    try:
        user.is_verified = is_verified
        db.session.commit()
        
        # Send verification email if user was just verified
        if is_verified:
            try:
                send_account_verified_email(user)
            except Exception as e:
                # Log error but don't fail verification
                logger.error(f"Failed to send verification email: {str(e)}")
        
        return jsonify({
            'message': f'User {"verified" if is_verified else "unverified"} successfully',
            'user': user.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update user verification'}), 500

@admin_bp.route('/users/<user_id>/active', methods=['PUT'])
@require_admin
def set_user_active(user_id):
    """Mark a user as active or inactive"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json() or {}
    is_active = data.get('is_active', False)

    try:
        was_active = user.is_active
        user.is_active = is_active

        if not is_active:
            # Remove upcoming RSVPs (preserve attendance history on completed/historical runs)
            upcoming_participations = RunParticipant.query.join(Run).filter(
                RunParticipant.user_id == user.id,
                Run.is_completed == False
            ).all()
            affected_runs = {
                p.run_id: p.run for p in upcoming_participations
                if p.status == 'confirmed' and p.run
            }
            for participation in upcoming_participations:
                db.session.delete(participation)
            # Their confirmed spots go to the next players on each waitlist
            promotions = [(run, fill_from_waitlist(run)) for run in affected_runs.values()]
        else:
            promotions = []

        db.session.commit()

        for run, promoted in promotions:
            notify_promotions(run, promoted)

        if was_active and not is_active:
            try:
                send_account_inactive_email(user)
            except Exception as e:
                logger.error(f"Failed to send account inactive email: {str(e)}")
        elif not was_active and is_active:
            try:
                send_account_active_email(user)
            except Exception as e:
                logger.error(f"Failed to send account active email: {str(e)}")

        return jsonify({
            'message': f'User marked {"active" if is_active else "inactive"} successfully',
            'user': user.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to update user active status: {str(e)}")
        return jsonify({'error': 'Failed to update user active status'}), 500

@admin_bp.route('/announcements', methods=['GET'])
def get_announcement():
    """Get current active announcement"""
    announcement = Announcement.query.filter_by(is_active=True).order_by(Announcement.created_at.desc()).first()
    
    if not announcement:
        return jsonify({'announcement': None}), 200
    
    return jsonify({
        'announcement': announcement.to_dict()
    }), 200

@admin_bp.route('/announcements', methods=['POST'])
@require_admin
def create_announcement():
    """Create or update announcement (replaces previous active one)"""
    data = request.get_json()
    
    if not data or not data.get('message'):
        return jsonify({'error': 'Message is required'}), 400
    
    try:
        # Deactivate all previous announcements
        Announcement.query.update({'is_active': False})
        
        # Create new announcement
        new_announcement = Announcement(
            message=data['message'],
            created_by=request.current_user.id,
            is_active=True
        )
        
        db.session.add(new_announcement)
        db.session.commit()
        
        # Send announcement email to all verified users (fire-and-forget)
        try:
            verified_users = User.query.filter_by(is_verified=True, is_active=True).all()
            send_announcement_email(data['message'], verified_users)
        except Exception as e:
            # Log error but don't fail announcement creation
            logger.error(f"Failed to send announcement emails: {str(e)}")
        
        return jsonify({
            'message': 'Announcement created successfully',
            'announcement': new_announcement.to_dict()
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to create announcement'}), 500

@admin_bp.route('/announcements', methods=['DELETE'])
@require_admin
def clear_announcement():
    """Clear/deactivate current active announcement"""
    try:
        # Deactivate all active announcements
        active_announcements = Announcement.query.filter_by(is_active=True).all()
        for announcement in active_announcements:
            announcement.is_active = False
        db.session.commit()
        
        return jsonify({
            'message': 'Announcement cleared successfully'
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to clear announcement'}), 500

@admin_bp.route('/users/<user_id>/badge', methods=['PUT'])
@require_admin
def assign_badge(user_id):
    """Assign badge to user"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    badge = data.get('badge')
    referred_by_id = data.get('referred_by')
    
    # Validate badge value (only regular and plus_one allowed)
    valid_badges = ['regular', 'plus_one', None]
    if badge not in valid_badges:
        return jsonify({'error': f'Invalid badge. Must be one of: {valid_badges}'}), 400
    
    # If assigning plus_one badge, validate referrer
    if badge == 'plus_one':
        if not referred_by_id:
            return jsonify({'error': 'referred_by is required for plus_one badge'}), 400
        
        referrer = User.query.get(referred_by_id)
        if not referrer:
            return jsonify({'error': 'Referrer user not found'}), 404
        
        if referrer.badge != 'regular':
            return jsonify({'error': 'Referrer must be Regular'}), 400
    else:
        # Clear referred_by if not plus_one
        referred_by_id = None
    
    try:
        user.badge = badge
        user.referred_by = referred_by_id
        db.session.commit()
        
        return jsonify({
            'message': f'Badge assigned successfully',
            'user': user.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to assign badge'}), 500

@admin_bp.route('/users/bulk-badge', methods=['POST'])
@require_admin
def bulk_assign_badge():
    """Bulk assign badge to multiple users"""
    data = request.get_json()
    
    if not data or not data.get('badge') or not data.get('user_ids'):
        return jsonify({'error': 'badge and user_ids are required'}), 400
    
    badge = data.get('badge')
    user_ids = data.get('user_ids', [])
    
    # Validate badge value (only regular allowed for bulk assignment)
    valid_badges = ['regular']
    if badge not in valid_badges:
        return jsonify({'error': f'Invalid badge. Must be one of: {valid_badges}. Note: plus_one requires individual assignment with referrer.'}), 400
    
    try:
        updated_count = 0
        for user_id in user_ids:
            user = User.query.get(user_id)
            if user:
                user.badge = badge
                # Clear referred_by for bulk assignment (except plus_one which needs manual assignment)
                if badge != 'plus_one':
                    user.referred_by = None
                updated_count += 1
        
        db.session.commit()
        
        return jsonify({
            'message': f'Badge assigned to {updated_count} users',
            'updated_count': updated_count
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to assign badges'}), 500

@admin_bp.route('/runs', methods=['GET'])
@require_admin
def get_all_runs():
    """Get all runs for management (upcoming + past)"""
    runs = Run.query.order_by(Run.date.desc(), Run.start_time.desc()).all()
    return jsonify({
        'runs': [run.to_dict() for run in runs]
    }), 200

@admin_bp.route('/runs/<run_id>/complete', methods=['POST'])
@require_admin
def complete_run(run_id):
    """Complete a run - mark attendance and finalize"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    if run.is_completed:
        return jsonify({'error': 'Run is already completed'}), 400
    
    data = request.get_json()
    attended_user_ids = data.get('attended_user_ids', [])
    no_show_user_ids = data.get('no_show_user_ids', [])
    extra_attendees = data.get('extra_attendees', [])  # List of user_ids
    guest_attendees = data.get('guest_attendees', [])  # List of guest names (non-users)
    
    try:
        # Update confirmed participants
        confirmed_participants = RunParticipant.query.filter_by(
            run_id=run_id,
            status='confirmed'
        ).all()
        
        for participant in confirmed_participants:
            if participant.user_id in attended_user_ids:
                participant.attended = True
                participant.no_show = False
            elif participant.user_id in no_show_user_ids:
                participant.attended = False
                participant.no_show = True
            else:
                # Default: mark as attended if not specified
                participant.attended = True
                participant.no_show = False
        
        # Add extra attendees who didn't RSVP
        for user_id in extra_attendees:
            # Check if user already has a participation record
            existing = RunParticipant.query.filter_by(
                run_id=run_id,
                user_id=user_id
            ).first()
            
            if not existing:
                # Create new participant record for extra attendee
                extra_participant = RunParticipant(
                    run_id=run_id,
                    user_id=user_id,
                    status='confirmed',  # Treat as confirmed for stats
                    attended=True,
                    no_show=False
                )
                db.session.add(extra_participant)
        
        # Store guest attendees (non-users) as JSON
        import json
        if guest_attendees:
            run.guest_attendees = json.dumps(guest_attendees)
        else:
            run.guest_attendees = None
        
        # Calculate total attendees (attended users + extra attendees + guests)
        total_attended = len(attended_user_ids) + len(extra_attendees) + len(guest_attendees)
        
        # Don't overwrite capacity - keep the original capacity for display
        # The attended count will be shown separately in the frontend
        
        # Calculate and update final cost per person if variable cost
        if run.is_variable_cost and run.total_cost:
            # Calculate cost per person based on actual attendees
            final_cost_per_person = float(run.total_cost) / total_attended if total_attended > 0 else 0
            run.cost = final_cost_per_person
        elif not run.is_variable_cost and run.cost:
            # For fixed cost, cost per person stays the same
            pass
        
        # Mark run as completed
        run.is_completed = True
        run.completed_at = datetime.utcnow()
        run.completed_by = request.current_user.id

        # Pending late drops are discarded. Completing a run does not open a spot.
        for drop in DropRequest.query.filter_by(run_id=run_id, status='pending').all():
            drop.resolve('cancelled', request.current_user.id)
        
        db.session.commit()
        
        # Recalculate stats for all affected users
        # Import utils.py directly (not utils package) by using importlib
        import importlib.util
        import os
        # Get backend directory - works in both local and Vercel
        backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        utils_file_path = os.path.join(backend_dir, 'utils.py')
        if os.path.exists(utils_file_path):
            spec = importlib.util.spec_from_file_location("utils_stats", utils_file_path)
            utils_stats = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(utils_stats)
            all_affected_users = set(attended_user_ids + no_show_user_ids + extra_attendees)
            for user_id in all_affected_users:
                utils_stats.recalculate_user_stats(user_id)
        
        # Badges this run unlocked (public runs only): compare with the run left out
        unlocked_by_user = {}
        if not run.private_group_id:
            try:
                from utils.achievements import compute_achievements, newly_earned, clear_cache
                clear_cache()
                ids = attended_user_ids + extra_attendees
                before = compute_achievements(ids, exclude_run_id=run.id)
                after = compute_achievements(ids)
                for uid, achieved in after.items():
                    unlocked = newly_earned(before.get(uid), achieved)
                    if unlocked:
                        unlocked_by_user[uid] = unlocked
            except Exception as e:
                logger.error(f"Failed to work out unlocked badges: {str(e)}")

        # Send completion email to all attendees
        try:
            # Ensure location relationship is loaded
            db.session.refresh(run)
            attended_users = User.query.filter(User.id.in_(attended_user_ids + extra_attendees)).all()
            send_run_completed_email(run, attended_users, unlocked_by_user=unlocked_by_user)
        except Exception as e:
            # Log error but don't fail completion
            logger.error(f"Failed to send completion emails: {str(e)}")
        
        return jsonify({
            'message': 'Run completed successfully',
            'run': run.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to complete run: {str(e)}'}), 500

@admin_bp.route('/runs/<run_id>/remind', methods=['POST'])
@require_admin
def remind_run(run_id):
    """Send reminder email to confirmed and interested users"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    if run.is_completed:
        return jsonify({'error': 'Cannot send reminders for completed runs'}), 400
    
    data = request.get_json()
    reminder_message = data.get('reminder_message', '').strip()
    
    # Validate reminder message
    if not reminder_message:
        return jsonify({'error': 'reminder_message is required'}), 400
    
    if len(reminder_message) > 100:
        return jsonify({'error': 'reminder_message must be 100 characters or less'}), 400
    
    try:
        # Get confirmed, interested and waitlisted participants
        participants = RunParticipant.query.filter(
            RunParticipant.run_id == run_id,
            RunParticipant.status.in_(['confirmed', 'interested', 'waitlist'])
        ).all()
        
        recipients = [p.user for p in participants if p.user]
        
        # Send reminder emails (fire-and-forget)
        try:
            # Ensure location relationship is loaded
            db.session.refresh(run)
            send_run_reminder_email(run, recipients, reminder_message)
        except Exception as e:
            # Log error but don't fail the API call
            logger.error(f"Failed to send reminder emails: {str(e)}")
        
        return jsonify({
            'message': f'Reminder sent to {len(recipients)} users',
            'recipient_count': len(recipients)
        }), 200
    except Exception as e:
        return jsonify({'error': f'Failed to send reminders: {str(e)}'}), 500

@admin_bp.route('/runs/<run_id>/rsvps', methods=['GET'])
@require_admin
def get_run_rsvps(run_id):
    """Get all RSVPs for a run plus list of verified users without RSVP"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    # Get all current participants for this run
    participants = RunParticipant.query.filter_by(run_id=run_id).all()
    participant_user_ids = {p.user_id for p in participants}
    
    # Build participants by status
    confirmed = []
    interested = []
    out = []
    waitlist = []
    
    for p in participants:
        user = p.user
        if not user:
            continue
        user_data = {
            'id': user.id,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'badge': user.badge,
            'status': p.status
        }
        if p.status == 'confirmed':
            confirmed.append(user_data)
        elif p.status == 'interested':
            interested.append(user_data)
        elif p.status == 'out':
            out.append(user_data)

    for position, p in enumerate(waitlist_queue(run), start=1):
        if not p.user:
            continue
        waitlist.append({
            'id': p.user.id,
            'username': p.user.username,
            'first_name': p.user.first_name,
            'last_name': p.user.last_name,
            'badge': p.user.badge,
            'status': 'waitlist',
            'position': position,
        })
    
    # Get all verified active users who don't have an RSVP for this run
    available_users = User.query.filter(
        User.is_verified == True,
        User.is_active == True,
        ~User.id.in_(participant_user_ids) if participant_user_ids else True
    ).order_by(User.first_name, User.last_name, User.username).all()
    
    available = [{
        'id': u.id,
        'username': u.username,
        'first_name': u.first_name,
        'last_name': u.last_name,
        'badge': u.badge
    } for u in available_users]
    
    return jsonify({
        'run_id': run_id,
        'participants': {
            'confirmed': confirmed,
            'interested': interested,
            'out': out,
            'waitlist': waitlist
        },
        'available_users': available,
        'capacity': run.capacity
    }), 200


@admin_bp.route('/runs/<run_id>/rsvp/<user_id>', methods=['PUT'])
@require_admin
def admin_set_rsvp(run_id, user_id):
    """Set a user's RSVP status (admin only)"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    if run.is_completed:
        return jsonify({'error': 'Cannot change RSVP for completed run'}), 400
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    if not user.is_verified:
        return jsonify({'error': 'User must be verified to RSVP'}), 400

    if not user.is_active:
        return jsonify({'error': 'User is inactive and cannot RSVP'}), 400
    
    data = request.get_json()
    status = data.get('status')  # 'confirmed', 'interested', 'out', 'waitlist', or null to remove
    
    # Validate status
    if status is not None and status not in ['confirmed', 'interested', 'out', 'waitlist']:
        return jsonify({'error': 'Status must be confirmed, interested, out, waitlist, or null'}), 400
    
    try:
        # Find existing participant record
        participant = RunParticipant.query.filter_by(
            run_id=run_id,
            user_id=user_id
        ).first()
        
        was_confirmed = participant is not None and participant.status == 'confirmed'

        if status is None:
            # Remove RSVP entirely
            if participant:
                db.session.delete(participant)
            for drop in DropRequest.query.filter_by(run_id=run_id, user_id=user_id, status='pending').all():
                drop.resolve('cancelled', request.current_user.id)
            promoted = fill_from_waitlist(run) if was_confirmed else []
            db.session.commit()
            db.session.refresh(run)
            notify_promotions(run, promoted)
            return jsonify({
                'message': 'RSVP removed successfully',
                'run': run.to_dict()
            }), 200
        
        # Check capacity if trying to confirm
        if status == 'confirmed' and run.capacity:
            current_confirmed_count = RunParticipant.query.filter_by(
                run_id=run_id,
                status='confirmed'
            ).count()
            
            # If user is not already confirmed, check if there's space
            if not participant or participant.status != 'confirmed':
                if current_confirmed_count >= run.capacity:
                    return jsonify({'error': 'Run is at capacity'}), 400
        
        if status == 'waitlist' and was_confirmed:
            return jsonify({'error': 'Move a confirmed player to Interested or Out first'}), 400
        if status == 'waitlist' and not is_full(run):
            return jsonify({'error': 'The run has open spots. Confirm them instead.'}), 400

        was_full = is_full(run)
        if participant:
            set_status(participant, status)
        else:
            participant = RunParticipant(
                run_id=run_id,
                user_id=user_id,
                status=status,
                waitlisted_at=datetime.utcnow() if status == 'waitlist' else None,
            )
            db.session.add(participant)

        for drop in DropRequest.query.filter_by(run_id=run_id, user_id=user_id, status='pending').all():
            drop.resolve('cancelled', request.current_user.id)

        promoted = fill_from_waitlist(run) if was_confirmed and status != 'confirmed' else []
        db.session.commit()

        db.session.refresh(run)
        notify_promotions(run, promoted)
        notify_if_now_full(run, was_full)
        
        return jsonify({
            'message': 'RSVP updated successfully',
            'run': run.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to update RSVP: {str(e)}")
        return jsonify({'error': 'Failed to update RSVP'}), 500


@admin_bp.route('/runs/<run_id>/waitlist/<user_id>/move', methods=['POST'])
@require_admin
def move_waitlist(run_id, user_id):
    """Move a waitlisted player one place up or down the line."""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    if run.is_completed:
        return jsonify({'error': 'Cannot change RSVP for completed run'}), 400

    direction = (request.get_json() or {}).get('direction')
    if direction not in ('up', 'down'):
        return jsonify({'error': "Direction must be 'up' or 'down'"}), 400

    queue = waitlist_queue(run)
    index = next((i for i, p in enumerate(queue) if p.user_id == user_id), None)
    if index is None:
        return jsonify({'error': 'User is not on the waitlist'}), 404

    other_index = index - 1 if direction == 'up' else index + 1
    if other_index < 0 or other_index >= len(queue):
        return jsonify({'message': 'Already at that end of the waitlist'}), 200

    try:
        # Give every entry a distinct time, then swap the two neighbours
        times = [p.waitlisted_at or p.updated_at or datetime.utcnow() for p in queue]
        for i in range(1, len(times)):
            if times[i] <= times[i - 1]:
                times[i] = times[i - 1] + timedelta(microseconds=1)
        times[index], times[other_index] = times[other_index], times[index]
        for p, t in zip(queue, times):
            p.waitlisted_at = t
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to reorder waitlist: {str(e)}")
        return jsonify({'error': 'Failed to reorder waitlist'}), 500

    return jsonify({'message': 'Waitlist updated'}), 200


@admin_bp.route('/drop-requests', methods=['GET'])
@require_admin
def list_drop_requests():
    """Pending late drops for runs that are still open."""
    drops = (
        DropRequest.query
        .join(Run)
        .filter(DropRequest.status == 'pending', Run.is_completed == False)
        .order_by(DropRequest.requested_at.asc())
        .all()
    )
    return jsonify({
        'drop_requests': [drop.to_dict() for drop in drops]
    }), 200


@admin_bp.route('/drop-requests/<request_id>/approve', methods=['POST'])
@require_admin
def approve_drop_request(request_id):
    """Approve a late drop, free the spot, and email the remaining group."""
    drop = DropRequest.query.get(request_id)
    if not drop:
        return jsonify({'error': 'Drop request not found'}), 404

    if drop.status != 'pending':
        return jsonify({'error': 'Drop request is no longer pending'}), 400

    run = drop.run
    if not run or run.is_completed:
        drop.resolve('cancelled', request.current_user.id)
        db.session.commit()
        return jsonify({'error': 'Run is no longer open for RSVP changes'}), 400

    participant = RunParticipant.query.filter_by(
        run_id=drop.run_id,
        user_id=drop.user_id
    ).first()
    if not participant or participant.status != 'confirmed':
        drop.resolve('cancelled', request.current_user.id)
        db.session.commit()
        return jsonify({'error': 'User is no longer confirmed'}), 400

    if drop.requested_status not in ('interested', 'out'):
        return jsonify({'error': 'Invalid drop request'}), 400

    requester = User.query.get(drop.user_id)
    requested_status = drop.requested_status

    try:
        set_status(participant, requested_status)
        drop.resolve('approved', request.current_user.id)
        promoted = fill_from_waitlist(run)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to approve drop request: {str(e)}")
        return jsonify({'error': 'Failed to approve drop request'}), 500

    db.session.refresh(run)
    if promoted:
        # The spot went straight to the waitlist, so there is no open spot to announce
        notify_promotions(run, promoted)
        return jsonify({'message': 'Drop request approved'}), 200

    try:
        participants = RunParticipant.query.filter(
            RunParticipant.run_id == run.id,
            RunParticipant.status.in_(['confirmed', 'interested']),
            RunParticipant.user_id != requester.id,
        ).all()
        recipients = [p.user for p in participants if p.user]
        send_spot_opened_email(run, recipients, requester)
    except Exception as e:
        logger.error(f"Failed to send spot opened emails: {str(e)}")

    return jsonify({'message': 'Drop request approved'}), 200


@admin_bp.route('/drop-requests/<request_id>/deny', methods=['POST'])
@require_admin
def deny_drop_request(request_id):
    """Deny a late drop. The player stays confirmed and can request again."""
    drop = DropRequest.query.get(request_id)
    if not drop:
        return jsonify({'error': 'Drop request not found'}), 404

    if drop.status != 'pending':
        return jsonify({'error': 'Drop request is no longer pending'}), 400

    try:
        drop.resolve('denied', request.current_user.id)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to deny drop request: {str(e)}")
        return jsonify({'error': 'Failed to deny drop request'}), 500

    return jsonify({'message': 'Drop request denied'}), 200


@admin_bp.route('/runs/import', methods=['POST'])
@require_admin
def import_runs():
    """Import historical runs from JSON"""
    data = request.get_json()
    
    if not data or not data.get('runs'):
        return jsonify({'error': 'Runs data is required'}), 400
    
    imported_count = 0
    errors = []
    
    try:
        for run_data in data['runs']:
            try:
                # Parse date and times
                run_date = datetime.strptime(run_data['date'], '%Y-%m-%d').date()
                start_time = datetime.strptime(run_data['start_time'], '%H:%M').time()
                end_time = datetime.strptime(run_data['end_time'], '%H:%M').time()
                
                # Get location_id - either provided directly or match by name/address
                location_id = run_data.get('location_id')
                if not location_id:
                    # Try to match by location name or address
                    from models import Location
                    location_name = run_data.get('location', '')
                    location_address = run_data.get('address', '')
                    
                    # Try to find matching location
                    location = None
                    if location_name:
                        location = Location.query.filter_by(name=location_name).first()
                    if not location and location_address:
                        location = Location.query.filter_by(address=location_address).first()
                    
                    if location:
                        location_id = location.id
                    else:
                        # Default to first location if no match found
                        first_location = Location.query.first()
                        if first_location:
                            location_id = first_location.id
                        else:
                            errors.append(f"Run '{run_data['title']}': No locations available")
                            continue
                
                # Create run - historical runs are automatically completed
                new_run = Run(
                    title=run_data['title'],
                    date=run_date,
                    start_time=start_time,
                    end_time=end_time,
                    location_id=location_id,
                    description=run_data.get('description'),
                    capacity=run_data.get('capacity'),
                    cost=run_data.get('cost'),
                    created_by=request.current_user.id,
                    is_historical=True,
                    is_completed=True,
                    completed_at=datetime.combine(run_date, datetime.min.time()),
                    completed_by=request.current_user.id
                )
                
                db.session.add(new_run)
                db.session.flush()  # Get the run ID
                
                # Add participants if provided
                if 'participants' in run_data:
                    participants_data = run_data['participants']
                    
                    # Process confirmed participants - mark as attended for historical runs
                    for username in participants_data.get('confirmed', []):
                        user = User.query.filter(func.lower(User.username) == func.lower(username)).first()
                        if user:
                            participant = RunParticipant(
                                run_id=new_run.id,
                                user_id=user.id,
                                status='confirmed',
                                attended=True,
                                no_show=False
                            )
                            db.session.add(participant)
                    
                    # Process interested participants - not attended for historical runs
                    for username in participants_data.get('interested', []):
                        user = User.query.filter(func.lower(User.username) == func.lower(username)).first()
                        if user:
                            participant = RunParticipant(
                                run_id=new_run.id,
                                user_id=user.id,
                                status='interested',
                                attended=False,
                                no_show=False
                            )
                            db.session.add(participant)
                    
                    # Process out participants - not attended for historical runs
                    for username in participants_data.get('out', []):
                        user = User.query.filter(func.lower(User.username) == func.lower(username)).first()
                        if user:
                            participant = RunParticipant(
                                run_id=new_run.id,
                                user_id=user.id,
                                status='out',
                                attended=False,
                                no_show=False
                            )
                            db.session.add(participant)
                
                imported_count += 1
            except Exception as e:
                errors.append(f"Error importing run '{run_data.get('title', 'Unknown')}': {str(e)}")
                continue
        
        db.session.commit()
        
        # Recalculate stats for all users who participated in imported runs
        # Import utils.py directly (not utils package) by using importlib
        import importlib.util
        import os
        # Get backend directory - works in both local and Vercel
        backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        utils_file_path = os.path.join(backend_dir, 'utils.py')
        if os.path.exists(utils_file_path):
            spec = importlib.util.spec_from_file_location("utils_stats", utils_file_path)
            utils_stats = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(utils_stats)
            utils_stats.recalculate_all_user_stats()
        
        return jsonify({
            'message': f'Successfully imported {imported_count} runs',
            'imported_count': imported_count,
            'errors': errors
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to import runs: {str(e)}'}), 500

