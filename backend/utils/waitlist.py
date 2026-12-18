"""Run waitlist: a first-come queue that fills open spots automatically.

The waitlist is the RSVP status 'waitlist'. Order comes from RunParticipant.waitlisted_at.
Every path that can open a spot (a drop, an approved late drop, an admin change, a capacity
raise, a deactivated player) calls fill_from_waitlist() before committing, then sends the
promotion emails after the commit.
"""
from datetime import datetime, timedelta
import logging

from models import RunParticipant, User

logger = logging.getLogger(__name__)

# Promotions this close to tip-off get the "Late notice waitlist add" badge
LATE_PROMOTION_WINDOW = timedelta(hours=2)


def confirmed_count(run):
    return RunParticipant.query.filter_by(run_id=run.id, status='confirmed').count()


def open_spots(run):
    """Spots left before capacity. None means the run has no capacity limit."""
    if not run.capacity:
        return None
    return max(int(run.capacity) - confirmed_count(run), 0)


def is_full(run):
    return bool(run.capacity) and confirmed_count(run) >= int(run.capacity)


def waitlist_queue(run):
    """Waitlisted participants, first in line first."""
    entries = RunParticipant.query.filter_by(run_id=run.id, status='waitlist').all()
    return sorted(entries, key=lambda p: p.waitlisted_at or p.updated_at or datetime.min)


def is_late_promotion(run):
    """True from 2 hours before start: a promotion now is late notice."""
    if not run.date or not run.start_time:
        return False
    from utils.app_time import APP_TIMEZONE, local_now
    start = datetime.combine(run.date, run.start_time).replace(tzinfo=APP_TIMEZONE)
    return local_now() >= start - LATE_PROMOTION_WINDOW


def set_status(participant, status):
    """Change a participant's RSVP status and keep the waitlist fields in step."""
    if participant.status == status:
        return
    participant.status = status
    participant.updated_at = datetime.utcnow()
    participant.promoted_late = False
    participant.waitlisted_at = datetime.utcnow() if status == 'waitlist' else None


def fill_from_waitlist(run):
    """Promote the front of the waitlist into any open spots. Does not commit.

    Returns the promoted participants (each with promoted_late set when it is late notice).
    """
    if run.is_completed:
        return []
    from database import db
    db.session.flush()

    spots = open_spots(run)
    queue = waitlist_queue(run)
    if spots is None:
        spots = len(queue)  # no capacity limit: everyone waiting gets in

    late = is_late_promotion(run)
    promoted = []
    for participant in queue[:spots]:
        participant.status = 'confirmed'
        participant.updated_at = datetime.utcnow()
        participant.waitlisted_at = None
        participant.promoted_late = late
        promoted.append(participant)
    return promoted


def notify_promotions(run, promoted):
    """Email each promoted player and the admins. Call after the commit."""
    if not promoted:
        return
    from utils.email import send_waitlist_promoted_email, send_waitlist_promoted_admin_email
    admins = User.query.filter_by(is_admin=True, is_active=True).all()
    for participant in promoted:
        user = participant.user
        if not user:
            continue
        late = bool(participant.promoted_late)
        try:
            send_waitlist_promoted_email(run, user, late)
        except Exception as e:
            logger.error(f"Failed to send waitlist promoted email: {str(e)}")
        try:
            send_waitlist_promoted_admin_email(run, user, late, admins)
        except Exception as e:
            logger.error(f"Failed to send waitlist promoted admin email: {str(e)}")


def notify_if_now_full(run, was_full):
    """Email Interested players when the run just went from not full to full. Call after the commit."""
    if was_full or not is_full(run):
        return
    from utils.email import send_run_full_email
    interested = RunParticipant.query.filter_by(run_id=run.id, status='interested').all()
    recipients = [p.user for p in interested if p.user]
    if not recipients:
        return
    try:
        send_run_full_email(run, recipients)
    except Exception as e:
        logger.error(f"Failed to send run full emails: {str(e)}")
