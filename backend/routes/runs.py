from flask import Blueprint, request, jsonify
from datetime import datetime, date, time
import logging
from database import db
from models import Run, RunParticipant, Location, User, PrivateGroup, PrivateGroupMember, DropRequest
from middleware import require_auth, require_admin, verify_token
from utils.email import (
    send_run_created_email,
    send_run_modified_email,
    send_run_cancelled_email,
    send_drop_request_email,
)
from utils.run_access import get_optional_user_from_request, user_can_view_runs
from utils.drop_requests import serialize_run_for_viewer
from utils.app_time import local_today
from utils.waitlist import (
    is_full,
    waitlist_queue,
    set_status,
    fill_from_waitlist,
    notify_promotions,
    notify_if_now_full,
)

logger = logging.getLogger(__name__)

runs_bp = Blueprint('runs', __name__)

@runs_bp.route('/locations', methods=['GET'])
def get_locations():
    """Get all locations"""
    locations = Location.query.order_by(Location.name).all()
    return jsonify([location.to_dict() for location in locations]), 200

@runs_bp.route('', methods=['GET'])
def get_runs():
    """Get all runs, separated into upcoming and past"""
    current_user = get_optional_user_from_request(request, verify_token)

    if not user_can_view_runs(current_user):
        return jsonify({'upcoming': [], 'past': []}), 200

    today = local_today()
    runs = Run.query.filter(Run.private_group_id.is_(None)).all()
    
    upcoming = []
    past = []
    
    for run in runs:
        run_dict = serialize_run_for_viewer(run, current_user)
        
        if run.is_completed or run.date < today:
            past.append(run_dict)
        else:
            upcoming.append(run_dict)
    
    # Sort upcoming runs by ascending date (soonest first), then by start_time ascending
    upcoming.sort(key=lambda x: (x['date'], x['start_time']), reverse=False)
    # Sort past runs by descending date (most recent first), then by start_time descending
    past.sort(key=lambda x: (x['date'], x['start_time']), reverse=True)
    
    return jsonify({
        'upcoming': upcoming,
        'past': past
    }), 200

@runs_bp.route('/<run_id>', methods=['GET'])
def get_run(run_id):
    """Get single run by ID"""
    current_user = get_optional_user_from_request(request, verify_token)
    if not user_can_view_runs(current_user):
        return jsonify({'error': 'Run not found'}), 404

    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    # Guard private runs: only group members or admins can view
    if run.private_group_id:
        if not current_user:
            return jsonify({'error': 'Run not found'}), 404
        if not current_user.is_admin:
            is_member = PrivateGroupMember.query.filter_by(
                group_id=run.private_group_id, user_id=current_user.id
            ).first()
            if not is_member:
                return jsonify({'error': 'Run not found'}), 404
    
    return jsonify({
        'run': serialize_run_for_viewer(run, current_user)
    }), 200

@runs_bp.route('/<run_id>/calendar.ics', methods=['GET'])
def get_run_calendar(run_id):
    """Calendar file for a run, linked from the new-run email (Apple Calendar).

    No login: it's opened straight from an email. The run id is an unguessable
    UUID and the file holds only title, time, place and description.
    """
    from flask import Response
    from utils.calendar_links import run_ics
    from utils.email import FRONTEND_URL

    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404

    return Response(
        run_ics(run, FRONTEND_URL),
        mimetype='text/calendar',
        headers={
            'Content-Disposition': 'inline; filename="zachs-run.ics"',
            'Cache-Control': 'no-cache',
        },
    )


@runs_bp.route('', methods=['POST'])
@require_admin
def create_run():
    """Create new run (admin only)"""
    data = request.get_json()
    
    # Validate required fields
    required_fields = ['title', 'date', 'start_time', 'end_time', 'location_id']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    
    # Validate location_id exists
    location = Location.query.get(data['location_id'])
    if not location:
        return jsonify({'error': 'Invalid location_id'}), 400
    
    try:
        # Parse date and times
        run_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        start_time = datetime.strptime(data['start_time'], '%H:%M').time()
        end_time = datetime.strptime(data['end_time'], '%H:%M').time()
        
        # Validate private_group_id if provided
        private_group_id = data.get('private_group_id')
        if private_group_id:
            group = PrivateGroup.query.get(private_group_id)
            if not group:
                return jsonify({'error': 'Invalid private group'}), 400
        
        new_run = Run(
            title=data['title'],
            date=run_date,
            start_time=start_time,
            end_time=end_time,
            location_id=data['location_id'],
            description=data.get('description'),
            capacity=data.get('capacity'),
            cost=data.get('cost') if not data.get('is_variable_cost') else None,
            is_variable_cost=data.get('is_variable_cost', False),
            total_cost=data.get('total_cost') if data.get('is_variable_cost') else None,
            created_by=request.current_user.id,
            is_historical=False,
            private_group_id=private_group_id
        )
        
        db.session.add(new_run)
        db.session.commit()
        
        # Refresh the object to ensure relationships are loaded
        db.session.refresh(new_run)
        
        # Send email: group members for private runs, all verified users for public
        try:
            if new_run.private_group_id:
                members = PrivateGroupMember.query.filter_by(group_id=new_run.private_group_id).all()
                recipients = [m.user for m in members if m.user and m.user.is_verified and m.user.is_active]
            else:
                recipients = User.query.filter_by(is_verified=True, is_active=True).all()
            send_run_created_email(new_run, recipients)
        except Exception as e:
            logger.error(f"Failed to send run created emails: {str(e)}")
        
        return jsonify({
            'message': 'Run created successfully',
            'run': new_run.to_dict()
        }), 201
    except ValueError as e:
        return jsonify({'error': f'Invalid date or time format: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        # Log the actual error for debugging
        import traceback
        print(f"Error creating run: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': f'Failed to create run: {str(e)}'}), 500

@runs_bp.route('/<run_id>', methods=['PUT'])
@require_admin
def update_run(run_id):
    """Update run (admin only)"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    if run.is_completed:
        return jsonify({'error': 'Cannot edit completed run'}), 400
    
    data = request.get_json()
    
    # Track changes for email notification
    changes = {}
    old_location_name = run.location_entity.name if run.location_entity else None
    old_private_group_id = run.private_group_id
    old_private_group_name = run.private_group.name if run.private_group else 'Public'
    
    try:
        if 'title' in data and data['title'] != run.title:
            changes['title'] = {'old': run.title, 'new': data['title']}
            run.title = data['title']
        if 'date' in data:
            new_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
            if new_date != run.date:
                changes['date'] = {'old': run.date, 'new': new_date}
                run.date = new_date
        if 'start_time' in data:
            new_start_time = datetime.strptime(data['start_time'], '%H:%M').time()
            if new_start_time != run.start_time:
                changes['start_time'] = {'old': run.start_time, 'new': new_start_time}
                run.start_time = new_start_time
        if 'end_time' in data:
            new_end_time = datetime.strptime(data['end_time'], '%H:%M').time()
            if new_end_time != run.end_time:
                changes['end_time'] = {'old': run.end_time, 'new': new_end_time}
                run.end_time = new_end_time
        if 'location_id' in data:
            # Validate location_id exists
            location = Location.query.get(data['location_id'])
            if not location:
                return jsonify({'error': 'Invalid location_id'}), 400
            if location.id != run.location_id:
                changes['location'] = {'old': old_location_name, 'new': location.name}
                run.location_id = location.id
        if 'description' in data and data['description'] != run.description:
            changes['description'] = {'old': run.description, 'new': data['description']}
            run.description = data['description']
        if 'capacity' in data:
            new_capacity = data['capacity']
            if new_capacity != run.capacity:
                changes['capacity'] = {'old': run.capacity, 'new': new_capacity}
                run.capacity = new_capacity
        if 'private_group_id' in data:
            new_group_id = data['private_group_id'] or None
            if new_group_id and not PrivateGroup.query.get(new_group_id):
                return jsonify({'error': 'Invalid private group'}), 400
            new_group_name = 'Public'
            if new_group_id:
                new_group = PrivateGroup.query.get(new_group_id)
                new_group_name = new_group.name if new_group else 'Public'
            if new_group_id != run.private_group_id:
                changes['visibility'] = {'old': old_private_group_name, 'new': new_group_name}
            run.private_group_id = new_group_id
        if 'is_variable_cost' in data:
            run.is_variable_cost = data['is_variable_cost']
        if 'total_cost' in data:
            run.total_cost = data['total_cost']
        if 'cost' in data:
            # Only set fixed cost if not variable cost
            if not run.is_variable_cost:
                run.cost = data['cost']
            else:
                run.cost = None
        
        promoted = fill_from_waitlist(run) if 'capacity' in changes else []
        db.session.commit()

        if promoted:
            db.session.refresh(run)
            notify_promotions(run, promoted)
        
        # Send modification email if any changes detected (fire-and-forget)
        if changes:
            try:
                # Ensure location relationship is loaded
                db.session.refresh(run)
                # Get confirmed and interested participants
                participants = RunParticipant.query.filter(
                    RunParticipant.run_id == run_id,
                    RunParticipant.status.in_(['confirmed', 'interested', 'waitlist'])
                ).all()
                recipients = [p.user for p in participants if p.user]
                send_run_modified_email(run, recipients, changes)

                # If a private run is opened to the public, notify verified users
                # who were not already participants on the run.
                if old_private_group_id and not run.private_group_id:
                    participant_ids = {p.user_id for p in participants}
                    public_recipients = User.query.filter_by(is_verified=True, is_active=True).all()
                    new_public_recipients = [
                        user for user in public_recipients
                        if user.id not in participant_ids
                    ]
                    if new_public_recipients:
                        send_run_created_email(run, new_public_recipients)
            except Exception as e:
                # Log error but don't fail update
                logger.error(f"Failed to send run modified emails: {str(e)}")
        
        return jsonify({
            'message': 'Run updated successfully',
            'run': run.to_dict()
        }), 200
    except ValueError as e:
        return jsonify({'error': f'Invalid date or time format: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update run'}), 500

@runs_bp.route('/<run_id>', methods=['DELETE'])
@require_admin
def delete_run(run_id):
    """Delete run (admin only)"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    if run.is_completed:
        return jsonify({'error': 'Cannot delete completed run'}), 400
    
    try:
        # Get confirmed and interested participants before deleting
        participants = RunParticipant.query.filter(
            RunParticipant.run_id == run_id,
            RunParticipant.status.in_(['confirmed', 'interested', 'waitlist'])
        ).all()
        recipients = [p.user for p in participants if p.user]
        
        # Ensure location relationship is loaded before deleting
        db.session.refresh(run)
        
        # Store run data for email (since we'll delete it)
        run_data = {
            'title': run.title,
            'date': run.date,
            'start_time': run.start_time,
            'end_time': run.end_time,
            'location_entity': run.location_entity
        }
        
        db.session.delete(run)
        db.session.commit()
        
        # Send cancellation email (fire-and-forget)
        try:
            # Create a simple object for email (since run is deleted)
            class RunData:
                def __init__(self, data):
                    self.title = data['title']
                    self.date = data['date']
                    self.start_time = data['start_time']
                    self.end_time = data['end_time']
                    self.location_entity = data['location_entity']
            
            run_data_obj = RunData(run_data)
            send_run_cancelled_email(run_data_obj, recipients)
        except Exception as e:
            # Log error but don't fail deletion
            logger.error(f"Failed to send run cancelled emails: {str(e)}")
        
        return jsonify({'message': 'Run deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete run'}), 500

@runs_bp.route('/<run_id>/rsvp', methods=['POST'])
@require_auth
def update_rsvp(run_id):
    """Update user's RSVP status for a run"""
    run = Run.query.get(run_id)
    if not run:
        return jsonify({'error': 'Run not found'}), 404
    
    if run.is_completed:
        return jsonify({'error': 'Cannot change RSVP for completed run'}), 400
    
    # Check if user is verified
    if not request.current_user.is_verified:
        return jsonify({'error': 'Account must be verified to RSVP for runs'}), 403

    # Check if user is active
    if not request.current_user.is_active:
        return jsonify({'error': 'Account is inactive - contact an admin'}), 403
    
    # For private runs, check group membership
    if run.private_group_id and not request.current_user.is_admin:
        is_member = PrivateGroupMember.query.filter_by(
            group_id=run.private_group_id, user_id=request.current_user.id
        ).first()
        if not is_member:
            return jsonify({'error': 'Run not found'}), 404
    
    data = request.get_json()
    status = data.get('status')
    
    if status not in ['confirmed', 'interested', 'out', 'waitlist']:
        return jsonify({'error': 'Status must be confirmed, interested, out, or waitlist'}), 400

    if status == 'waitlist':
        existing = RunParticipant.query.filter_by(
            run_id=run_id,
            user_id=request.current_user.id
        ).first()
        if existing and existing.status == 'confirmed':
            return jsonify({'error': "You're already confirmed for this run"}), 400
        if existing and existing.status == 'waitlist':
            # Already in line: keep their place
            return jsonify({
                'message': 'Already on the waitlist',
                'run': serialize_run_for_viewer(run, request.current_user)
            }), 200
        if not is_full(run):
            return jsonify({'error': 'This run still has open spots. Confirm instead.'}), 400
    
    # Check capacity if trying to confirm
    if status == 'confirmed' and run.capacity:
        # Count current confirmed participants
        current_confirmed_count = RunParticipant.query.filter_by(
            run_id=run_id,
            status='confirmed'
        ).count()
        
        # Check if user is already confirmed (they should be able to stay confirmed)
        existing_participant = RunParticipant.query.filter_by(
            run_id=run_id,
            user_id=request.current_user.id
        ).first()
        
        # If user is not already confirmed, check if there's space
        if not existing_participant or existing_participant.status != 'confirmed':
            if current_confirmed_count >= run.capacity:
                return jsonify({'error': 'Run is at capacity'}), 400
            if waitlist_queue(run):
                return jsonify({'error': 'Players are on the waitlist for this run'}), 400
    
    try:
        participant = RunParticipant.query.filter_by(
            run_id=run_id,
            user_id=request.current_user.id
        ).first()

        leaving_confirmed = (
            participant is not None
            and participant.status == 'confirmed'
            and status in ('interested', 'out')
        )
        if leaving_confirmed and run.is_late_drop_window() and not request.current_user.is_admin:
            if not data.get('confirm_late_drop'):
                return jsonify({
                    'error': 'Late drop requires admin verification',
                    'code': 'late_drop_confirmation_required',
                }), 409

            drop = DropRequest.query.filter_by(
                run_id=run_id,
                user_id=request.current_user.id,
                status='pending'
            ).first()
            status_changed = False
            if drop:
                # Asking for a different status replaces the pending request
                if drop.requested_status != status:
                    drop.resolve('cancelled', request.current_user.id)
                    drop = None
            if not drop:
                drop = DropRequest(
                    run_id=run_id,
                    user_id=request.current_user.id,
                    requested_status=status,
                )
                db.session.add(drop)
                status_changed = True

            db.session.commit()

            if status_changed:
                try:
                    admins = User.query.filter_by(is_admin=True, is_active=True).all()
                    db.session.refresh(run)
                    send_drop_request_email(run, request.current_user, status, admins)
                except Exception as e:
                    logger.error(f"Failed to send drop request emails: {str(e)}")

            return jsonify({
                'message': 'Drop request submitted for admin verification',
                'pending_drop': True,
                'run': serialize_run_for_viewer(run, request.current_user),
            }), 200

        # Any pending request is dropped once the user picks a status outright
        for pending in DropRequest.query.filter_by(
            run_id=run_id,
            user_id=request.current_user.id,
            status='pending'
        ).all():
            pending.resolve('cancelled', request.current_user.id)

        was_full = is_full(run)
        if participant:
            set_status(participant, status)
        else:
            participant = RunParticipant(
                run_id=run_id,
                user_id=request.current_user.id,
                status=status,
                waitlisted_at=datetime.utcnow() if status == 'waitlist' else None,
            )
            db.session.add(participant)

        promoted = fill_from_waitlist(run) if leaving_confirmed else []
        db.session.commit()

        db.session.refresh(run)
        notify_promotions(run, promoted)
        notify_if_now_full(run, was_full)
        
        return jsonify({
            'message': 'RSVP updated successfully',
            'run': serialize_run_for_viewer(run, request.current_user)
        }), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to update RSVP: {str(e)}")
        return jsonify({'error': 'Failed to update RSVP'}), 500

