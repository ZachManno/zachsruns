"""Automatic badges: run milestones and run streaks.

Computed from data the app already has, never stored. Only completed public
runs count (private-group runs neither count nor break a streak), the same rule
as the profile run stats.

A streak is public runs attended in a row: missing any completed public run
resets it to 0. Streak badges stay earned once reached (they follow the best
streak); the roster shows the live one (current streak).
"""
from flask import g, has_app_context

MILESTONES = [5, 10, 25, 50, 75, 100]
STREAKS = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50]


def _top(thresholds, value):
    reached = [t for t in thresholds if value >= t]
    return reached[-1] if reached else None


def public_run_order(exclude_run_id=None):
    """Ids of completed public runs, oldest first. Cached for the request."""
    from models import Run

    cache = None
    if has_app_context():
        cache = g.setdefault('_public_run_order', {})
        if exclude_run_id in cache:
            return cache[exclude_run_id]

    query = Run.query.with_entities(Run.id).filter(
        Run.is_completed == True,
        Run.private_group_id.is_(None),
    )
    if exclude_run_id:
        query = query.filter(Run.id != exclude_run_id)
    order = [row[0] for row in query.order_by(Run.date, Run.start_time).all()]

    if cache is not None:
        cache[exclude_run_id] = order
    return order


def clear_cache():
    """Forget the cached run order (call after completing a run in the same request)."""
    if has_app_context():
        g.pop('_public_run_order', None)


def attended_run_ids(user_ids, exclude_run_id=None):
    """{user_id: set(run_id)} of completed public runs each user attended."""
    from database import db
    from models import Run, RunParticipant

    result = {uid: set() for uid in user_ids}
    if not user_ids:
        return result
    query = db.session.query(RunParticipant.user_id, RunParticipant.run_id).join(Run).filter(
        Run.is_completed == True,
        Run.private_group_id.is_(None),
        RunParticipant.attended == True,
        RunParticipant.user_id.in_(list(user_ids)),
    )
    if exclude_run_id:
        query = query.filter(Run.id != exclude_run_id)
    for user_id, run_id in query.all():
        result.setdefault(user_id, set()).add(run_id)
    return result


def summarize(order, attended):
    """Achievements for one player from the run order and their attended set."""
    current = best = 0
    for run_id in order:
        if run_id in attended:
            current += 1
            best = max(best, current)
        else:
            current = 0
    runs = len(attended)
    return {
        'runs': runs,
        'current_streak': current,
        'best_streak': best,
        'top_milestone': _top(MILESTONES, runs),
        'streak_badge': _top(STREAKS, current),
        'earned': {
            'milestones': [t for t in MILESTONES if runs >= t],
            'streaks': [t for t in STREAKS if best >= t],
        },
    }


def compute_achievements(user_ids, exclude_run_id=None):
    """{user_id: achievements} for each of user_ids."""
    user_ids = [uid for uid in dict.fromkeys(user_ids) if uid]
    if not user_ids:
        return {}
    order = public_run_order(exclude_run_id)
    attended = attended_run_ids(user_ids, exclude_run_id)
    return {uid: summarize(order, attended.get(uid, set())) for uid in user_ids}


def newly_earned(before, after):
    """Badges in after['earned'] that weren't in before['earned'].

    Returns a list like [{'kind': 'runs', 'n': 5}, {'kind': 'streak', 'n': 5}].
    """
    before_m = set(before['earned']['milestones']) if before else set()
    before_s = set(before['earned']['streaks']) if before else set()
    unlocked = [{'kind': 'runs', 'n': n} for n in after['earned']['milestones'] if n not in before_m]
    unlocked += [{'kind': 'streak', 'n': n} for n in after['earned']['streaks'] if n not in before_s]
    return unlocked


def badge_label(kind, n):
    return f"{n} runs completed" if kind == 'runs' else f"{n}-run streak"
