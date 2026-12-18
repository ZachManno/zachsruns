from database import db
from datetime import datetime
import uuid
import json

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=True)
    last_name = db.Column(db.String(100), nullable=True)
    badge = db.Column(db.String(20), nullable=True)  # 'vip', 'regular', 'rookie', 'plus_one', or None
    referred_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)
    runs_attended_count = db.Column(db.Integer, default=0, nullable=False)
    no_shows_count = db.Column(db.Integer, default=0, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    reset_token = db.Column(db.String(64), nullable=True, unique=True)
    reset_token_expires = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    referrer = db.relationship('User', remote_side=[id], backref='referred_users')
    
    def to_dict(self, include_no_shows=False, include_year_stats=False, achievements=None):
        from models import Run, RunParticipant
        # Public-only stats: count completed public runs and this user's attendance in them
        total_public_completed = Run.query.filter(
            Run.is_completed == True,
            Run.private_group_id.is_(None)
        ).count()
        public_attended = db.session.query(RunParticipant).join(Run).filter(
            Run.is_completed == True,
            Run.private_group_id.is_(None),
            RunParticipant.user_id == self.id,
            RunParticipant.attended == True
        ).count()
        attendance_rate = (public_attended / total_public_completed * 100) if total_public_completed > 0 else None
        
        # Get referrer info if exists
        referrer_info = None
        if self.referred_by and self.referrer:
            referrer_info = {
                'id': self.referrer.id,
                'username': self.referrer.username,
                'first_name': self.referrer.first_name,
                'last_name': self.referrer.last_name,
            }
        
        result = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'badge': self.badge,
            'referred_by': self.referred_by,
            'referrer': referrer_info,
            'runs_attended_count': public_attended,
            'attendance_rate': round(attendance_rate, 1) if attendance_rate is not None else None,
            'is_admin': self.is_admin,
            'is_verified': self.is_verified,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        # Same public stats limited to the current calendar year (community + profile pages only)
        if include_year_stats:
            from datetime import date
            from utils.app_time import local_today
            year = local_today().year
            in_year = Run.date.between(date(year, 1, 1), date(year, 12, 31))
            year_public_completed = Run.query.filter(
                Run.is_completed == True,
                Run.private_group_id.is_(None),
                in_year
            ).count()
            year_attended = db.session.query(RunParticipant).join(Run).filter(
                Run.is_completed == True,
                Run.private_group_id.is_(None),
                in_year,
                RunParticipant.user_id == self.id,
                RunParticipant.attended == True
            ).count()
            result['stats_year'] = year
            result['year_runs_attended_count'] = year_attended
            result['year_attendance_rate'] = (
                round(year_attended / year_public_completed * 100, 1) if year_public_completed > 0 else None
            )

        # Automatic badges, when the caller computed them (community + profile pages)
        if achievements is not None:
            result['achievements'] = achievements

        # Only include no_shows_count if explicitly requested (for admin/internal use)
        if include_no_shows:
            result['no_shows_count'] = self.no_shows_count
        
        return result

class Location(db.Model):
    __tablename__ = 'locations'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(200), nullable=False, unique=True)
    address = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_url = db.Column(db.String(500), nullable=True)  # Path to image in public folder
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'address': self.address,
            'description': self.description,
            'image_url': self.image_url
        }

class Run(db.Model):
    __tablename__ = 'runs'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = db.Column(db.String(200), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    location_id = db.Column(db.String(36), db.ForeignKey('locations.id'), nullable=False)
    description = db.Column(db.Text, nullable=True)
    capacity = db.Column(db.Integer, nullable=True)
    cost = db.Column(db.Numeric(10, 2), nullable=True)  # Fixed cost per person
    is_variable_cost = db.Column(db.Boolean, default=False, nullable=False)
    total_cost = db.Column(db.Numeric(10, 2), nullable=True)  # Total cost for variable pricing
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_historical = db.Column(db.Boolean, default=False, nullable=False)
    is_completed = db.Column(db.Boolean, default=False, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    completed_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)
    guest_attendees = db.Column(db.Text, nullable=True)  # JSON array of guest names
    private_group_id = db.Column(db.String(36), db.ForeignKey('private_groups.id'), nullable=True)
    
    # Relationships
    location_entity = db.relationship('Location', backref='runs')
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_runs')
    completer = db.relationship('User', foreign_keys=[completed_by], backref='completed_runs')
    participants = db.relationship('RunParticipant', back_populates='run', cascade='all, delete-orphan')
    drop_requests = db.relationship('DropRequest', back_populates='run', cascade='all, delete-orphan')

    def is_late_drop_window(self):
        """True from 1 hour before start until the run is completed."""
        if self.is_completed or not self.date or not self.start_time:
            return False
        from datetime import timedelta
        from utils.app_time import APP_TIMEZONE, local_now
        start = datetime.combine(self.date, self.start_time).replace(tzinfo=APP_TIMEZONE)
        return local_now() >= start - timedelta(hours=1)
    
    def to_dict(self, include_participants=True):
        # Load location entity
        location_data = None
        location_name = None
        location_address = None
        
        if self.location_id:
            try:
                # Access the relationship - SQLAlchemy will load it if needed
                if self.location_entity:
                    location_data = self.location_entity.to_dict()
                    location_name = self.location_entity.name
                    location_address = self.location_entity.address
                else:
                    # Location might not be loaded yet, try to query it
                    from models import Location
                    location = Location.query.get(self.location_id)
                    if location:
                        location_data = location.to_dict()
                        location_name = location.name
                        location_address = location.address
            except Exception:
                # If location can't be loaded, set to None
                pass
        
        result = {
            'id': self.id,
            'title': self.title,
            'date': self.date.isoformat() if self.date else None,
            'start_time': self.start_time.strftime('%H:%M') if self.start_time else None,
            'end_time': self.end_time.strftime('%H:%M') if self.end_time else None,
            'location_id': self.location_id,
            'location_name': location_name,
            'location_address': location_address,
            'location_data': location_data,  # Full location object
            'description': self.description,
            'capacity': int(self.capacity) if self.capacity else None,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_historical': self.is_historical,
            'is_variable_cost': self.is_variable_cost,
            'total_cost': float(self.total_cost) if self.total_cost else None,
            'is_completed': self.is_completed,
            'drop_locked': self.is_late_drop_window(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'completed_by': self.completed_by,
            'guest_attendees': json.loads(self.guest_attendees) if self.guest_attendees else None,
            'private_group_id': self.private_group_id,
            'private_group_name': self.private_group.name if self.private_group_id and self.private_group else None
        }
        
        if include_participants:
            if self.is_completed:
                # For completed runs, only show attended participants
                # Get all participants who attended (including extra attendees)
                attended_participants_list = sorted(
                    [p for p in self.participants if p.attended],
                    key=lambda p: p.updated_at or datetime.utcnow()
                )
                attended_users = [p.user for p in attended_participants_list]
                
                # Include guest attendees in the count
                guest_count = len(json.loads(self.guest_attendees)) if self.guest_attendees else 0
                total_attended = len(attended_users) + guest_count
                
                # Use the final cost (already calculated per person)
                result['cost'] = round(float(self.cost), 2) if self.cost else None
                
                attended = [{'username': u.username, 'first_name': u.first_name, 'last_name': u.last_name, 'badge': u.badge, 'attended': True} for u, p in zip(attended_users, attended_participants_list)]
                
                result['participants'] = {
                    'attended': attended
                }
                
                result['participant_counts'] = {
                    'attended': total_attended
                }
            else:
                # For non-completed runs, show all statuses
                # Sort confirmed participants by updated_at (earliest confirmed first)
                confirmed_participants_list = sorted(
                    [p for p in self.participants if p.status == 'confirmed'],
                    key=lambda p: p.updated_at or datetime.utcnow()
                )
                interested_participants_list = [p for p in self.participants if p.status == 'interested']
                out_participants_list = [p for p in self.participants if p.status == 'out']
                waitlist_participants_list = sorted(
                    [p for p in self.participants if p.status == 'waitlist'],
                    key=lambda p: p.waitlisted_at or p.updated_at or datetime.utcnow()
                )
                no_show_participants_list = [p for p in self.participants if p.no_show]
                
                # Get participant user objects with names (confirmed in sorted order)
                confirmed_users = [p.user for p in confirmed_participants_list]
                interested_users = [p.user for p in interested_participants_list]
                out_users = [p.user for p in out_participants_list]
                no_show_users = [p.user for p in no_show_participants_list]
                
                confirmed_count = len(confirmed_users)
                pending_by_user_id = {
                    d.user_id: d.requested_status
                    for d in self.drop_requests if d.status == 'pending'
                }
                
                # Calculate cost: if variable, divide total by confirmed participants; otherwise use fixed cost
                if self.is_variable_cost and self.total_cost:
                    if confirmed_count > 0:
                        result['cost'] = round(float(self.total_cost) / confirmed_count, 2)
                    else:
                        result['cost'] = round(float(self.total_cost), 2)  # Show total if no participants yet
                else:
                    result['cost'] = round(float(self.cost), 2) if self.cost else None
                
                confirmed = [{'username': u.username, 'first_name': u.first_name, 'last_name': u.last_name, 'badge': u.badge, 'attended': p.attended, 'no_show': p.no_show, 'pending_drop_status': pending_by_user_id.get(u.id), 'late_waitlist_add': bool(p.promoted_late)} for u, p in zip(confirmed_users, confirmed_participants_list)]
                interested = [{'username': u.username, 'first_name': u.first_name, 'last_name': u.last_name, 'badge': u.badge, 'attended': p.attended, 'no_show': p.no_show} for u, p in zip(interested_users, interested_participants_list)]
                out = [{'username': u.username, 'first_name': u.first_name, 'last_name': u.last_name, 'badge': u.badge, 'attended': p.attended, 'no_show': p.no_show} for u, p in zip(out_users, out_participants_list)]
                waitlist = [{'username': p.user.username, 'first_name': p.user.first_name, 'last_name': p.user.last_name, 'badge': p.user.badge, 'position': i + 1} for i, p in enumerate(waitlist_participants_list) if p.user]
                no_show = [{'username': p.user.username, 'first_name': p.user.first_name, 'last_name': p.user.last_name, 'badge': p.user.badge, 'attended': False, 'no_show': True} for p in no_show_participants_list]
                
                result['participants'] = {
                    'confirmed': confirmed,
                    'interested': interested,
                    'out': out,
                    'waitlist': waitlist,
                    'no_show': no_show
                }
                
                result['participant_counts'] = {
                    'confirmed': len(confirmed),
                    'interested': len(interested),
                    'out': len(out),
                    'waitlist': len(waitlist),
                    'no_show': len(no_show)
                }

            # Automatic badges (public runs only) for each name on the roster
            from utils.achievements import compute_achievements
            achievements = compute_achievements([p.user_id for p in self.participants])
            by_username = {p.user.username: achievements.get(p.user_id) for p in self.participants if p.user}
            for entries in result['participants'].values():
                for entry in entries:
                    a = by_username.get(entry.get('username'))
                    entry['top_milestone'] = a['top_milestone'] if a else None
                    entry['streak_badge'] = a['streak_badge'] if a else None
        
        return result

class RunParticipant(db.Model):
    __tablename__ = 'run_participants'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = db.Column(db.String(36), db.ForeignKey('runs.id'), nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.String(20), nullable=False)  # 'confirmed', 'interested', 'out', 'waitlist'
    attended = db.Column(db.Boolean, default=False, nullable=False)
    no_show = db.Column(db.Boolean, default=False, nullable=False)
    # Waitlist order: set when the player joins the waitlist, swapped when an admin reorders it
    waitlisted_at = db.Column(db.DateTime, nullable=True)
    # Promoted from the waitlist within 2 hours of start ("Late notice waitlist add")
    promoted_late = db.Column(db.Boolean, default=False, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    run = db.relationship('Run', back_populates='participants')
    user = db.relationship('User', backref='run_participations')
    
    __table_args__ = (db.UniqueConstraint('run_id', 'user_id', name='unique_run_user'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'run_id': self.run_id,
            'user_id': self.user_id,
            'status': self.status,
            'attended': self.attended,
            'no_show': self.no_show,
            'waitlisted_at': self.waitlisted_at.isoformat() if self.waitlisted_at else None,
            'promoted_late': bool(self.promoted_late),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class DropRequest(db.Model):
    """A confirmed player asking to leave within the late-drop window. They stay confirmed until an admin approves.

    Rows are kept after they are resolved so the request and decision times stay on record.
    """
    __tablename__ = 'drop_requests'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = db.Column(db.String(36), db.ForeignKey('runs.id'), nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    requested_status = db.Column(db.String(20), nullable=False)  # 'interested' or 'out'
    status = db.Column(db.String(20), default='pending', nullable=False)  # 'pending', 'approved', 'denied', 'cancelled'
    requested_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)

    run = db.relationship('Run', back_populates='drop_requests')
    user = db.relationship('User', foreign_keys=[user_id], backref='drop_requests')
    resolver = db.relationship('User', foreign_keys=[resolved_by])

    def resolve(self, status, admin_id=None):
        self.status = status
        self.resolved_at = datetime.utcnow()
        self.resolved_by = admin_id

    def to_dict(self):
        user = self.user
        run = self.run
        return {
            'id': self.id,
            'run_id': self.run_id,
            'user_id': self.user_id,
            'username': user.username if user else None,
            'first_name': user.first_name if user else None,
            'last_name': user.last_name if user else None,
            'requested_status': self.requested_status,
            'status': self.status,
            'requested_at': self.requested_at.isoformat() if self.requested_at else None,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'resolved_by': self.resolved_by,
            'run_title': run.title if run else None,
            'run_date': run.date.isoformat() if run and run.date else None,
            'run_start_time': run.start_time.strftime('%H:%M') if run and run.start_time else None,
            'run_end_time': run.end_time.strftime('%H:%M') if run and run.end_time else None,
        }

class PrivateGroup(db.Model):
    __tablename__ = 'private_groups'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_groups')
    members = db.relationship('PrivateGroupMember', back_populates='group', cascade='all, delete-orphan')
    runs = db.relationship('Run', backref='private_group', cascade='all, delete-orphan')
    
    def to_dict(self, include_members=False):
        result = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'member_count': len(self.members) if self.members else 0
        }
        if include_members:
            result['members'] = [m.to_dict() for m in self.members]
        return result


class PrivateGroupMember(db.Model):
    __tablename__ = 'private_group_members'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    group_id = db.Column(db.String(36), db.ForeignKey('private_groups.id'), nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    added_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    group = db.relationship('PrivateGroup', back_populates='members')
    user = db.relationship('User', foreign_keys=[user_id], backref='group_memberships')
    adder = db.relationship('User', foreign_keys=[added_by])
    
    __table_args__ = (db.UniqueConstraint('group_id', 'user_id', name='unique_group_user'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'group_id': self.group_id,
            'user_id': self.user_id,
            'username': self.user.username if self.user else None,
            'first_name': self.user.first_name if self.user else None,
            'last_name': self.user.last_name if self.user else None,
            'badge': self.user.badge if self.user else None,
            'added_at': self.added_at.isoformat() if self.added_at else None
        }


class Announcement(db.Model):
    __tablename__ = 'announcements'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    message = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    
    # Relationships
    creator = db.relationship('User', backref='announcements')
    
    def to_dict(self):
        return {
            'id': self.id,
            'message': self.message,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_active': self.is_active
        }

