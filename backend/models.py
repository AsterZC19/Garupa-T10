from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from services.timeutil import now_ms

class Event(db.Model):
    __tablename__ = 'events'
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String, unique=True, nullable=False)  # external id
    name = db.Column(db.String)
    event_type = db.Column(db.String)
    start_at = db.Column(db.Integer)  # ms
    end_at = db.Column(db.Integer)    # ms
    banner_url = db.Column(db.String, nullable=True)
    description = db.Column(db.String, nullable=True)
    updated_at = db.Column(db.Integer, default=now_ms)

class Score(db.Model):
    __tablename__ = 'scores'
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String, db.ForeignKey('events.event_id'), index=True)
    uid = db.Column(db.String, index=True)
    name = db.Column(db.String)
    pt = db.Column(db.Integer)
    rank = db.Column(db.Integer)
    signature = db.Column(db.String, nullable=True)
    updated_at = db.Column(db.Integer, default=now_ms)

    __table_args__ = (db.Index('ix_scores_event_id_pt', "event_id", "pt"), )

class ChartPoint(db.Model):
    __tablename__ = 'chart_points'
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String, db.ForeignKey('events.event_id'), index=True)
    uid = db.Column(db.String, index=True)
    name = db.Column(db.String)
    timestamp = db.Column(db.Integer)  # ms
    pt = db.Column(db.Integer)

    __table_args__ = (db.Index('ix_chart_points_event_id_uid_timestamp', "event_id", "uid", "timestamp"), )

class AppState(db.Model):
    __tablename__ = 'app_state'
    __bind_key__ = 'degrees'
    key = db.Column(db.String, primary_key=True)
    value = db.Column(db.String)

class PlayerDegree(db.Model):
    __tablename__ = 'player_degrees'
    __bind_key__ = 'degrees'
    id = db.Column(db.Integer, primary_key=True)
    uid = db.Column(db.String, index=True)
    event_id = db.Column(db.String, index=True)
    rank = db.Column(db.Integer)
    degree_id = db.Column(db.Integer)

    __table_args__ = (db.Index('ix_player_degrees_uid_event_id', "uid", "event_id"), )


class PlayerSongDegree(db.Model):
    """Song ranking T10 degree per player (degrees.db)."""
    __tablename__ = 'player_song_degrees'
    __bind_key__ = 'degrees'
    event_id = db.Column(db.Integer, primary_key=True)
    music_id = db.Column(db.Integer, primary_key=True)
    uid = db.Column(db.String, primary_key=True, index=True)
    music_title = db.Column(db.String, nullable=True)
    name = db.Column(db.String, nullable=True)
    rank = db.Column(db.Integer, nullable=False)
    score = db.Column(db.Integer, nullable=False)
    degree_id = db.Column(db.Integer, nullable=True)
    updated_at = db.Column(db.Integer, nullable=True)

class ChartDataCache(db.Model):
    __tablename__ = 'chart_data_cache'
    event_id = db.Column(db.String, primary_key=True)
    uid = db.Column(db.String, primary_key=True)
    bucket_interval = db.Column(db.String, primary_key=True)  # '15m' or '1h'
    bucket_ts = db.Column(db.Integer, primary_key=True)  # ms
    pt = db.Column(db.Integer)
    name = db.Column(db.String)


class EventHeatmapCache(db.Model):
    """48h heatmap cache per event; counts JSON array, index 0 oldest."""
    __tablename__ = 'event_heatmap_cache'
    event_id = db.Column(db.String, primary_key=True)
    uid = db.Column(db.String, primary_key=True)
    counts = db.Column(db.Text, nullable=True)   # JSON: list[int]
    ref_ts = db.Column(db.Integer, nullable=True)  # ms, newest hour start (UTC)
    updated_at = db.Column(db.Integer, default=now_ms)


class PlayerScoreHistory(db.Model):
    __tablename__ = 'player_score_history'
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String, db.ForeignKey('events.event_id'), index=True)
    uid = db.Column(db.String, index=True)
    name = db.Column(db.String, nullable=True)
    pt = db.Column(db.Integer)
    timestamp = db.Column(db.Integer, index=True) # ms

    __table_args__ = (
        db.Index('ix_player_score_history_event_id_uid_timestamp', "event_id", "uid", "timestamp", unique=True),
        db.Index('ix_player_score_history_event_id_timestamp', "event_id", "timestamp"),
    )


# Monthly rankings


class MonthlyRanking(db.Model):
    """Monthly ranking period metadata."""
    __tablename__ = 'monthly_rankings'
    id = db.Column(db.Integer, primary_key=True)
    monthly_id = db.Column(db.Integer, unique=True, nullable=False)
    name = db.Column(db.String, nullable=True)
    start_at = db.Column(db.Integer, default=0)   # ms
    end_at = db.Column(db.Integer, default=0)     # ms
    banner_url = db.Column(db.String, nullable=True)
    description = db.Column(db.String, nullable=True)
    updated_at = db.Column(db.Integer, default=now_ms)


class MonthlyScore(db.Model):
    """Latest monthly top-N snapshot."""
    __tablename__ = 'monthly_scores'
    id = db.Column(db.Integer, primary_key=True)
    monthly_id = db.Column(db.Integer, index=True)
    uid = db.Column(db.String, index=True)
    name = db.Column(db.String, nullable=True)
    pt = db.Column(db.Integer, default=0)
    rank = db.Column(db.Integer, default=0)
    signature = db.Column(db.String, nullable=True)   # introduction
    degree_id = db.Column(db.Integer, nullable=True)
    updated_at = db.Column(db.Integer, default=now_ms)

    __table_args__ = (db.Index('ix_monthly_scores_monthly_id_pt', "monthly_id", "pt"), )


class MonthlyChartPoint(db.Model):
    """Monthly score history; unique on (monthly_id, uid, timestamp)."""
    __tablename__ = 'monthly_chart_points'
    id = db.Column(db.Integer, primary_key=True)
    monthly_id = db.Column(db.Integer, index=True)
    uid = db.Column(db.String, index=True)
    name = db.Column(db.String, nullable=True)
    timestamp = db.Column(db.Integer, index=True)  # ms
    pt = db.Column(db.Integer, default=0)

    __table_args__ = (
        db.Index('ix_monthly_chart_points_monthly_uid_ts', "monthly_id", "uid", "timestamp", unique=True),
        db.Index('ix_monthly_chart_points_monthly_ts', "monthly_id", "timestamp"),
    )


class MonthlyHeatmapCache(db.Model):
    """48h monthly heatmap cache."""
    __tablename__ = 'monthly_heatmap_cache'
    monthly_id = db.Column(db.Integer, primary_key=True)
    uid = db.Column(db.String, primary_key=True)
    counts = db.Column(db.Text, nullable=True)      # JSON: list[int]
    ref_ts = db.Column(db.Integer, nullable=True)   # ms, newest hour start (UTC)
    updated_at = db.Column(db.Integer, default=now_ms)


class PlayerNameHistory(db.Model):
    __tablename__ = 'player_name_history'
    id = db.Column(db.Integer, primary_key=True)
    uid = db.Column(db.String, nullable=False)
    name = db.Column(db.String, nullable=False)
    first_seen = db.Column(db.BigInteger, nullable=True)  # ms
    last_observed = db.Column(db.BigInteger, nullable=False)  # ordering watermark
    __table_args__ = (db.Index('ix_player_name_history_uid_id', 'uid', 'id'),)


class PlayerNameObservation(db.Model):
    """Last observed name per (uid, source)."""
    __tablename__ = 'player_name_observation'
    uid = db.Column(db.String, primary_key=True)
    source = db.Column(db.String, primary_key=True)
    name = db.Column(db.String, nullable=False)
    observed_at = db.Column(db.BigInteger, nullable=False)


class EventSongRanking(db.Model):
    """Ended-event song ranking T10 snapshot; music_id == -1 for medley."""
    __tablename__ = 'event_song_rankings'
    event_id = db.Column(db.Integer, primary_key=True)
    music_id = db.Column(db.Integer, primary_key=True)
    music_title = db.Column(db.String, nullable=True)
    entries_json = db.Column(db.Text, nullable=False, default='[]')
    updated_at = db.Column(db.Integer, nullable=True)
